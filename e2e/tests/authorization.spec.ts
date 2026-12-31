import { expect, test } from "@playwright/test";
import { episode, heading, stateOf, user } from "./support.ts";

const FORBIDDEN = "このページを表示する権限がありません。";
const NOT_FOUND = "ページが見つかりません。";

test.describe("一般会員から見た他人のエピソード", () => {
  test.use({ storageState: stateOf("bob") });

  test("他人の非公開エピソードのURLを直接開くと「ページが見つかりません。」", async ({ page }) => {
    await page.goto(`/episode/show/${episode("alice_private").id}`);
    await expect(heading(page, NOT_FOUND)).toBeVisible();
    await expect(page.getByText("アリスだけが読める本文です。", { exact: false })).toHaveCount(0);
    await page.goto(`/episode/${episode("alice_private").id}/edit`);
    await expect(heading(page, NOT_FOUND)).toBeVisible();
  });

  test("他人の公開エピソードには、編集・削除・公開切り替え・Xで共有が出ない", async ({ page }) => {
    await page.goto(`/episode/show/${episode("alice_public").id}`);
    await expect(page.getByRole("heading", { name: episode("alice_public").title })).toBeVisible();
    await expect(page.getByRole("link", { name: "編集" })).toHaveCount(0);
    await expect(page.getByRole("button", { name: "削除", exact: true })).toHaveCount(0);
    await expect(page.getByRole("button", { name: "非公開にする" })).toHaveCount(0);
    await expect(page.getByRole("link", { name: "Xで共有" })).toHaveCount(0);
  });

  test("他人の編集画面と、管理者用のページは「権限がありません」", async ({ page }) => {
    await page.goto(`/episode/${episode("alice_public").id}/edit`);
    await expect(heading(page, FORBIDDEN)).toBeVisible();
    await page.goto("/profile/index");
    await expect(heading(page, FORBIDDEN)).toBeVisible();
    await page.goto(`/profile/adedit/${user("alice").id}`);
    await expect(heading(page, FORBIDDEN)).toBeVisible();
  });

  test("一般会員のメニューに「ユーザー一覧」は無い", async ({ page }) => {
    await page.goto("/episode");
    const menu = page.getByRole("navigation", { name: "メインメニュー" });
    await expect(menu.getByRole("link", { name: "みんなの投稿🌐" })).toBeVisible();
    await expect(menu.getByRole("link", { name: "ユーザー一覧" })).toHaveCount(0);
  });

  test("存在しない番号や数字でない番号は「ページが見つかりません。」", async ({ page }) => {
    for (const path of ["/episode/show/99999999", "/episode/show/abc", "/user/99999999", "/user/abc"]) {
      await page.goto(path);
      await expect(heading(page, NOT_FOUND)).toBeVisible();
    }
  });
});

test.describe("作成者本人", () => {
  test.use({ storageState: stateOf("alice") });

  test("自分のエピソードには操作が出て、Xで共有のリンク先が規定の形になる（EP-11）", async ({ page }) => {
    const target = episode("alice_public");
    await page.goto(`/episode/show/${target.id}`);
    await expect(page.getByRole("link", { name: "編集" })).toHaveAttribute("href", `/episode/${target.id}/edit`);
    await expect(page.getByRole("button", { name: "削除", exact: true })).toBeVisible();
    await expect(page.getByRole("button", { name: "非公開にする" })).toBeVisible();

    const share = page.getByRole("link", { name: "Xで共有" });
    await expect(share).toHaveAttribute("target", "_blank");
    const href = (await share.getAttribute("href")) ?? "";
    expect(href.startsWith("https://twitter.com/intent/tweet?text=")).toBe(true);
    const text = new URL(href).searchParams.get("text") ?? "";
    expect(text.startsWith(`${target.title} - アリスが書いた公開の本文です。`)).toBe(true);
    expect(text.endsWith(" #エピソード #epimaker")).toBe(true);
  });
});

test.describe("管理者", () => {
  test.use({ storageState: stateOf("admin") });

  test("メニューに「ユーザー一覧」があり、他人のエピソードは削除だけできる", async ({ page }) => {
    await page.goto(`/episode/show/${episode("alice_public").id}`);
    const menu = page.getByRole("navigation", { name: "メインメニュー" });
    await expect(menu.getByRole("link", { name: "ユーザー一覧" })).toHaveAttribute("href", "/profile/index");
    await expect(page.getByRole("button", { name: "削除", exact: true })).toBeVisible();
    await expect(page.getByRole("link", { name: "編集" })).toHaveCount(0);
    await expect(page.getByRole("button", { name: "非公開にする" })).toHaveCount(0);
    await expect(page.getByRole("link", { name: "Xで共有" })).toHaveCount(0);
  });
});

test.describe("利用開始前の会員", () => {
  test.use({ storageState: stateOf("pending") });

  test("管理者用のページを開いても確認待ち画面に移る", async ({ page }) => {
    await page.goto("/profile/index");
    await expect(page).toHaveURL(/\/verify-email\?next=%2Fprofile%2Findex$/);
    await expect(page.getByRole("button", { name: "メールアドレス確認リンクの再送" })).toBeVisible();
  });

  test("ユーザーページとアカウント編集は、利用開始前でも開ける", async ({ page }) => {
    await page.goto(`/user/${user("alice").id}`);
    await expect(heading(page, `${user("alice").name} のプロフィール`)).toBeVisible();
    await page.goto("/profile");
    await expect(heading(page, "アカウント")).toBeVisible();
  });
});

test.describe("ゲスト", () => {
  for (const path of ["/episode", "/episode/create", "/profile", "/profile/index", "/user/1"]) {
    test(`${path} を開くとログイン画面に移る`, async ({ page }) => {
      await page.goto(path);
      await expect(page).toHaveURL(new RegExp(`/login\\?next=${encodeURIComponent(path)}$`));
    });
  }
});
