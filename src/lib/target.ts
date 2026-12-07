import type { Platform } from "./platforms";
import { isUrlLike as isUrlLikeValue, normalizeUrl } from "./validate";

export type TaskTarget = {
  startUrl: string;
  goal: string;
  fuzzy: boolean;
};

export const isUrlLike = isUrlLikeValue;

export function resolveTaskTarget(raw: string, platform?: Platform): TaskTarget {
  const trimmed = raw.trim();
  if (isUrlLike(trimmed)) {
    return {
      startUrl: normalizeUrl(trimmed),
      goal: "完成这个页面的作业",
      fuzzy: false,
    };
  }
  return {
    startUrl: platform?.console || platform?.entry || "",
    goal: trimmed,
    fuzzy: true,
  };
}

export function hasStartTarget(target: TaskTarget): boolean {
  return Boolean(target.startUrl);
}
