import { app, BrowserWindow, ipcMain } from "electron";
import { randomUUID } from "node:crypto";
import path from "node:path";
import { createAccountView } from "./account-view";
import type { Account } from "./accounts";

app.commandLine.appendSwitch("remote-debugging-port", "9222");

let mainWindow: BrowserWindow | null = null;
const accounts: Account[] = [];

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
    if (mainWindow) createAccountView(mainWindow, account);
    return account;
  },
);

app.whenReady().then(createWindow);

app.on("window-all-closed", () => {
  if (process.platform !== "darwin") app.quit();
});
