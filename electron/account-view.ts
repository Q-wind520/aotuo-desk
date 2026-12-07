import { BrowserWindow, WebContentsView } from "electron";
import { partitionFor, type Account } from "./accounts";

export type Bounds = { x: number; y: number; width: number; height: number };

export function createAccountView(
  win: BrowserWindow,
  account: Account,
  bounds: Bounds,
): WebContentsView {
  const view = new WebContentsView({
    webPreferences: { partition: partitionFor(account.id) },
  });
  win.contentView.addChildView(view);
  view.setBounds(bounds);
  view.webContents.setWindowOpenHandler(({ url }) => {
    if (/^https?:/i.test(url)) void view.webContents.loadURL(url);
    return { action: "deny" };
  });
  void view.webContents.loadURL(account.url);
  return view;
}
