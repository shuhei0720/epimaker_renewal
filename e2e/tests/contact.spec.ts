import { expect, test } from "@playwright/test";
import { heading, stateOf, unique, waitForMail } from "./support.ts";

const SUBJECT = "お問い合わせを受け付けました";

test("ゲストが送信すると文言が出て、管理者宛と送信者宛のメールが届く（CT-01・CT-02）", async ({ page }) => {
  const email = `${unique("asker")}@example.com`;
  const title = unique("質問");
  await page.goto("/contact/create");
  await expect(heading(page, "お問い合わせ")).toBeVisible();
  const menu = page.getByRole("navigation", { name: "お問い合わせのメニュー" });
  await expect(menu.getByRole("link", { name: "ログイン" })).toHaveAttribute("href", "/login");
  await expect(menu.getByRole("link", { name: "新規登録" })).toHaveAttribute("href", "/register");

  // 空のまま送ると、欄ごとにエラーが出る
  await page.getByRole("button", { name: "送信する" }).click();
  await expect(page.getByText("件名は必ず指定してください。")).toBeVisible();
  await expect(page.getByText("本文は必ず指定してください。")).toBeVisible();

  await page.getByLabel("件名").fill(title);
  await page.getByLabel("本文").fill("使い方について教えてください。");
  await page.getByLabel("メールアドレス").fill(email);
  await page.getByRole("button", { name: "送信する" }).click();
  await expect(page.getByText("メールを送信しました。ご確認ください。")).toBeVisible();
  await expect(page.getByLabel("件名")).toHaveValue("");

  const toSender = await waitForMail(email, SUBJECT);
  expect(toSender.text).toContain("お問い合わせ内容は次のとおりです。");
  expect(toSender.text).toContain(title);
  expect(toSender.text).toContain("使い方について教えてください。");
  expect(toSender.text).toContain("担当者よりご連絡いたしますので、今しばらくお待ちください。");

  const toOwner = await waitForMail("owner@example.com", SUBJECT);
  expect(toOwner.reply_to).toContain("@example.com");
  // 上部のロゴからトップへ戻れる
  await page.getByRole("link", { name: "EpiMaker トップへ" }).click();
  await expect(page).toHaveURL(/\/$/);
});

test.describe("会員", () => {
  test.use({ storageState: stateOf("alice") });
  test("右上は「EpiMaker」になり、みんなの投稿へ移れる", async ({ page }) => {
    await page.goto("/contact/create");
    const menu = page.getByRole("navigation", { name: "お問い合わせのメニュー" });
    await expect(menu.getByRole("link", { name: "EpiMaker" })).toBeVisible();
    await expect(menu.getByRole("link", { name: "ログイン" })).toHaveCount(0);
    await expect(menu.getByRole("link", { name: "新規登録" })).toHaveCount(0);
    await menu.getByRole("link", { name: "EpiMaker" }).click();
    await expect(heading(page, "みんなのエピソード一覧")).toBeVisible();
  });
});
