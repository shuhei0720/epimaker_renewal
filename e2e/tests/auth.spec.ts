import { expect, test } from "@playwright/test";
import type { Page } from "@playwright/test";
import { episode, heading, linkIn, login, seed, stateOf, unique, user, waitForMail } from "./support.ts";

const VERIFY_SUBJECT = "メールアドレスの確認";

test("登録すると確認待ち画面に移り、メールのリンクを開くとみんなの投稿に着く（AUTH-01〜03）", async ({ page }) => {
  const email = `${unique("new")}@example.com`;
  await page.goto("/register");
  await page.getByLabel("名前").fill("新しい会員");
  await page.getByLabel("メールアドレス").fill(email);
  await page.getByLabel("パスワード", { exact: true }).fill("password123");
  await page.getByLabel("パスワードを再入力").fill("password123");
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

async function registerNew(page: Page): Promise<string> {
  const email = `${unique("fresh")}@example.com`;
  await page.goto("/register");
  await page.getByLabel("名前").fill("確認前の会員");
  await page.getByLabel("メールアドレス").fill(email);
  await page.getByLabel("パスワード", { exact: true }).fill(seed().password);
  await page.getByLabel("パスワードを再入力").fill(seed().password);
  await page.getByRole("button", { name: "登録", exact: true }).click();
  await expect(page.getByRole("button", { name: "メールアドレス確認リンクの再送" })).toBeVisible();
  return email;
}

test("ログアウトした状態で確認リンクを開いても、ログインすれば確認が完了する（AUTH-02）", async ({ page }) => {
  const email = await registerNew(page);
  const mail = await waitForMail(email, VERIFY_SUBJECT);
  await page.getByRole("button", { name: "ログアウト" }).click();
  await expect(page).toHaveURL(/\/$/);

  // 別の端末でメールを開いた場合に当たる：未ログインでリンクを開く
  await page.goto(linkIn(mail));
  await expect(page).toHaveURL(/\/login\?next=/);
  await page.getByLabel("メールアドレス").fill(email);
  await page.getByLabel("パスワード", { exact: true }).fill(seed().password);
  await page.getByRole("button", { name: "ログイン", exact: true }).click();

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
  await page.getByLabel("メールアドレス").fill(email);
  await page.getByLabel("パスワード", { exact: true }).fill(seed().password);
  await page.getByRole("button", { name: "ログイン", exact: true }).click();
  await expect(heading(page, "アカウント")).toBeVisible();
  await expect(page).toHaveURL(/\/profile$/);
});

test("利用開始前でも開けるページを開こうとして登録した場合も、確認待ち画面に移る（AUTH-01）", async ({ page }) => {
    const target = `/user/${user("alice").id}`;
    await page.goto(target);
    await expect(page).toHaveURL(new RegExp(`/login\\?next=${encodeURIComponent(target)}$`));
    await page.getByRole("link", { name: "ご登録はこちら" }).click();
    await page.getByLabel("名前").fill("寄り道した会員");
    await page.getByLabel("メールアドレス").fill(`${unique("detour")}@example.com`);
    await page.getByLabel("パスワード", { exact: true }).fill(seed().password);
    await page.getByLabel("パスワードを再入力").fill(seed().password);
    await page.getByRole("button", { name: "登録", exact: true }).click();

    await expect(page.getByText("ご登録頂きありがとうございます。", { exact: false })).toBeVisible();
    await expect(page.getByRole("button", { name: "メールアドレス確認リンクの再送" })).toBeVisible();
    await expect(page).toHaveURL(new RegExp(`/verify-email\\?next=${encodeURIComponent(target)}$`));
});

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
  await page.route("**/api/auth/me", (route) =>
    route.fulfill({ status: 500, contentType: "application/json", body: JSON.stringify({ message: "エラーが発生しました。", code: "internal_error", errors: {}, request_id: "req-e2e-4" }) }),
  );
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
    await page.route("**/api/auth/me", (route) =>
      route.fulfill({ status: 500, contentType: "application/json", body: JSON.stringify({ message: "エラーが発生しました。", code: "internal_error", errors: {}, request_id: "req-e2e-5" }) }),
    );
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
  await page.route("**/api/auth/me", (route) =>
    route.fulfill({
      status: 500,
      contentType: "application/json",
      body: JSON.stringify({ message: "エラーが発生しました。", code: "internal_error", errors: {}, request_id: "req-e2e-1" }),
    }),
  );
  await page.goto("/episode");
  await expect(page.getByText("お問い合わせ番号：req-e2e-1")).toBeVisible();
  await expect(page).toHaveURL(/\/episode$/);
  await context.close();
});

