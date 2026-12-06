export type Platform = {
  id: string;
  name: string;
  entry: string;
  supported: boolean;
  note?: string;
};

export const PLATFORMS: Platform[] = [
  { id: "qingline", name: "清览题库", entry: "https://app.qingline.net/", supported: true },
  { id: "yuketang", name: "雨课堂", entry: "https://changjiang.yuketang.cn/", supported: true },
  { id: "zhidao", name: "知到", entry: "", supported: false, note: "即将支持" },
  { id: "custom", name: "自定义平台", entry: "", supported: true, note: "手动填链接" },
];

export function platformById(id: string): Platform | undefined {
  return PLATFORMS.find((platform) => platform.id === id);
}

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
