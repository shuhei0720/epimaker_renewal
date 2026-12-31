import { expect, test } from "@playwright/test";
import {
  VERIFY_SUBJECT,
  episode,
  expectImageLoaded,
  heading,
  linkIn,
  login,
  seed,
  stateOf,
  unique,
  user,
  waitForMail,
} from "./support.ts";

// 1×1 ピクセルの PNG（プロフィール画像のアップロード用）
const PNG = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==",
  "base64",
);

test.describe("ユーザーページ（PF-01〜04）", () => {
  test.describe("他の会員として", () => {
    test.use({ storageState: stateOf("bob") });

    test("レベル・経験値・バッジ・自己紹介が出て、非公開の投稿と「アカウント編集」は出ない", async ({ page }) => {
      const alice = user("alice");
      await page.goto(`/user/${alice.id}`);
      await expect(heading(page, `${alice.name} のプロフィール`)).toBeVisible();
      await expect(page.getByText("レベル: 2", { exact: true })).toBeVisible();
      await expect(page.getByText("0 / 510 XP", { exact: true })).toBeVisible();
      await expectImageLoaded(page.getByRole("img", { name: "レベルバッジ 1" }).first());
      await expect(page.getByText("アリスの自己紹介です。")).toBeVisible();
      await expect(page.getByRole("link", { name: "アカウント編集" })).toHaveCount(0);

      await expect(page.getByRole("tab", { name: "全ての投稿" })).toHaveAttribute("aria-selected", "true");
      await expect(page.getByRole("link", { name: episode("alice_public").title })).toBeVisible();
      await expect(page.getByRole("link", { name: episode("alice_private").title })).toHaveCount(0);
    });

    test("自己紹介のない会員は「自己紹介がありません。」", async ({ page }) => {
      await page.goto(`/user/${user("carol").id}`);
      await expect(page.getByText("自己紹介がありません。")).toBeVisible();
    });

    test("「いいねした投稿」「コメントした投稿」のタブに該当する投稿が出る", async ({ page }) => {
      await page.goto(`/user/${user("reader").id}`);
      await page.getByRole("tab", { name: "いいねした投稿" }).click();
      await expect(page.getByRole("tab", { name: "いいねした投稿" })).toHaveAttribute("aria-selected", "true");
      await expect(page.getByRole("article")).toHaveCount(1);
      await expect(page.getByRole("article")).toContainText(episode("rank1").title);

      await page.getByRole("tab", { name: "コメントした投稿" }).click();
      await expect(page.getByRole("article")).toHaveCount(1);
      await expect(page.getByRole("article")).toContainText(episode("alice_public").title);
    });

    test("ページを送ってもタブは変わらない。他人の「全ての投稿」は5件ずつ", async ({ page }) => {
      await page.goto(`/user/${user("carol").id}`);
      await expect(page.getByRole("article")).toHaveCount(5);

      await page.goto(`/user/${user("liker1").id}`);
      await page.getByRole("tab", { name: "いいねした投稿" }).click();
      await expect(page.getByRole("article")).toHaveCount(10);
      await page.getByRole("navigation", { name: "ページ送り" }).getByRole("link", { name: "2", exact: true }).click();
      await expect(page).toHaveURL(/tab=liked&page=2$/);
      await expect(page.getByRole("tab", { name: "いいねした投稿" })).toHaveAttribute("aria-selected", "true");
      await expect(page.getByRole("article")).toHaveCount(1);
    });
  });

  test.describe("本人として", () => {
    test.use({ storageState: stateOf("alice") });

    test("非公開の投稿と「アカウント編集」が出る", async ({ page }) => {
      await page.goto(`/user/${user("alice").id}`);
      await expect(page.getByRole("link", { name: episode("alice_private").title })).toBeVisible();
      await page.getByRole("link", { name: "アカウント編集" }).click();
      await expect(heading(page, "アカウント")).toBeVisible();
      await expect(page.getByText("アカウント情報とメールアドレスを更新できます")).toBeVisible();
      await expect(
        page.getByText("十分に長くランダムなパスワードを使用して、アカウントのセキュリティを高めましょう"),
      ).toBeVisible();
    });
  });
});

