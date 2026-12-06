import { spawn, type ChildProcessWithoutNullStreams } from "node:child_process";

export type Handshake = { port: number; token: string };

export type SidecarHandle = Handshake & { stop: () => void };

export function parseHandshake(line: string): Handshake {
  const value = JSON.parse(line) as Partial<Handshake>;
  if (typeof value.port !== "number" || typeof value.token !== "string") {
    throw new Error("invalid sidecar handshake");
  }
  return { port: value.port, token: value.token };
}

export function startSidecar(opts: { dbPath: string; python?: string }): Promise<SidecarHandle> {
  return new Promise((resolve, reject) => {
    const child: ChildProcessWithoutNullStreams = spawn(
      opts.python ?? "python3",
      ["-m", "app.main", "--db", opts.dbPath],
      { cwd: `${__dirname}/../backend`, stdio: ["ignore", "pipe", "pipe"] },
    );

    let buffer = "";
    let settled = false;

    const stop = (): void => {
      if (child.killed) return;
      child.kill("SIGTERM");
      setTimeout(() => {
        if (!child.killed) child.kill("SIGKILL");
      }, 5000).unref();
    };

    child.stdout.on("data", (chunk: Buffer) => {
      buffer += chunk.toString("utf8");
      let index = buffer.indexOf("\n");
      while (index >= 0) {
        const line = buffer.slice(0, index).trim();
        buffer = buffer.slice(index + 1);
        index = buffer.indexOf("\n");
        if (!line) continue;
        try {
          const handshake = parseHandshake(line);
          if (!settled) {
            settled = true;
            resolve({ ...handshake, stop });
          }
        } catch {
          // not the handshake line; keep reading
        }
      }
    });

    child.on("exit", (code) => {
      if (!settled) {
        settled = true;
        reject(new Error(`sidecar exited before handshake (code ${code})`));
      }
    });
  });
}
