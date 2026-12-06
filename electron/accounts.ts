export type Account = {
  id: string;
  name: string;
  platform: string;
  url: string;
};

export function partitionFor(accountId: string): string {
  return `persist:acct-${accountId}`;
}
