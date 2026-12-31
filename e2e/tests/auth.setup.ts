import { mkdirSync } from "node:fs";
import path from "node:path";
import { expect, test as setup } from "@playwright/test";
import { login, stateOf, user } from "./support.ts";

// 読み取り用・操作用の会員のログイン状態を、テストの前に1回だけ作って保存する。
// ログアウトやパスワード変更は会員の全端末に効くので、それらのテストは専用の会員で行う
const MEMBERS = ["admin", "alice", "carol", "reader", "bob", "dave", "empty", "limited", "pending", "commenter"];

for (const key of MEMBERS) {
  setup(`${key} としてログインしておく`, async ({ page }) => {
    mkdirSync(path.dirname(stateOf(key)), { recursive: true });
    await login(page, user(key).email);
    await expect(page).toHaveURL(key === "pending" ? /\/verify-email/ : /\/episode$/);
    await page.context().storageState({ path: stateOf(key) });
  });
}
