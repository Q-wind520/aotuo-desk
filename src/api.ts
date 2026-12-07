export type Settings = {
  baseUrl: string;
  apiKey: string;
  model: string;
  visionModel: string;
  submitMode: "auto" | "confirm" | "hybrid";
  concurrency: number;
  dryRun: boolean;
  maxAgentSteps: number;
};

export type Task = {
  id: number;
  account_id: string;
  url: string;
  mode: string;
  status: string;
  progress: number;
};

export type Api = {
  getSettings: () => Promise<Settings>;
  saveSettings: (settings: Settings) => Promise<void>;
  listTasks: () => Promise<Task[]>;
  createTask: (input: { account_id: string; url: string; mode: string }) => Promise<{ id: number }>;
  pauseTask: (id: number) => Promise<void>;
  resumeTask: (id: number) => Promise<void>;
  confirmTask: (id: number) => Promise<void>;
  cancelTask: (id: number) => Promise<void>;
  getTaskEvents: (id: number) => Promise<{ step: string; level: string; detail: string; created_at: string }[]>;
  abortTask: (id: number, error: string) => Promise<void>;
  validateConnection: (input: { baseUrl: string; apiKey: string }) => Promise<{ ok: boolean; error?: string }>;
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
    async listTasks() {
      const response = await fetch(`${baseUrl}/tasks`, { headers });
      if (!response.ok) throw new Error(`tasks: ${response.status}`);
      return response.json();
    },
    async createTask(input) {
      const response = await fetch(`${baseUrl}/tasks`, {
        method: "POST",
        headers,
        body: JSON.stringify(input),
      });
      if (!response.ok) throw new Error(`tasks: ${response.status}`);
      return response.json();
    },
    async pauseTask(id) {
      await fetch(`${baseUrl}/tasks/${id}/pause`, { method: "POST", headers });
    },
    async resumeTask(id) {
      await fetch(`${baseUrl}/tasks/${id}/resume`, { method: "POST", headers });
    },
    async confirmTask(id) {
      await fetch(`${baseUrl}/tasks/${id}/confirm`, { method: "POST", headers });
    },
    async cancelTask(id) {
      await fetch(`${baseUrl}/tasks/${id}/cancel`, { method: "POST", headers });
    },
    async validateConnection(input) {
      const response = await fetch(`${baseUrl}/settings/validate`, {
        method: "POST",
        headers,
        body: JSON.stringify(input),
      });
      if (!response.ok) throw new Error(`validate: ${response.status}`);
      return response.json();
    },
    async abortTask(id, error) {
      await fetch(`${baseUrl}/tasks/${id}/abort`, {
        method: "POST",
        headers,
        body: JSON.stringify({ error }),
      });
    },
    async getTaskEvents(id) {
      const response = await fetch(`${baseUrl}/tasks/${id}/events`, { headers });
      if (!response.ok) throw new Error(`events: ${response.status}`);
      return response.json();
    },
  };
}
