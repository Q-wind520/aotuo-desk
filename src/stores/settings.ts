import { defineStore } from "pinia";
import { createApi, type Api, type Settings } from "../api";

const DEFAULTS: Settings = {
  baseUrl: "https://api.openai.com/v1",
  apiKey: "",
  model: "deepseek-flash",
  visionModel: "",
  submitMode: "confirm",
  concurrency: 3,
  dryRun: false,
};

let api: Api | null = null;

async function ensureApi(): Promise<Api> {
  const info = await (window as any).examConsole?.getSidecarInfo?.();
  if (!info) throw new Error("sidecar not ready");
  if (!api) api = createApi(`http://127.0.0.1:${info.port}`, info.token);
  return api;
}

export const useSettingsStore = defineStore("settings", {
  state: () => ({ settings: { ...DEFAULTS }, loaded: false }),
  actions: {
    async load() {
      const saved = await (await ensureApi()).getSettings();
      this.settings = { ...DEFAULTS, ...saved };
      this.loaded = true;
    },
    async save() {
      await (await ensureApi()).saveSettings(this.settings);
    },
  },
});