test.describe("アカウント編集（PF-05・PF-06）", () => {
  test("名前・自己紹介・画像を変えると「保存されました」が出て反映される", async ({ page }) => {
    const member = user("editor");
    const name = unique("編集後");
    await login(page, member.email);
    await expect(page).toHaveURL(/\/episode$/);
    await page.goto("/profile");
    await page.getByLabel("名前").fill(name);
    await page.getByLabel("自己紹介").fill("新しい自己紹介です。");
    await page.getByLabel("プロフィール画像（1MBまで）").setInputFiles({ name: "avatar.png", mimeType: "image/png", buffer: PNG });
    await page.getByRole("button", { name: "保存" }).first().click();
    await expect(page.getByText("保存されました")).toBeVisible();
    await expect(page.getByText("保存されました")).toBeHidden({ timeout: 5000 }); // 約2秒で消える

    await page.goto(`/user/${member.id}`);
    await expect(heading(page, `${name} のプロフィール`)).toBeVisible();
    await expect(page.getByText("新しい自己紹介です。")).toBeVisible();
    await expect(page.getByRole("img", { name: `${name} のプロフィール画像` })).toHaveAttribute(
      "src",
      new RegExp(`/api/users/${member.id}/avatar`),
    );
    await expect(page.getByRole("navigation", { name: "メインメニュー" }).getByRole("button", { name })).toBeVisible();
  });

  test("画像でないファイルを選ぶと、欄の下にエラーが出る", async ({ page }) => {
    await login(page, user("editor").email);
    await expect(page).toHaveURL(/\/episode$/);
    await page.goto("/profile");
    await page.getByLabel("プロフィール画像（1MBまで）").setInputFiles({ name: "note.png", mimeType: "image/png", buffer: Buffer.from("これは画像ではありません") });
    await page.getByRole("button", { name: "保存" }).first().click();
    await expect(page.getByText("プロフィール画像には画像ファイルを指定してください。")).toBeVisible();
  });

  test("別のタブで確認が済んでいたら、再送は「送信されました」と出さず、未確認の案内を消す", async ({ page, context }) => {
    const member = user("mailer2");
    const email = `${unique("verified-elsewhere")}@example.com`;
    await login(page, member.email);
    await expect(page).toHaveURL(/\/episode$/);
    await page.goto("/profile");
    await page.getByLabel("メールアドレス").fill(email);
    await page.getByLabel("現在のパスワード（メールアドレスの変更に必要です）").fill(seed().password);
    await page.getByRole("button", { name: "保存" }).first().click();
    const resend = page.getByRole("button", { name: "ここをクリックすると確認用メールを再送します" });
    await resend.click();
    const mail = await waitForMail(email, VERIFY_SUBJECT);

    // 画面を開き直して（送信済みの表示を消して）から、別のタブで確認を済ませる
    await page.reload();
    await expect(page.getByText("メールアドレスが未確認です")).toBeVisible();
    const tab = await context.newPage();
    await tab.goto(linkIn(mail));
    await expect(tab).toHaveURL(/\/episode$/);

    await resend.click();
    await expect(page.getByText("メールアドレスが未確認です")).toHaveCount(0);
    await expect(page.getByText("あなたのメールアドレスに確認用のリンクが送信されました")).toHaveCount(0);
  });

  test("1MBを超える画像・空のメールアドレスは、送信せずに欄の下でエラーにする", async ({ page }) => {
    const sent: string[] = [];
    page.on("request", (request) => {
      if (request.method() === "PATCH") sent.push(request.url());
    });
    await login(page, user("editor").email);
    await expect(page).toHaveURL(/\/episode$/);
    await page.goto("/profile");
    const save = page.getByRole("button", { name: "保存" }).first();

    await page
      .getByLabel("プロフィール画像（1MBまで）")
      .setInputFiles({ name: "big.png", mimeType: "image/png", buffer: Buffer.alloc(1_048_577) });
    await expect(page.getByText("プロフィール画像は、1MB以下のファイルを指定してください。")).toBeVisible();
    await save.click();
    expect(sent).toEqual([]);

    await page.getByLabel("プロフィール画像（1MBまで）").setInputFiles([]);
    await expect(page.getByText("プロフィール画像は、1MB以下のファイルを指定してください。")).toHaveCount(0);
    await page.getByLabel("メールアドレス").fill("  ");
    await save.click();
    await expect(page.getByText("メールアドレスは必ず指定してください。")).toBeVisible();
    await expect(page.getByText("保存されました")).toHaveCount(0);
    expect(sent).toEqual([]);
  });

  test("メールアドレスを変えると未確認の案内が出て、確認メールを再送できる", async ({ page }) => {
    const member = user("mailer");
    const email = `${unique("moved")}@example.com`;
    await login(page, member.email);
    await expect(page).toHaveURL(/\/episode$/);
    await page.goto("/profile");
    await page.getByLabel("メールアドレス").fill(email);
    await page.getByLabel("現在のパスワード（メールアドレスの変更に必要です）").fill(seed().password);
    await page.getByRole("button", { name: "保存" }).first().click();

    await expect(page.getByText("メールアドレスが未確認です")).toBeVisible();
    // 変更前のアドレスへ、変更の通知が届く
    await waitForMail(member.email, "メールアドレスが変更されました");
    await page.getByRole("button", { name: "ここをクリックすると確認用メールを再送します" }).click();
    await expect(page.getByText("あなたのメールアドレスに確認用のリンクが送信されました")).toBeVisible();
    await waitForMail(email, VERIFY_SUBJECT);
    // 未確認に戻ったので、会員ページは確認待ち画面に移る
    await page.goto("/episode");
    await expect(page).toHaveURL(/\/verify-email/);
  });

  test("現在のパスワードが違えばエラー。正しければ更新され、新しいパスワードでログインできる", async ({ page }) => {
    const member = user("passworder");
    await login(page, member.email);
    await expect(page).toHaveURL(/\/episode$/);
    await page.goto("/profile");
    const save = page.getByRole("button", { name: "保存" }).last();

    await page.getByLabel("現在のパスワード", { exact: true }).fill("wrong-password");
    await page.getByLabel("新しいパスワード").fill("changed-password-1");
    await page.getByLabel("パスワードを再入力").fill("changed-password-1");
    await save.click();
    await expect(page.getByText("パスワードが正しくありません。")).toBeVisible();

    await page.getByLabel("現在のパスワード", { exact: true }).fill(seed().password);
    await save.click();
    await expect(page.getByText("保存されました")).toBeVisible();
    await expect(page.getByLabel("新しいパスワード")).toHaveValue("");

    // 操作した端末はログインしたまま。ログアウトして新しいパスワードで入り直す
    await page.goto("/episode");
    await expect(heading(page, "みんなのエピソード一覧")).toBeVisible();
    await page.getByRole("button", { name: member.name }).click();
    await page.getByRole("menuitem", { name: "ログアウト" }).click();
    await expect(page).toHaveURL(/\/$/);
    await login(page, member.email, "changed-password-1");
    await expect(page).toHaveURL(/\/episode$/);
  });
});
