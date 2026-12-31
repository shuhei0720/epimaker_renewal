import { expect, test } from "@playwright/test";
import {
  VERIFY_SUBJECT,
  fillRegistration,
  heading,
  linkIn,
  login,
  registerNew,
  stateOf,
  submitLogin,
  unique,
  user,
  waitForMail,
} from "./support.ts";

test("登録すると確認待ち画面に移り、メールのリンクを開くとみんなの投稿に着く（AUTH-01〜03）", async ({ page }) => {
  const email = `${unique("new")}@example.com`;
  await page.goto("/register");
  await fillRegistration(page, { name: "新しい会員", email, password: "password123" });
  await page.getByRole("button", { name: "登録", exact: true }).click();

  await expect(page).toHaveURL(/\/verify-email(\?|$)/);
  await expect(page.getByText("ご登録頂きありがとうございます。", { exact: false })).toBeVisible();

  const mail = await waitForMail(email, VERIFY_SUBJECT);
  expect(mail.text).toContain("ご登録ありがとうございます。");
  await page.goto(linkIn(mail));
  await expect(heading(page, "みんなのエピソード一覧")).toBeVisible();
  await expect(page).toHaveURL(/\/episode$/);
});

test("登録の入力エラーは欄の下に出て、入力が残る（CM0-01）", async ({ page }) => {
  const submit = page.getByRole("button", { name: "登録", exact: true });
  await page.goto("/register");
  await page.getByLabel("名前").fill("重複さん");
  await page.getByLabel("メールアドレス").fill(user("alice").email);

  // 1) 文字数が足りない
  await page.getByLabel("パスワード", { exact: true }).fill("short");
  await page.getByLabel("パスワードを再入力").fill("short");
  await submit.click();
  await expect(page.getByText("パスワードは、8文字以上で指定してください。")).toBeVisible();
  await expect(page.getByLabel("名前")).toHaveValue("重複さん");

  // 2) 再入力が一致しない
  await page.getByLabel("パスワード", { exact: true }).fill("password123");
  await page.getByLabel("パスワードを再入力").fill("different123");
  await submit.click();
  await expect(page.getByText("パスワードと確認フィールドが一致していません。")).toBeVisible();
  await expect(page.getByText("パスワードは、8文字以上で指定してください。")).toHaveCount(0);

  // 3) 登録済みのメールアドレス
  await page.getByLabel("パスワードを再入力").fill("password123");
  await submit.click();
  await expect(page.getByText("メールアドレスの値は既に存在しています。")).toBeVisible();
  await expect(page.getByLabel("メールアドレス")).toHaveValue(user("alice").email);
  await expect(page).toHaveURL(/\/register$/);
});

test.describe("利用開始前の会員", () => {
  test.use({ storageState: stateOf("pending") });

  test("会員ページを開くと確認待ち画面に戻され、再送すると文言が出てメールが届く（AUTH-03）", async ({ page }) => {
    await page.goto("/ranking");
    await expect(page).toHaveURL(/\/verify-email\?next=%2Franking$/);
    await page.getByRole("button", { name: "メールアドレス確認リンクの再送" }).click();
    await expect(
      page.getByText("ユーザ登録時に入力頂いたメールアドレス宛にメールアドレス確認リンクを再送しました"),
    ).toBeVisible();
    await waitForMail(user("pending").email, VERIFY_SUBJECT);
    await expect(page.getByRole("button", { name: "ログアウト" })).toBeVisible();
  });
});

test("利用開始前に開こうとしたページへ、メール確認のあとで着く（AUTH-08）", async ({ page }) => {
  const member = user("pending2");
  await login(page, member.email);
  await expect(page).toHaveURL(/\/verify-email/);
  await page.goto("/ranking");
  await expect(page).toHaveURL(/\/verify-email\?next=%2Franking$/);
  await page.getByRole("button", { name: "メールアドレス確認リンクの再送" }).click();
  const mail = await waitForMail(member.email, VERIFY_SUBJECT);
  await page.goto(linkIn(mail));
  await expect(heading(page, "いいねランキング")).toBeVisible();
  await expect(page).toHaveURL(/\/ranking$/);
});

test("ログアウトした状態で確認リンクを開いても、ログインすれば確認が完了する（AUTH-02）", async ({ page }) => {
  const email = await registerNew(page);
  const mail = await waitForMail(email, VERIFY_SUBJECT);
  await page.getByRole("button", { name: "ログアウト" }).click();
  await expect(page).toHaveURL(/\/$/);

  // 別の端末でメールを開いた場合に当たる：未ログインでリンクを開く
  await page.goto(linkIn(mail));
  await expect(page).toHaveURL(/\/login\?next=/);
  await submitLogin(page, email);

  await expect(heading(page, "みんなのエピソード一覧")).toBeVisible();
  await expect(page).toHaveURL(/\/episode$/);
});

