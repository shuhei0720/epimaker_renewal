import { expect, test } from "@playwright/test";
import { episode, heading, stateOf, user } from "./support.ts";

// UI-08：旧サイトと同じURLを直接開けること

test.describe("会員", () => {
  test.use({ storageState: stateOf("alice") });

  const pages: [string | (() => string), string | (() => string)][] = [
    ["/", "EpiMaker"],
    ["/episode", "みんなのエピソード一覧"],
    ["/ranking", "いいねランキング"],
    ["/episode/create", "エピソード作成画面"],
    [() => `/episode/show/${episode("alice_public").id}`, "エピソード詳細画面"],
    [() => `/episode/${episode("alice_public").id}/edit`, "エピソード編集画面"],
    ["/episode/myepisode", "自分のエピソード一覧"],
    ["/episode/mycomment", "コメントしたエピソード一覧"],
    ["/episode/mynice", "いいねしたエピソード一覧"],
    [() => `/user/${user("alice").id}`, () => `${user("alice").name} のプロフィール`],
    ["/profile", "アカウント"],
    ["/manual", "サイトの使い方"],
    ["/contact/create", "お問い合わせ"],
    ["/privacy-policy", "プライバシーポリシー"],
    ["/terms-of-service", "利用規約"],
  ];

  test("会員が開けるURLは、それぞれの見出しを出す。ブラウザのエラーも出ない", async ({ page }) => {
    // セキュリティヘッダー（CSP）が画面の読み込みを止めていないことも、ここで見る
    const problems: string[] = [];
    page.on("console", (message) => {
      if (message.type() === "error") problems.push(message.text());
    });
    page.on("pageerror", (error) => problems.push(String(error)));

    for (const [path, title] of pages) {
      const url = typeof path === "string" ? path : path();
      const response = await page.goto(url);
      expect(response?.headers()["content-security-policy"], url).toContain("default-src 'self'");
      await expect(heading(page, typeof title === "string" ? title : title()), url).toBeVisible();
      // 画像がすべて実際に表示できている（パスの間違いは alt だけ見ていても気づけない）
      await page.waitForLoadState("networkidle");
      const broken = await page
        .locator("img")
        .evaluateAll((images) =>
          (images as HTMLImageElement[])
            .filter((image) => image.loading !== "lazy" && (!image.complete || image.naturalWidth === 0))
            .map((image) => image.src),
        );
      expect(broken, url).toEqual([]);
    }
    expect(problems).toEqual([]);
  });
});

test.describe("管理者", () => {
  test.use({ storageState: stateOf("admin") });
  test("管理者用のURLを開ける", async ({ page }) => {
    await page.goto("/profile/index");
    await expect(heading(page, "ユーザー一覧")).toBeVisible();
    await page.goto(`/profile/adedit/${user("alice").id}`);
    await expect(heading(page, "アカウント")).toBeVisible();
    await expect(page.getByLabel("名前")).toHaveValue(user("alice").name);
  });
});

test("ゲスト用のURLは、それぞれのボタンを出す", async ({ page }) => {
  for (const [path, button] of [
    ["/login", "ログイン"],
    ["/register", "登録"],
    ["/forgot-password", "パスワードリセットメールを送信"],
    ["/reset-password/some-token?email=someone%40example.com", "パスワードのリセット"],
  ] as const) {
    await page.goto(path);
    await expect(page.getByRole("button", { name: button, exact: true }), path).toBeVisible();
    await expect(page.getByRole("link", { name: "EpiMaker トップへ" }), path).toBeVisible();
  }
  await page.goto("/verify-email");
  await expect(page).toHaveURL(/\/login\?next=%2Fverify-email$/);
});
