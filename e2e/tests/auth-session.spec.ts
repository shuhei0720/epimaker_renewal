import { expect, test } from "@playwright/test";
import { episode, heading, login, serverError, stateOf, submitLogin, user } from "./support.ts";

test("別のタブで会員が替わったら、前の会員のデータを画面に残さない", async ({ page, context }) => {
  const before = user("switch_a");
  const after = user("switch_b");
  await login(page, before.email);
  await expect(page).toHaveURL(/\/episode$/);
  await page.goto("/episode/myepisode");
  await expect(page.getByText(episode("switch_a_private").title)).toBeVisible();
  const profile = await context.newPage();
  await profile.goto("/profile");
  await expect(profile.getByLabel("名前")).toHaveValue(before.name);
  const draft = await context.newPage();
  await draft.goto("/episode/create");
  await draft.getByLabel("■タイトル(必須)").fill("切替前の人の書きかけ");

  // 別のタブでログアウトし、別の会員でログインする
  const other = await context.newPage();
  await other.goto("/episode");
  await other.getByRole("button", { name: before.name }).click();
  await other.getByRole("menuitem", { name: "ログアウト" }).click();
  await expect(other).toHaveURL(/\/$/);
  await login(other, after.email);
  await expect(other).toHaveURL(/\/episode$/);

  // 元のタブに戻る（タブが前面に出たときの合図を送る）
  for (const tab of [page, profile, draft]) {
    await tab.evaluate(() => window.dispatchEvent(new Event("visibilitychange")));
  }
  await expect(page.getByRole("navigation", { name: "メインメニュー" }).getByRole("button", { name: after.name })).toBeVisible();
  await expect(page.getByText(episode("switch_a_private").title)).toHaveCount(0);
  await expect(profile.getByLabel("名前")).toHaveValue(after.name);
  // 書きかけを残すと、そのまま投稿したときに別の会員の投稿になってしまう
  await expect(draft.getByLabel("■タイトル(必須)")).toHaveValue("");
});

test("ログイン状態を確かめられないときは、ログイン画面も出さずエラーを出す（CM0-06）", async ({ page }) => {
  await page.route("**/api/auth/me", (route) => route.fulfill(serverError("req-e2e-4")));
  await page.goto("/login");
  await expect(page.getByText("お問い合わせ番号：req-e2e-4")).toBeVisible();
  await expect(page.getByRole("button", { name: "ログイン", exact: true })).toHaveCount(0);
});

for (const scenario of [
  { name: "ログイン切れ", status: 401, code: "unauthenticated" },
  { name: "メール未確認", status: 403, code: "email_unverified" },
]) {
  test(`${scenario.name}と言われて状態を取り直せなかったら、白い画面や往復にせずエラーを出す（CM0-06）`, async ({ browser }) => {
    const context = await browser.newContext({ storageState: stateOf("alice") });
    const page = await context.newPage();
    await page.goto("/episode");
    await expect(heading(page, "みんなのエピソード一覧")).toBeVisible();

    // ここから先、ページのAPIは断られ、ログイン状態の取り直しも失敗する
    await page.route("**/api/auth/me", (route) => route.fulfill(serverError("req-e2e-5")));
    await page.route("**/api/episodes/ranking*", (route) =>
      route.fulfill({
        status: scenario.status,
        contentType: "application/json",
        body: JSON.stringify({ message: "利用できません。", code: scenario.code, errors: {}, request_id: "req-e2e-6" }),
      }),
    );
    await page.getByRole("navigation", { name: "メインメニュー" }).getByRole("link", { name: /いいねランキング/ }).click();

    await expect(page.getByText("お問い合わせ番号：req-e2e-5")).toBeVisible();
    await expect(page).toHaveURL(/\/ranking$/);
    await context.close();
  });
}

test("ログイン状態を確かめられないときは、ログイン画面へ移さずエラーを出す（CM0-06）", async ({ browser }) => {
  const context = await browser.newContext({ storageState: stateOf("alice") });
  const page = await context.newPage();
  await page.route("**/api/auth/me", (route) => route.fulfill(serverError("req-e2e-1")));
  await page.goto("/episode");
  await expect(page.getByText("お問い合わせ番号：req-e2e-1")).toBeVisible();
  await expect(page).toHaveURL(/\/episode$/);
  await context.close();
});

test("ログアウトに失敗したら、その場にエラーを出す（AUTH-05）", async ({ browser }) => {
  const context = await browser.newContext({ storageState: stateOf("alice") });
  const page = await context.newPage();
  await page.route("**/api/auth/logout", (route) => route.fulfill(serverError("req-e2e-2")));
  await page.goto("/episode");
  await page.getByRole("button", { name: user("alice").name }).click();
  await page.getByRole("menuitem", { name: "ログアウト" }).click();
  await expect(page.getByRole("alert")).toContainText("お問い合わせ番号：req-e2e-2");
  await expect(page).toHaveURL(/\/episode$/);
  await context.close();
});

test("ログインに失敗すると文言が出る（AUTH-04）", async ({ page }) => {
  await login(page, user("alice").email, "wrong-password");
  await expect(page.getByText("ログイン情報が存在しません。")).toBeVisible();
  await expect(page).toHaveURL(/\/login$/);
});

test("ログアウトするとトップに着く（AUTH-05）", async ({ page }) => {
  const member = user("leaver");
  await login(page, member.email);
  await expect(page).toHaveURL(/\/episode$/);
  await page.getByRole("button", { name: member.name }).click();
  await page.getByRole("menuitem", { name: "ログアウト" }).click();
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByRole("link", { name: "登録済みの方はこちら" })).toBeVisible();
  // ログアウト後は会員ページを開けない
  await page.goto("/episode");
  await expect(page).toHaveURL(/\/login\?next=%2Fepisode$/);
});

test("ゲストが会員ページを開くとログイン画面に移り、ログイン後に元のページへ戻る（AUTH-08）", async ({ page }) => {
  await page.goto("/ranking");
  await expect(page).toHaveURL(/\/login\?next=%2Franking$/);
  await submitLogin(page, user("dave").email);
  await expect(heading(page, "いいねランキング")).toBeVisible();
  await expect(page).toHaveURL(/\/ranking$/);
});

test.describe("ログイン済みの会員", () => {
  test.use({ storageState: stateOf("alice") });
  for (const path of ["/login", "/register", "/forgot-password", "/verify-email"]) {
    test(`${path} を開くとみんなの投稿へ移る（AUTH-03・AUTH-08）`, async ({ page }) => {
      await page.goto(path);
      await expect(page).toHaveURL(/\/episode$/);
    });
  }
});