test("ログアウトに失敗したら、その場にエラーを出す（AUTH-05）", async ({ browser }) => {
  const context = await browser.newContext({ storageState: stateOf("alice") });
  const page = await context.newPage();
  await page.route("**/api/auth/logout", (route) =>
    route.fulfill({
      status: 500,
      contentType: "application/json",
      body: JSON.stringify({ message: "エラーが発生しました。", code: "internal_error", errors: {}, request_id: "req-e2e-2" }),
    }),
  );
  await page.goto("/episode");
  await page.getByRole("button", { name: user("alice").name }).click();
  await page.getByRole("menuitem", { name: "ログアウト" }).click();
  await expect(page.getByRole("alert")).toContainText("お問い合わせ番号：req-e2e-2");
  await expect(page).toHaveURL(/\/episode$/);
  await context.close();
});

test("1MBを超える画像を選ぶと、登録の欄にエラーが出て送信されない（C-15・D-09）", async ({ page }) => {
  const sent: string[] = [];
  page.on("request", (request) => {
    if (request.url().includes("/api/auth/register")) sent.push(request.url());
  });
  await page.goto("/register");
  await page.getByLabel("名前").fill("大きい画像の人");
  await page.getByLabel("メールアドレス").fill(`${unique("big")}@example.com`);
  await page.getByLabel("パスワード", { exact: true }).fill(seed().password);
  await page.getByLabel("パスワードを再入力").fill(seed().password);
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
  await page.getByLabel("メールアドレス").fill(user("dave").email);
  await page.getByLabel("パスワード", { exact: true }).fill(seed().password);
  await page.getByRole("button", { name: "ログイン", exact: true }).click();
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
  await page.getByLabel("メールアドレス").fill(member.email);
  await page.getByLabel("パスワード", { exact: true }).fill("new-password-456");
  await page.getByRole("button", { name: "ログイン", exact: true }).click();
  await expect(page).toHaveURL(/\/episode$/);

  // 同じリンクは1回しか使えない
  await page.context().clearCookies();
  await page.goto(link);
  await page.getByLabel("パスワード", { exact: true }).fill("another-password-789");
  await page.getByLabel("パスワードを再入力").fill("another-password-789");
  await page.getByRole("button", { name: "パスワードのリセット" }).click();
  await expect(page.getByText("このリセットURLは無効です。")).toBeVisible();
});

// この検証環境は、Google と LINE を設定済み、X を未設定にしてある（e2e/support/start_backend.sh）
const CONFIGURED = [
  ["Google", "google"],
  ["LINE", "line"],
] as const;

for (const [path, action] of [
  ["/login", "ログイン"],
  ["/register", "登録"],
] as const) {
  test(`${path} には設定済みのSNSのボタンだけが出て、文言が「${action}」になる（AUTH-07）`, async ({ page }) => {
    await page.goto(path);
    for (const [name, id] of CONFIGURED) {
      await expect(page.getByRole("link", { name: `${name}アカウントで${action}` })).toHaveAttribute(
        "href",
        `/api/auth/${id}/redirect`,
      );
    }
    // 設定の無いSNSのボタンは出さない（押しても必ず失敗するため）
    await expect(page.getByRole("link", { name: `Xアカウントで${action}` })).toHaveCount(0);
    await expect(page.getByRole("separator")).toHaveCount(1);
  });

  test(`${path}：SNSが1つも設定されていなければ、ボタンも区切り線も出ず、フォームは使える（AUTH-07）`, async ({ page }) => {
    await page.route("**/api/auth/providers", (route) => route.fulfill({ json: { providers: [] } }));
    const listed = page.waitForResponse("**/api/auth/providers");
    await page.goto(path);
    await listed;
    await expect(page.getByLabel("メールアドレス")).toBeVisible();
    await expect(page.getByRole("link", { name: /アカウントで/ })).toHaveCount(0);
    await expect(page.getByRole("separator")).toHaveCount(0);
  });
}

test("SNSの一覧を取得できなくても、ログイン画面はボタン無しで使える（AUTH-07）", async ({ page }) => {
  let calls = 0;
  await page.route("**/api/auth/providers", async (route) => {
    calls += 1;
    await route.fulfill({ status: 500, json: { message: "x" } });
  });
  await page.goto("/login");
  await expect(page.getByLabel("メールアドレス")).toBeVisible();
  // 失敗が確定する（1回だけ再試行する）のを待ってから、出ていないことを確かめる
  await expect.poll(() => calls).toBeGreaterThanOrEqual(2);
  await expect(page.getByRole("link", { name: /アカウントで/ })).toHaveCount(0);
  await expect(page.getByRole("separator")).toHaveCount(0);

  await page.getByLabel("メールアドレス").fill(user("alice").email);
  await page.getByLabel("パスワード", { exact: true }).fill(seed().password);
  await page.getByRole("button", { name: "ログイン", exact: true }).click();
  await expect(page).toHaveURL(/\/episode$/);
});

