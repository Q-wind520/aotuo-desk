import { defineConfig, externalizeDepsPlugin } from "electron-vite";
import vue from "@vitejs/plugin-vue";

export default defineConfig({
  main: {
    plugins: [externalizeDepsPlugin()],
    build: { lib: { entry: "electron/main.ts" } },
  },
  preload: {
    plugins: [externalizeDepsPlugin()],
    build: { lib: { entry: "electron/preload.ts" } },
  },
  renderer: {
    root: ".",
    plugins: [vue()],
    build: { rollupOptions: { input: "index.html" } },
  },
});
