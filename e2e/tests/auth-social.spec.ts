import { expect, test } from "@playwright/test";
import { heading, submitLogin, user } from "./support.ts";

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

  await submitLogin(page, user("alice").email);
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

  await submitLogin(page, user("alice").email);
  await expect(heading(page, "アカウント")).toBeVisible();
  await expect(page).toHaveURL(/\/profile$/);
});

test("SNSログインに失敗して戻ると、SNS名つきの文言が出る（AUTH-07）", async ({ page }) => {
  await page.goto("/login?error=line");
  await expect(page.getByText("LINEでのログインに失敗しました。もう一度お試しください。")).toBeVisible();
});
