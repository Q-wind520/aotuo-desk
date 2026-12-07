import type { Platform } from "./platforms";

const URL_LIKE = /^(?:https?:\/\/|[a-z][a-z0-9+.-]*:\/\/|(?:[\w-]+\.)+[a-z]{2,}(?::\d+)?(?:[/?#]|$))/i;

export function isUrlLike(value: string): boolean {
  return URL_LIKE.test(value.trim());
}

export function normalizeUrl(value: string): string {
  const trimmed = value.trim();
  if (!trimmed) return "";
  return /^[a-z][a-z0-9+.-]*:\/\//i.test(trimmed) ? trimmed : `https://${trimmed}`;
}

export function linkError(value: string, platform?: Platform): string | null {
  const trimmed = value.trim();
  if (!trimmed) return null;
  if (!isUrlLike(trimmed)) return null;
  let url: URL;
  try {
    url = new URL(normalizeUrl(trimmed));
  } catch {
    return "链接格式不正确";
  }
  if (!/^https?:$/.test(url.protocol)) return "只支持 http/https 链接";
  if (/\/(login|signin|passport)(\/|$)/i.test(url.pathname)) return "这是登录页，不是作业链接";
  if (!platform?.entry) return null;
  const entry = new URL(platform.entry);
  const host = url.hostname;
  const base = entry.hostname;
  if (host !== base && !host.endsWith(`.${base}`)) {
    return `这个链接不是「${platform.name}」的地址，请确认平台或链接`;
  }
  return null;
}