test("確認リンクを別のタブで開いても、開こうとしていたページへ着く（AUTH-08）", async ({ page, context }) => {
  const email = await registerNew(page);
  await page.goto("/ranking");
  await expect(page).toHaveURL(/\/verify-email\?next=%2Franking$/);

  // メールのリンクは、ふつう新しいタブで開かれる
  const mail = await waitForMail(email, VERIFY_SUBJECT);
  const tab = await context.newPage();
  await tab.goto(linkIn(mail));
  await expect(heading(tab, "いいねランキング")).toBeVisible();
  await expect(tab).toHaveURL(/\/ranking$/);

  // 確認が済んだあとで元のタブの「再送」を押しても、嘘の「再送しました」は出ず、先へ進む
  await page.getByRole("button", { name: "メールアドレス確認リンクの再送" }).click();
  await expect(heading(page, "いいねランキング")).toBeVisible();
  await expect(
    page.getByText("ユーザ登録時に入力頂いたメールアドレス宛にメールアドレス確認リンクを再送しました"),
  ).toHaveCount(0);
});

test("利用開始前でも、開けるページへはログイン後にそのまま着く（AUTH-08）", async ({ page }) => {
  const email = await registerNew(page);
  await page.getByRole("button", { name: "ログアウト" }).click();
  await expect(page).toHaveURL(/\/$/);

  await page.goto("/profile");
  await expect(page).toHaveURL(/\/login\?next=%2Fprofile$/);
  await submitLogin(page, email);
  await expect(heading(page, "アカウント")).toBeVisible();
  await expect(page).toHaveURL(/\/profile$/);
});

test("利用開始前でも開けるページを開こうとして登録した場合も、確認待ち画面に移る（AUTH-01）", async ({ page }) => {
  const target = `/user/${user("alice").id}`;
  await page.goto(target);
  await expect(page).toHaveURL(new RegExp(`/login\\?next=${encodeURIComponent(target)}$`));
  await page.getByRole("link", { name: "ご登録はこちら" }).click();
  await fillRegistration(page, { name: "寄り道した会員", email: `${unique("detour")}@example.com` });
  await page.getByRole("button", { name: "登録", exact: true }).click();

  await expect(page.getByText("ご登録頂きありがとうございます。", { exact: false })).toBeVisible();
  await expect(page.getByRole("button", { name: "メールアドレス確認リンクの再送" })).toBeVisible();
  await expect(page).toHaveURL(new RegExp(`/verify-email\\?next=${encodeURIComponent(target)}$`));
});

test("1MBを超える画像を選ぶと、登録の欄にエラーが出て送信されない（C-15・D-09）", async ({ page }) => {
  const sent: string[] = [];
  page.on("request", (request) => {
    if (request.url().includes("/api/auth/register")) sent.push(request.url());
  });
  await page.goto("/register");
  await fillRegistration(page, { name: "大きい画像の人", email: `${unique("big")}@example.com` });
  await page
    .getByLabel("プロフィール画像", { exact: false })
    .setInputFiles({ name: "big.png", mimeType: "image/png", buffer: Buffer.alloc(1_048_577) });
  await expect(page.getByText("プロフィール画像は、1MB以下のファイルを指定してください。")).toBeVisible();

  await page.getByRole("button", { name: "登録", exact: true }).click();
  await expect(page.getByText("プロフィール画像は、1MB以下のファイルを指定してください。")).toBeVisible();
  await expect(page).toHaveURL(/\/register$/);
  expect(sent).toEqual([]);

  // 1MB ちょうどなら、画面では止めない（中身の検査はサーバーが行う）
  await page
    .getByLabel("プロフィール画像", { exact: false })
    .setInputFiles({ name: "edge.png", mimeType: "image/png", buffer: Buffer.alloc(1_048_576) });
  await expect(page.getByText("プロフィール画像は、1MB以下のファイルを指定してください。")).toHaveCount(0);
});

test("無効な確認リンクは文言と再送への案内を出す（AUTH-02）", async ({ browser }) => {
  const context = await browser.newContext({ storageState: stateOf("pending") });
  const page = await context.newPage();
  await page.goto("/verify-email/confirm?token=broken");
  await expect(page.getByText("この確認リンクは無効です。確認メールを再送してください。")).toBeVisible();
  await expect(page.getByRole("link", { name: "確認メールの再送はこちら" })).toBeVisible();
  await context.close();
});
