import { expect, test } from "@playwright/test";
import { heading, stateOf } from "./support.ts";

test.describe("トップ（UI-01）", () => {
  test("ゲストには題名・紹介文・3つのボタンと、右上のログイン・登録が出る", async ({ page }) => {
    await page.goto("/");
    await expect(heading(page, "EpiMaker")).toBeVisible();
    await expect(page.getByText("AIを使って手軽にエピソードトークを作ることができます。")).toBeVisible();
    await expect(page.getByRole("link", { name: "お問い合わせ" })).toHaveAttribute("href", "/contact/create");
    await expect(page.getByRole("link", { name: "ご登録はこちら" })).toHaveAttribute("href", "/register");
    await expect(page.getByRole("link", { name: "登録済みの方はこちら" })).toHaveAttribute("href", "/login");
    const menu = page.getByRole("navigation", { name: "トップのメニュー" });
    await expect(menu.getByRole("link", { name: "ログイン" })).toBeVisible();
    await expect(menu.getByRole("link", { name: "登録", exact: true })).toBeVisible();
    await expect(page.getByText("このサイトでは、日記感覚でエピソードトークを作ることができます。")).toBeVisible();
    await expect(page.getByText("@2024 EpiMaker")).toBeVisible();
    await expect(page).toHaveTitle("EpiMaker");
  });

  test.describe("会員", () => {
    test.use({ storageState: stateOf("alice") });
    test("右上が HOME になり、みんなの投稿へ移れる", async ({ page }) => {
      await page.goto("/");
      const menu = page.getByRole("navigation", { name: "トップのメニュー" });
      // ログイン状態の読み込みが終わってから「出ていないこと」を確かめる
      await expect(menu.getByRole("link", { name: "HOME" })).toBeVisible();
      await expect(menu.getByRole("link", { name: "ログイン" })).toHaveCount(0);
      await expect(menu.getByRole("link", { name: "登録", exact: true })).toHaveCount(0);
      await menu.getByRole("link", { name: "HOME" }).click();
      await expect(heading(page, "みんなのエピソード一覧")).toBeVisible();
    });
  });
});

test.describe("サイトの使い方（UI-04）", () => {
  test("ゲストで開けて、節を開閉できる", async ({ page }) => {
    await page.goto("/manual");
    await expect(heading(page, "サイトの使い方")).toBeVisible();
    const body = page.getByText("スマホユーザーの方は以下の設定をおすすめします。", { exact: false });
    await expect(body).toBeHidden();
    await page.getByText("【Tips】スマホユーザー向けの設定📱").click();
    await expect(body).toBeVisible();
    await expect(page.getByRole("img", { name: "スマホ設定" }).first()).toBeVisible();
    await page.getByText("【Tips】スマホユーザー向けの設定📱").click();
    await expect(body).toBeHidden();
  });
});

for (const [path, title, firstSection, firstText] of [
  ["/privacy-policy", "プライバシーポリシー", "収集する情報", "当サイトは、以下の情報を収集することがあります："],
  ["/terms-of-service", "利用規約", null, null],
] as const) {
  test(`${title}（UI-05）は節の見出しで開閉できる`, async ({ page }) => {
    await page.goto(path);
    await expect(heading(page, title)).toBeVisible();
    const sections = page.locator("details");
    await expect(sections.first()).toHaveAttribute("open", "");
    const summary = sections.first().locator("summary");
    if (firstSection) await expect(summary).toHaveText(new RegExp(firstSection));
    const content = firstText ? page.getByText(firstText) : sections.first().locator("div").first();
    await expect(content).toBeVisible();
    await summary.click();
    await expect(content).toBeHidden();
    await summary.click();
    await expect(content).toBeVisible();
    // 上部のロゴからトップへ戻れる（UI-03）
    await page.getByRole("link", { name: "EpiMaker トップへ" }).click();
    await expect(page).toHaveURL(/\/$/);
  });
}

test.describe("共通の部品", () => {
  test.use({ storageState: stateOf("alice") });
  test("会員画面のフッターに文言と規約類へのリンクがある（UI-03）", async ({ page }) => {
    await page.goto("/episode");
    const footer = page.getByRole("contentinfo");
    await expect(footer).toContainText("© All rights reserved by Epimaker.");
    await expect(footer.getByRole("link", { name: "プライバシーポリシー" })).toHaveAttribute("href", "/privacy-policy");
    await expect(footer.getByRole("link", { name: "利用規約" })).toHaveAttribute("href", "/terms-of-service");
  });

  test("存在しないページは「ページが見つかりません。」（CM0-05）", async ({ page }) => {
    await page.goto("/test");
    await expect(heading(page, "ページが見つかりません。")).toBeVisible();
  });
});

test("ブラウザのタブに出すアイコンが、中身のある画像として返る（UI-07）", async ({ page, request }) => {
  const response = await request.get("/favicon.ico");
  expect(response.status()).toBe(200);
  const icon = await response.body();
  // ICO 形式の先頭4バイト。空のファイルや、代わりに返った HTML を見分ける
  expect([...icon.subarray(0, 4)]).toEqual([0, 0, 1, 0]);
  // 続く2バイトは、入っている画像の枚数
  expect(icon.readUInt16LE(4)).toBeGreaterThan(0);

  await page.goto("/");
  await expect(page.locator('link[rel="icon"]')).toHaveAttribute("href", "/favicon.ico");
});

test("サイトマップ・マニフェスト・robots が返り、service worker は登録されない（UI-06・UI-07）", async ({ page, request }) => {
  const sitemap = await request.get("/sitemap.xml");
  expect(sitemap.headers()["content-type"]).toContain("application/xml");
  expect(await sitemap.text()).toContain("<urlset");

  const manifest = await request.get("/manifest.json");
  expect((await manifest.json()).name).toBe("EpiMaker");

  const robots = await (await request.get("/robots.txt")).text();
  expect(robots).toContain("Allow: /");
  // サイトマップの場所は、完全なURLで書く決まり（相対パスだと検索エンジンに読まれない）
  expect(robots).toMatch(/^Sitemap: https:\/\/[^/\s]+\/sitemap\.xml$/m);

  await page.goto("/");
  await expect(page.locator('meta[name="description"]')).toHaveAttribute("content", "AIを使ってエピソードトークが作れるサイト。");
  await expect(page.locator('link[rel="manifest"]')).toHaveAttribute("href", "/manifest.json");
  const registrations = await page.evaluate(async () => (await navigator.serviceWorker.getRegistrations()).length);
  expect(registrations).toBe(0);
});
