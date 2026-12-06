import { BrowserWindow, WebContentsView } from "electron";
import { partitionFor, type Account } from "./accounts";

export function createAccountView(win: BrowserWindow, account: Account): WebContentsView {
  const view = new WebContentsView({
    webPreferences: { partition: partitionFor(account.id) },
  });
  win.contentView.addChildView(view);
  const { width, height } = win.getContentBounds();
  view.setBounds({ x: 0, y: 0, width, height });
  void view.webContents.loadURL(account.url);
  return view;
}
