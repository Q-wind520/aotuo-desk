import { defineStore } from "pinia";
import { createApi, type Settings } from "../api";

const DEFAULTS: Settings = {
  baseUrl: "https://api.openai.com/v1",
  apiKey: "",
  model: "gpt-4o-mini",
  visionModel: "",
  submitMode: "confirm",
  concurrency: 3,
  dryRun: false,
};

function sidecar(): { port: number; token: string } | null {
  return (window as any).examConsole?.sidecar ?? null;
}

export const useSettingsStore = defineStore("settings", {
  state: () => ({ settings: { ...DEFAULTS }, loaded: false }),
  actions: {
    api() {
      const info = sidecar();
      if (!info) throw new Error("sidecar not ready");
      return createApi(`http://127.0.0.1:${info.port}`, info.token);
    },
    async load() {
      const saved = await this.api().getSettings();
      this.settings = { ...DEFAULTS, ...saved };
      this.loaded = true;
    },
    async save() {
      await this.api().saveSettings(this.settings);
    },
  },
});