test("SNSの一覧の取得に失敗しても、この画面に戻ってきたときに取り直してボタンが出る（AUTH-07）", async ({ page }) => {
  let calls = 0;
  let failing = true;
  await page.route("**/api/auth/providers", async (route) => {
    calls += 1;
    if (failing) await route.fulfill({ status: 500, json: { message: "x" } });
    else await route.fallback();
  });
  await page.goto("/login");
  await expect(page.getByLabel("メールアドレス")).toBeVisible();
  await expect.poll(() => calls).toBeGreaterThanOrEqual(2);
  await expect(page.getByRole("link", { name: /アカウントで/ })).toHaveCount(0);

  // ここからは本物のサーバーが答える。
  // 別のタブから戻ってきたとき（画面が再び見えたとき）の合図を送る。
  // 失敗が確定する前の合図は効かないので、ボタンが出るまで繰り返す
  failing = false;
  await expect(async () => {
    await page.evaluate(() => window.dispatchEvent(new Event("visibilitychange")));
    await expect(page.getByRole("link", { name: "Googleアカウントでログイン" })).toBeVisible({ timeout: 1000 });
  }).toPass();
  await expect(page.getByRole("separator")).toHaveCount(1);
});

test("SNSの一覧は最初に1回だけ取り、時間がたってからログイン画面を開いても取り直さない（AUTH-07）", async ({ page }) => {
  let calls = 0;
  page.on("request", (request) => {
    if (new URL(request.url()).pathname === "/api/auth/providers") calls += 1;
  });
  await page.clock.install();
  const listed = page.waitForResponse("**/api/auth/providers");
  await page.goto("/");
  await listed;

  // 画面が使っていない取得結果は、何もしなければ5分で捨てられる。それより長く置く
  await page.clock.fastForward("10:00");
  await page.getByRole("navigation", { name: "トップのメニュー" }).getByRole("link", { name: "ログイン" }).click();
  await expect(page.getByRole("link", { name: "Googleアカウントでログイン" })).toBeVisible();
  expect(calls).toBe(1);
});

test("開こうとしていたページがあれば、SNSボタンがその行き先を預ける（AUTH-08）", async ({ page }) => {
  await page.goto("/profile");
  await expect(page).toHaveURL(/\/login\?next=%2Fprofile$/);
  for (const [name, id] of CONFIGURED) {
    await expect(page.getByRole("link", { name: `${name}アカウントでログイン` })).toHaveAttribute(
      "href",
      `/api/auth/${id}/redirect?next=%2Fprofile`,
    );
  }

  await page.goto("/register?next=%2Fepisode%3Fpage%3D2");
  await expect(page.getByRole("link", { name: "LINEアカウントで登録" })).toHaveAttribute(
    "href",
    "/api/auth/line/redirect?next=%2Fepisode%3Fpage%3D2",
  );

  // サイトの外を指す行き先は預けない
  await page.goto("/login?next=https%3A%2F%2Fevil.example%2F");
  await expect(page.getByRole("link", { name: "Googleアカウントでログイン" })).toHaveAttribute(
    "href",
    "/api/auth/google/redirect",
  );
});

test("SNSログインに失敗して戻っても、開こうとしていたページへログイン後に着く（AUTH-08）", async ({ page }) => {
  await page.goto("/profile");
  await expect(page).toHaveURL(/\/login\?next=%2Fprofile$/);

  // 設定の無い X のログインを始めると、サーバーは認可画面へ送らず、失敗としてログイン画面へ戻す（外部へは出ない）
  await page.goto("/api/auth/x/redirect?next=%2Fprofile");
  await expect(page.getByText("Xでのログインに失敗しました。もう一度お試しください。")).toBeVisible();
  await expect(page).toHaveURL(/\/login\?error=x&next=%2Fprofile$/);
  await expect(page.getByRole("link", { name: "Googleアカウントでログイン" })).toHaveAttribute(
    "href",
    "/api/auth/google/redirect?next=%2Fprofile",
  );

  await page.getByLabel("メールアドレス").fill(user("alice").email);
  await page.getByLabel("パスワード", { exact: true }).fill(seed().password);
  await page.getByRole("button", { name: "ログイン", exact: true }).click();
  await expect(heading(page, "アカウント")).toBeVisible();
  await expect(page).toHaveURL(/\/profile$/);
});

test("SNSログインに失敗して戻ると、SNS名つきの文言が出る（AUTH-07）", async ({ page }) => {
  await page.goto("/login?error=line");
  await expect(page.getByText("LINEでのログインに失敗しました。もう一度お試しください。")).toBeVisible();
});
