import { spawn, type ChildProcess } from "node:child_process";

export type Handshake = { port: number; token: string };

export type SidecarHandle = Handshake & { stop: () => void };

export function parseHandshake(line: string): Handshake {
  const value = JSON.parse(line) as Partial<Handshake>;
  if (
    typeof value.port !== "number" ||
    !Number.isInteger(value.port) ||
    value.port < 1 ||
    value.port > 65535 ||
    typeof value.token !== "string" ||
    value.token.length === 0
  ) {
    throw new Error("invalid sidecar handshake");
  }
  return { port: value.port, token: value.token };
}

export function terminateChild(child: ChildProcess, graceMs = 5000): Promise<void> {
  return new Promise((resolve) => {
    if (child.exitCode !== null || child.signalCode !== null) {
      resolve();
      return;
    }
    child.once("exit", () => resolve());
    child.kill("SIGTERM");
    const timer = setTimeout(() => {
      if (child.exitCode === null && child.signalCode === null) child.kill("SIGKILL");
    }, graceMs);
    timer.unref();
  });
}

async function waitForHealth(port: number, token: string, timeoutMs = 5000): Promise<void> {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    try {
      const response = await fetch(`http://127.0.0.1:${port}/health`);
      if (response.ok) return;
    } catch {
      // not ready yet
    }
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  throw new Error("sidecar health check timed out");
}

export function startSidecar(opts: {
  dbPath: string;
  backendDir: string;
  python?: string;
  frozen?: boolean;
}): Promise<SidecarHandle> {
  return new Promise((resolve, reject) => {
    const args = opts.frozen
      ? ["--db", opts.dbPath]
      : ["-m", "app.main", "--db", opts.dbPath];
    const child = spawn(
      opts.python ?? "python3",
      args,
      { cwd: opts.frozen ? undefined : opts.backendDir, stdio: ["ignore", "pipe", "pipe"] },
    );

    let buffer = "";
    let settled = false;
    let exited = false;

    child.once("exit", () => {
      exited = true;
      if (!settled) {
        settled = true;
        reject(new Error("sidecar exited before handshake"));
      }
    });

    child.on("error", (error) => {
      if (!settled) {
        settled = true;
        reject(error);
      }
    });

    child.stdout.on("data", (chunk: Buffer) => {
      buffer += chunk.toString("utf8");
      let index = buffer.indexOf("\n");
      while (index >= 0) {
        const line = buffer.slice(0, index).trim();
        buffer = buffer.slice(index + 1);
        index = buffer.indexOf("\n");
        if (!line) continue;
        let handshake: Handshake;
        try {
          handshake = parseHandshake(line);
        } catch {
          continue;
        }
        if (settled) return;
        settled = true;
        waitForHealth(handshake.port, handshake.token)
          .then(() => {
            if (exited) {
              reject(new Error("sidecar exited during startup"));
              return;
            }
            resolve({
              ...handshake,
              stop: () => {
                void terminateChild(child);
              },
            });
          })
          .catch((error) => reject(error));
      }
    });
  });
}
