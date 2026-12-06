import { app, BrowserWindow, ipcMain } from "electron";
import { randomUUID } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { createAccountView, type Bounds } from "./account-view";
import type { Account } from "./accounts";
import { startSidecar, type SidecarHandle } from "./sidecar";

app.commandLine.appendSwitch("remote-debugging-port", "0");

let mainWindow: BrowserWindow | null = null;
let activeView: Electron.WebContentsView | null = null;
let sidecar: SidecarHandle | null = null;
let cdpPort = 0;
let browserBounds: Bounds = { x: 0, y: 0, width: 0, height: 0 };
const accounts: Account[] = [];

async function readCdpPort(): Promise<number> {
  const file = path.join(app.getPath("userData"), "DevToolsActivePort");
  const deadline = Date.now() + 5000;
  while (Date.now() < deadline) {
    try {
      const [first] = fs.readFileSync(file, "utf8").split("\n");
      const port = Number(first);
      if (Number.isInteger(port) && port > 0) return port;
    } catch {
      // not written yet
    }
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  return 0;
}

function pythonPath(): string {
  const venv = path.join(app.getAppPath(), ".venv", "bin", "python");
  return fs.existsSync(venv) ? venv : "python3";
}

async function bootSidecar(): Promise<void> {
  sidecar = await startSidecar({
    dbPath: path.join(app.getPath("userData"), "exam.db"),
    backendDir: path.join(app.getAppPath(), "backend"),
    python: pythonPath(),
  });
}

function createWindow(): void {
  mainWindow = new BrowserWindow({
    width: 1280,
    height: 800,
    title: "Exam Console",
    webPreferences: {
      preload: path.join(__dirname, "../preload/preload.js"),
    },
  });

  if (process.env.ELECTRON_RENDERER_URL) {
    mainWindow.loadURL(process.env.ELECTRON_RENDERER_URL);
  } else {
    mainWindow.loadFile(path.join(__dirname, "../renderer/index.html"));
  }
}

ipcMain.handle("sidecar:info", () =>
  sidecar ? { port: sidecar.port, token: sidecar.token, cdpPort } : null,
);

ipcMain.handle("accounts:list", () => accounts);

ipcMain.handle(
  "accounts:add",
  (_event, input: { name: string; platform: string; url: string }) => {
    const account: Account = {
      id: randomUUID(),
      name: input.name,
      platform: input.platform,
      url: input.url,
    };
    accounts.push(account);
    if (mainWindow) {
      if (activeView) mainWindow.contentView.removeChildView(activeView);
      activeView = createAccountView(mainWindow, account, browserBounds);
    }
    return account;
  },
);

ipcMain.on("browser:bounds", (_event, bounds: Bounds) => {
  browserBounds = bounds;
  if (activeView) activeView.setBounds(bounds);
});

app.whenReady().then(async () => {
  cdpPort = await readCdpPort();
  try {
    await bootSidecar();
  } catch (error) {
    console.error("sidecar failed to start", error);
  }
  createWindow();
});

app.on("before-quit", () => {
  sidecar?.stop();
});

app.on("window-all-closed", () => {
  if (process.platform !== "darwin") app.quit();
});
