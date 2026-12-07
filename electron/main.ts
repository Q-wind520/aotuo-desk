import { app, BrowserWindow, Menu, ipcMain, nativeTheme, screen } from "electron";
import fs from "node:fs";
import path from "node:path";
import { createAccountView, type Bounds } from "./account-view";
import { findTarget } from "./cdp-target";
import type { Account } from "./accounts";
import { startSidecar, type SidecarHandle } from "./sidecar";

app.commandLine.appendSwitch("remote-debugging-port", "0");
app.setPath("userData", path.join(app.getPath("appData"), "exam-console"));
Menu.setApplicationMenu(null);

let mainWindow: BrowserWindow | null = null;
let activeView: Electron.WebContentsView | null = null;
const views = new Map<string, Electron.WebContentsView>();
let sidecar: SidecarHandle | null = null;
let cdpPort = 0;
let browserBounds: Bounds = { x: 0, y: 0, width: 0, height: 0 };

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

function sidecarCommand(): { python: string; frozen: boolean } {
  const name = process.platform === "win32" ? "exam-sidecar.exe" : "exam-sidecar";
  const packaged = path.join(process.resourcesPath, "sidecar", name);
  if (app.isPackaged && fs.existsSync(packaged)) return { python: packaged, frozen: true };
  const venv = path.join(app.getAppPath(), ".venv", "bin", "python");
  return { python: fs.existsSync(venv) ? venv : "python3", frozen: false };
}

async function bootSidecar(): Promise<void> {
  const command = sidecarCommand();
  sidecar = await startSidecar({
    dbPath: path.join(app.getPath("userData"), "exam.db"),
    backendDir: path.join(app.getAppPath(), "backend"),
    python: command.python,
    frozen: command.frozen,
  });
}

function createWindow(): void {
  const debugSize = process.env.EXAM_CONSOLE_WINDOW?.split("x").map(Number);
  const workArea = screen.getPrimaryDisplay().workAreaSize;
  mainWindow = new BrowserWindow({
    width: debugSize?.[0] || Math.min(1460, Math.round(workArea.width * 0.9)),
    height: debugSize?.[1] || Math.min(920, Math.round(workArea.height * 0.9)),
    title: "奥托作业台",
    frame: false,
    // COSMIC auto-tiling places new windows into the layout (a lone
    // window ends up maximized). Non-resizable windows stay floating, so
    // start fixed and allow resizing once the window is mapped.
    resizable: process.platform !== "linux",
    webPreferences: {
      preload: path.join(__dirname, "../preload/preload.js"),
    },
  });

  if (process.platform === "linux") {
    setTimeout(() => {
      if (mainWindow && !mainWindow.isDestroyed()) mainWindow.setResizable(true);
    }, 1500);
  }

  if (process.env.ELECTRON_RENDERER_URL) {
    mainWindow.loadURL(process.env.ELECTRON_RENDERER_URL);
  } else {
    mainWindow.loadFile(path.join(__dirname, "../renderer/index.html"));
  }
  mainWindow.on("resize", () => {
    if (activeView) activeView.setBounds({ x: 0, y: 0, width: 0, height: 0 });
  });
}

ipcMain.on("window:control", (_event, action: "minimize" | "maximize" | "close") => {
  const win = mainWindow;
  if (!win) return;
  if (action === "minimize") win.minimize();
  if (action === "maximize") (win.isMaximized() ? win.unmaximize() : win.maximize());
  if (action === "close") win.close();
});

ipcMain.on("theme:set", (_event, theme: "light" | "dark" | "system") => {
  nativeTheme.themeSource = theme === "light" || theme === "dark" ? theme : "system";
});

ipcMain.handle("sidecar:info", () =>
  sidecar ? { port: sidecar.port, token: sidecar.token, cdpPort } : null,
);

