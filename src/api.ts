export type Settings = {
  baseUrl: string;
  apiKey: string;
  model: string;
  visionModel: string;
  submitMode: "auto" | "confirm" | "hybrid";
  concurrency: number;
  dryRun: boolean;
};

export type Api = {
  getSettings: () => Promise<Settings>;
  saveSettings: (settings: Settings) => Promise<void>;
};

export function createApi(baseUrl: string, token: string): Api {
  const headers = {
    "Content-Type": "application/json",
    "X-Sidecar-Token": token,
  };

  return {
    async getSettings() {
      const response = await fetch(`${baseUrl}/settings`, { headers });
      if (!response.ok) throw new Error(`settings: ${response.status}`);
      return response.json();
    },
    async saveSettings(settings: Settings) {
      const response = await fetch(`${baseUrl}/settings`, {
        method: "PUT",
        headers,
        body: JSON.stringify(settings),
      });
      if (!response.ok) throw new Error(`settings: ${response.status}`);
    },
  };
}
