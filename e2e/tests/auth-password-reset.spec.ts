import { expect, test } from "@playwright/test";
import { linkIn, submitLogin, user, waitForMail } from "./support.ts";

test("パスワードを再設定して、新しいパスワードでログインできる（AUTH-06）", async ({ page }) => {
  const member = user("resetter");
  await page.goto("/login");
  await page.getByRole("link", { name: "パスワードを忘れた？" }).click();
  await expect(page.getByText("パスワードをお忘れですか？", { exact: false })).toBeVisible();
  await page.getByLabel("メールアドレス").fill(member.email);
  await page.getByRole("button", { name: "パスワードリセットメールを送信" }).click();
  await expect(page.getByText("パスワードリセットメールを送信しました。")).toBeVisible();

  const mail = await waitForMail(member.email, "パスワードのリセット方法について");
  const link = linkIn(mail);
  expect(link).toMatch(/\/reset-password\/[^?]+\?email=/);
  await page.goto(link);
  await expect(page.getByLabel("メールアドレス")).toHaveValue(member.email);
  await page.getByLabel("パスワード", { exact: true }).fill("new-password-456");
  await page.getByLabel("パスワードを再入力").fill("new-password-456");
  await page.getByRole("button", { name: "パスワードのリセット" }).click();

  await expect(page).toHaveURL(/\/login$/);
  await expect(page.getByText("パスワードをリセットしました。")).toBeVisible();
  await submitLogin(page, member.email, "new-password-456");
  await expect(page).toHaveURL(/\/episode$/);

  // 同じリンクは1回しか使えない
  await page.context().clearCookies();
  await page.goto(link);
  await page.getByLabel("パスワード", { exact: true }).fill("another-password-789");
  await page.getByLabel("パスワードを再入力").fill("another-password-789");
  await page.getByRole("button", { name: "パスワードのリセット" }).click();
  await expect(page.getByText("このリセットURLは無効です。")).toBeVisible();
});
