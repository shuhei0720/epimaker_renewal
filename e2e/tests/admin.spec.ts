import { expect, test } from "@playwright/test";
import { episode, heading, stateOf, unique, user } from "./support.ts";

test.use({ storageState: stateOf("admin") });

test("ユーザー一覧から編集画面へ。保存は編集画面のまま、ロールは付与・削除できる（AD-01〜03）", async ({ page }) => {
  const target = user("roleless");
  await page.goto("/profile/index");
  await expect(heading(page, "ユーザー一覧")).toBeVisible();
  for (const column of ["＃", "名前", "Email", "アバター", "編集", "削除"]) {
    await expect(page.getByRole("columnheader", { name: column, exact: true })).toBeVisible();
  }
  const row = page.getByRole("row").filter({ hasText: target.email });
  await expect(row).toContainText(target.name);
  await row.getByRole("link", { name: "編集" }).click();
  await expect(page).toHaveURL(new RegExp(`/profile/adedit/${target.id}$`));

  // パスワードの更新欄は出さない
  await expect(page.getByLabel("メールアドレス")).toHaveValue(target.email);
  await expect(page.getByText("パスワードの更新")).toHaveCount(0);
  await expect(page.getByLabel("新しいパスワード")).toHaveCount(0);

  const name = unique("改名");
  await page.getByLabel("名前").fill(name);
  await page.getByRole("button", { name: "保存" }).click();
  await expect(page.getByText("保存されました")).toBeVisible();
  await expect(page).toHaveURL(new RegExp(`/profile/adedit/${target.id}$`));
  await expect(page.getByLabel("名前")).toHaveValue(name);

  // ロール表：持っているロールは「付与」を、持っていないロールは「削除」を押せない
  await expect(page.getByRole("heading", { name: "役割付与・削除（アドミンユーザーにのみ表示）" })).toBeVisible();
  for (const column of ["役割", "付与", "削除"]) {
    await expect(page.getByRole("columnheader", { name: column, exact: true })).toBeVisible();
  }
  const adminRow = page.getByRole("row").filter({ has: page.getByRole("cell", { name: "admin", exact: true }) });
  const userRow = page.getByRole("row").filter({ has: page.getByRole("cell", { name: "user", exact: true }) });
  await expect(userRow.getByRole("button", { name: "役割付与" })).toBeDisabled();
  await expect(userRow.getByRole("button", { name: "役割削除" })).toBeEnabled();
  await expect(adminRow.getByRole("button", { name: "役割付与" })).toBeEnabled();
  await expect(adminRow.getByRole("button", { name: "役割削除" })).toBeDisabled();

  await adminRow.getByRole("button", { name: "役割付与" }).click();
  await expect(adminRow.getByRole("button", { name: "役割付与" })).toBeDisabled();
  await expect(adminRow.getByRole("button", { name: "役割削除" })).toBeEnabled();
  await adminRow.getByRole("button", { name: "役割削除" }).click();
  await expect(adminRow.getByRole("button", { name: "役割付与" })).toBeEnabled();
  await expect(adminRow.getByRole("button", { name: "役割削除" })).toBeDisabled();
});

test("会員を削除すると一覧のまま文言が出て、その人の投稿は「削除されたユーザー」になる（AD-01・AD-04）", async ({ page }) => {
  const target = user("victim");
  await page.goto("/profile/index");
  const row = page.getByRole("row").filter({ hasText: target.email });

  page.once("dialog", (dialog) => {
    expect(dialog.message()).toBe("本当に削除しますか？");
    void dialog.dismiss();
  });
  await row.getByRole("button", { name: "削除" }).click();
  await expect(row).toBeVisible();

  page.once("dialog", (dialog) => void dialog.accept());
  await row.getByRole("button", { name: "削除" }).click();
  await expect(page.getByText("ユーザーを削除しました")).toBeVisible();
  await expect(row).toHaveCount(0);
  await expect(page).toHaveURL(/\/profile\/index$/);

  await page.goto(`/episode/show/${episode("victim_public").id}`);
  const article = page.getByRole("article");
  await expect(article).toContainText("作成者：削除されたユーザー");
  await expect(article.getByRole("link", { name: /のプロフィール/ })).toHaveCount(0);
  const comment = page.getByRole("region", { name: "コメント" }).getByRole("listitem").filter({ hasText: "消える会員のコメントです。" });
  await expect(comment).toContainText("削除されたユーザー");

  // 一覧のカードでも、名前・リンク・バッジが出ない
  await page.goto("/ranking?page=2");
  const card = page.getByRole("article").filter({ hasText: episode("victim_public").title });
  if ((await card.count()) > 0) {
    await expect(card).toContainText("作成者：削除されたユーザー");
    await expect(card.getByRole("img", { name: /レベルバッジ/ })).toHaveCount(0);
  }
  await page.goto(`/user/${target.id}`);
  await expect(heading(page, "ページが見つかりません。")).toBeVisible();
});

test("管理者は自分自身を削除できない（AD-06）", async ({ page }) => {
  await page.goto("/profile/index");
  const row = page.getByRole("row").filter({ hasText: user("admin").email });
  page.once("dialog", (dialog) => void dialog.accept());
  await row.getByRole("button", { name: "削除" }).click();
  await expect(page.getByRole("alert")).toBeVisible();
  await expect(row).toBeVisible();
  await page.reload();
  await expect(heading(page, "ユーザー一覧")).toBeVisible();
});
