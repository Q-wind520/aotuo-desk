import { contextBridge, ipcRenderer } from "electron";

contextBridge.exposeInMainWorld("examConsole", {
  listAccounts: () => ipcRenderer.invoke("accounts:list"),
  addAccount: (account: { name: string; platform: string; url: string }) =>
    ipcRenderer.invoke("accounts:add", account),
});
