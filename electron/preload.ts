import { contextBridge } from "electron";

contextBridge.exposeInMainWorld("examConsole", {});
