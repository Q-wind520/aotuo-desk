export type Platform = {
  id: string;
  name: string;
  entry: string;
  supported: boolean;
  note?: string;
  custom?: boolean;
};

export const PLATFORMS: Platform[] = [
  { id: "qingline", name: "清览题库", entry: "https://app.qingline.net/", supported: true },
  { id: "yuketang", name: "雨课堂", entry: "https://changjiang.yuketang.cn/", supported: true },
  { id: "zhidao", name: "知到", entry: "", supported: false, note: "即将支持" },
];

export function canStart(input: {
  apiKeyReady: boolean;
  platformId: string;
  accountId: string;
  link: string;
}): boolean {
  return Boolean(
    input.apiKeyReady &&
      input.platformId &&
      input.accountId &&
      input.link.trim().length > 0,
  );
}

export function accountNameError(
  name: string,
  existing: { id?: string; name: string; platform: string }[],
  platformId: string,
  excludeId?: string,
): string | null {
  const trimmed = name.trim();
  if (!trimmed) return "请输入账号名称";
  const duplicate = existing.some(
    (account) =>
      (!excludeId || account.id !== excludeId) &&
      account.platform === platformId &&
      account.name.trim().toLowerCase() === trimmed.toLowerCase(),
  );
  if (duplicate) return "该平台下已有同名账号";
  return null;
}
