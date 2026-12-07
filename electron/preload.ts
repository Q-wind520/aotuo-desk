import { contextBridge, ipcRenderer } from "electron";

contextBridge.exposeInMainWorld("examConsole", {
  listAccounts: () => ipcRenderer.invoke("accounts:list"),
  addAccount: (account: { name: string; platform: string; url: string }) =>
    ipcRenderer.invoke("accounts:add", account),
  renameAccount: (input: { id: string; name: string }) => ipcRenderer.invoke("accounts:rename", input),
  removeAccount: (id: string) => ipcRenderer.invoke("accounts:remove", id),
  openAccount: (input: { id: string; url: string }) => ipcRenderer.invoke("accounts:open", input),
  windowControl: (action: "minimize" | "maximize" | "close") =>
    ipcRenderer.send("window:control", action),
  setTheme: (theme: "light" | "dark" | "system") => ipcRenderer.send("theme:set", theme),
  getSidecarInfo: () => ipcRenderer.invoke("sidecar:info"),
  setBrowserBounds: (bounds: { x: number; y: number; width: number; height: number }) =>
    ipcRenderer.send("browser:bounds", bounds),
  startTask: (input: {
    id: number;
    account_id: string;
    url: string;
    start_url?: string;
    goal?: string;
    resume?: boolean;
  }) => ipcRenderer.invoke("tasks:start", input),
  navigateBrowser: (url: string) => ipcRenderer.send("browser:navigate", url),
  browserStep: (action: "back" | "forward" | "reload") => ipcRenderer.send("browser:step", action),
  setBrowserZoom: (factor: number) => ipcRenderer.send("browser:zoom", factor),
  setBrowserVisible: (visible: boolean) => ipcRenderer.send("browser:visible", visible),
  getBrowserState: () => ipcRenderer.invoke("browser:state"),
  onBrowserUrl: (callback: (url: string) => void) => {
    const listener = (_event: unknown, url: string) => callback(url);
    ipcRenderer.on("browser:url", listener);
    return () => ipcRenderer.removeListener("browser:url", listener);
  },
  onZoomShortcut: (callback: (action: "in" | "out" | "reset") => void) => {
    const listener = (_event: unknown, action: "in" | "out" | "reset") => callback(action);
    ipcRenderer.on("browser:zoom-shortcut", listener);
    return () => ipcRenderer.removeListener("browser:zoom-shortcut", listener);
  },
});
