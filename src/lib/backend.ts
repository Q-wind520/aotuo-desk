import { createApi, type Api } from "../api";

let cached: Api | null = null;

export async function backend(): Promise<Api> {
  const info = await (window as any).examConsole?.getSidecarInfo?.();
  if (!info) throw new Error("sidecar not ready");
  if (!cached) cached = createApi(`http://127.0.0.1:${info.port}`, info.token);
  return cached;
}
