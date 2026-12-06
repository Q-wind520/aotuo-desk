export type CdpTarget = {
  id: string;
  type: string;
  url: string;
  webSocketDebuggerUrl: string;
};

export function findTarget(targets: CdpTarget[], url: string): CdpTarget | undefined {
  const pages = targets.filter((target) => target.type === "page");
  return (
    pages.find((target) => target.url === url) ??
    pages.find((target) => url.startsWith(target.url) || target.url.startsWith(url))
  );
}
