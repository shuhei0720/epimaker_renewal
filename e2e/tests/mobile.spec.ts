import { expect, test } from "@playwright/test";
import { heading, stateOf, unique, user } from "./support.ts";

test.use({ storageState: stateOf("dave") });

test("ハンバーガーメニューに名前とメールアドレスが出て、各ページへ移動できる（UI-02）", async ({ page }) => {
  const me = user("dave");
  await page.goto("/episode");
  const menu = page.getByRole("navigation", { name: "メインメニュー" });
  // 閉じている間は項目が見えない
  await expect(menu.getByRole("link", { name: "いいねランキング🏆" })).toBeHidden();

  for (const [item, title] of [
    ["いいねランキング🏆", "いいねランキング"],
    ["新規作成📄", "エピソード作成画面"],
    ["サイトの使い方📚", "サイトの使い方"],
    ["みんなの投稿🌐", "みんなのエピソード一覧"],
    ["プロフィール👤", `${me.name} のプロフィール`],
  ] as const) {
    await menu.getByRole("button", { name: "メニューを開閉する" }).click();
    await expect(menu.getByText(me.name, { exact: true })).toBeVisible();
    await expect(menu.getByText(me.email, { exact: true })).toBeVisible();
    await menu.getByRole("link", { name: item }).click();
    await expect(heading(page, title)).toBeVisible();
    // 移動するとメニューは閉じる
    await expect(menu.getByText(me.email, { exact: true })).toBeHidden();
  }
});

test("スマートフォン幅で、投稿・コメント・いいねを最後まで行える", async ({ page }) => {
  const title = unique("スマホの話");
  await page.goto("/episode/create");
  await page.getByLabel("■タイトル(必須)").fill(title);
  await page.getByLabel("■足りない所を補足して完成！（必須）").fill("スマホから書いた本文です。");
  await page.getByRole("button", { name: "投稿する" }).click();
  await expect(page.getByText("お疲れ様でした！エピソードを保存しました！")).toBeVisible();

  await page.goto("/episode");
  await page.getByRole("link", { name: title, exact: true }).click();
  await expect(heading(page, "エピソード詳細画面")).toBeVisible();

  const comments = page.getByRole("region", { name: "コメント" });
  await comments.getByPlaceholder("コメントを入力してください").fill("スマホからのコメントです。");
  await comments.getByRole("button", { name: "コメントする" }).click();
  await expect(comments.getByRole("listitem").filter({ hasText: "スマホからのコメントです。" })).toBeVisible();

  const article = page.getByRole("article");
  await article.getByRole("button", { name: "いいねする" }).click();
  await expect(article.getByLabel("いいねの数")).toHaveText("1");
  // 横にはみ出していない
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(0);
});

test("スマートフォン幅のページ送りは、矢印と番号だけを出す（CM0-03）", async ({ page }) => {
  await page.goto("/ranking");
  const pager = page.getByRole("navigation", { name: "ページ送り" });
  const next = pager.getByRole("link", { name: "次のページ" });
  await expect(next.getByText("›", { exact: true })).toBeVisible();
  await expect(next.getByText("次 »", { exact: true })).toBeHidden();
  await expect(pager.getByText("表示中：", { exact: false })).toBeHidden();
  await pager.getByRole("link", { name: "次のページ" }).click();
  await expect(page).toHaveURL(/\/ranking\?page=2$/);
});

// 320px は古い小型の端末、360px はよくある狭い幅、400px は文字の大きさを元に戻す境目
for (const width of [320, 360, 400]) {
  test(`幅 ${width}px でも、ユーザーページのタブが1行に収まる（NFR-05）`, async ({ page }) => {
    await page.setViewportSize({ width, height: 740 });
    await page.goto(`/user/${user("dave").id}`);
    await expect(page.getByRole("tab")).toHaveCount(3);
    for (const name of ["全ての投稿", "いいねした投稿", "コメントした投稿"]) {
      const box = await page.getByRole("tab", { name, exact: true }).boundingBox();
      // 1行なら 34〜38px。2行に折り返すと 50px を超える
      expect(box?.height ?? 0).toBeGreaterThan(0);
      expect(box?.height ?? 0).toBeLessThan(42);
    }
    // タブの列そのものが、縦にも横にも送れる状態（中身がはみ出した状態）になっていない
    const hidden = await page.getByRole("tablist", { name: "投稿の種類" }).evaluate((list) => ({
      across: list.scrollWidth - list.clientWidth,
      down: list.scrollHeight - list.clientHeight,
    }));
    expect(hidden).toEqual({ across: 0, down: 0 });
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(overflow).toBeLessThanOrEqual(0);
  });
}