async function sidecarRequest(pathname: string, init: RequestInit = {}): Promise<any> {
  if (!sidecar) throw new Error("sidecar not ready");
  const response = await fetch(`http://127.0.0.1:${sidecar.port}${pathname}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      "X-Sidecar-Token": sidecar.token,
      ...(init.headers ?? {}),
    },
  });
  if (!response.ok) throw new Error(`${pathname}: ${response.status}`);
  return response.status === 204 ? null : response.json();
}

ipcMain.handle("accounts:list", () => sidecarRequest("/accounts"));

ipcMain.handle("accounts:rename", (_event, input: { id: string; name: string }) =>
  sidecarRequest(`/accounts/${input.id}`, {
    method: "PATCH",
    body: JSON.stringify({ name: input.name }),
  }),
);

ipcMain.handle("accounts:remove", async (_event, id: string) => {
  await sidecarRequest(`/accounts/${id}`, { method: "DELETE" });
  const view = views.get(id);
  if (view) {
    if (activeView === view) {
      mainWindow?.contentView.removeChildView(view);
      activeView = null;
    }
    view.webContents.close();
    views.delete(id);
  }
  return { ok: true };
});

ipcMain.handle(
  "accounts:add",
  async (_event, input: { name: string; platform: string; url: string }) => {
    const created = await sidecarRequest("/accounts", {
      method: "POST",
      body: JSON.stringify({ name: input.name, platform: input.platform }),
    });
    const account: Account = {
      id: created.id,
      name: input.name,
      platform: input.platform,
      url: input.url,
    };
    if (mainWindow) {
      if (activeView) mainWindow.contentView.removeChildView(activeView);
      activeView = createAccountView(mainWindow, account, browserBounds);
      views.set(account.id, activeView);
      wireBrowserEvents(activeView);
    }
    return account;
  },
);

async function targetForView(view: Electron.WebContentsView, url: string) {
  const current = view.webContents.getURL() || url;
  const targets = await (await fetch(`http://127.0.0.1:${cdpPort}/json/list`)).json();
  return findTarget(targets, current) ?? findTarget(targets, url);
}

ipcMain.handle(
  "tasks:start",
  async (
    _event,
    input: {
      id: number;
      account_id: string;
      url: string;
      start_url?: string;
      goal?: string;
      resume?: boolean;
    },
  ) => {
    const startUrl = input.start_url || input.url;
    let view = views.get(input.account_id);
    if (!input.resume || !view) {
      view = await ensureAccountView(input.account_id, startUrl);
    }
    const target = await targetForView(
      view,
      input.resume ? view.webContents.getURL() : startUrl,
    );
    if (!target) throw new Error("no CDP target for account view");
    return sidecarRequest(`/tasks/${input.id}/start`, {
      method: "POST",
      body: JSON.stringify({
        target_ws_url: target.webSocketDebuggerUrl,
        start_url: startUrl,
        goal: input.goal || input.url,
      }),
    });
  },
);

async function ensureAccountView(accountId: string, url: string): Promise<Electron.WebContentsView> {
  if (!mainWindow) throw new Error("window not ready");
  let view = views.get(accountId);
  if (!view) {
    view = createAccountView(
      mainWindow,
      { id: accountId, name: accountId, platform: "", url },
      browserBounds,
    );
    views.set(accountId, view);
    wireBrowserEvents(view);
  } else if (view !== activeView) {
    if (activeView) mainWindow.contentView.removeChildView(activeView);
    mainWindow.contentView.addChildView(view);
  }
  activeView = view;
  view.webContents.setZoomFactor(browserZoom);
  if (browserVisible) {
    mainWindow.contentView.addChildView(view);
    view.setBounds(browserBounds);
  }
  await view.webContents.loadURL(url);
  return view;
}

ipcMain.handle(
  "accounts:open",
  async (_event, input: { id: string; url: string }) => {
    try {
      await ensureAccountView(input.id, input.url);
      return { ok: true };
    } catch (error) {
      return { ok: false, error: String(error) };
    }
  },
);

function wireBrowserEvents(view: Electron.WebContentsView): void {
  const send = () => mainWindow?.webContents.send("browser:url", view.webContents.getURL());
  view.webContents.on("did-navigate", send);
  view.webContents.on("did-navigate-in-page", send);
  // Chromium restores per-origin zoom on navigation, so re-assert the
  // viewport-derived factor after each page load.
  view.webContents.on("did-finish-load", () => {
    view.webContents.setZoomFactor(browserZoom);
  });
  // The renderer cannot see keys pressed inside the page, so forward the
  // browser zoom shortcuts from here.
  view.webContents.on("before-input-event", (event, input) => {
    if (input.type !== "keyDown") return;
    if (!(input.control || input.meta) || input.alt) return;
    const action =
      input.key === "=" || input.key === "+"
        ? "in"
        : input.key === "-" || input.key === "_"
          ? "out"
          : input.key === "0"
            ? "reset"
            : null;
    if (!action) return;
    event.preventDefault();
    mainWindow?.webContents.send("browser:zoom-shortcut", action);
  });
}

ipcMain.on("browser:navigate", (_event, url: string) => {
  activeView?.webContents.loadURL(url).catch(() => undefined);
});

ipcMain.on("browser:step", (_event, action: "back" | "forward" | "reload") => {
  const contents = activeView?.webContents;
  if (!contents) return;
  if (action === "reload") {
    contents.reload();
    return;
  }
  const history = contents.navigationHistory;
  if (action === "back" && history.canGoBack()) history.goBack();
  if (action === "forward" && history.canGoForward()) history.goForward();
});

let browserVisible = false;
let browserZoom = 1;

ipcMain.on("browser:visible", (_event, visible: boolean) => {
  browserVisible = visible;
  if (!activeView || !mainWindow) return;
  if (visible) {
    mainWindow.contentView.addChildView(activeView);
    activeView.setBounds(browserBounds);
    activeView.webContents.setZoomFactor(browserZoom);
  } else {
    mainWindow.contentView.removeChildView(activeView);
  }
});

ipcMain.on("browser:zoom", (_event, factor: number) => {
  browserZoom = Math.min(5, Math.max(0.05, factor));
  activeView?.webContents.setZoomFactor(browserZoom);
});

ipcMain.handle("browser:state", () => ({
  url: activeView?.webContents.getURL() ?? "",
  zoom: activeView?.webContents.getZoomFactor() ?? 1,
}));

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
