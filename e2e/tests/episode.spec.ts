import { expect, test } from "@playwright/test";
import { episode, expectImageLoaded, heading, stateOf, unique, user } from "./support.ts";

const FIVE_W = [
  ["1.いつ？", "夏休みに"],
  ["2.どこで？", "海で"],
  ["3.だれが？", "兄が"],
  ["4.なにを？", "スイカを"],
  ["5.どうした？", "割った"],
  ["6.なぜ？", "楽しかったから"],
  ["7.どのように？", "目隠しをして"],
] as const;

function todayInJapan(): string {
  return new Intl.DateTimeFormat("ja-JP", {
    timeZone: "Asia/Tokyo",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date());
}

test.describe("エピソードの作成から削除まで（EP-01〜11）", () => {
  test.use({ storageState: stateOf("bob") });

  test("作成 → 一覧 → 詳細 → 編集 → 公開切り替え → 削除", async ({ page, browser }) => {
    const title = unique("海の話");

    // 作成画面：タイトルが空の間は案内が出ていて、送信できない
    await page.goto("/episode/create");
    await expect(heading(page, "エピソード作成画面")).toBeVisible();
    await expect(page.getByText("タイトルを入力してください。")).toBeVisible();
    await expect(page.getByRole("button", { name: "投稿する" })).toBeDisabled();
    await expect(page.getByText("【例】調子乗りの友達")).toBeVisible();
    await page.getByLabel("■タイトル(必須)").fill(title);
    await expect(page.getByText("タイトルを入力してください。")).toBeHidden();

    // 5W1H1D を入力すると要約が出る
    for (const [label, value] of FIVE_W) await page.getByLabel(label).fill(value);
    await expect(page.getByTestId("summary")).toHaveText(FIVE_W.map(([, value]) => value).join("、"));
    await page.getByLabel("8.この話で一番共感してほしい、面白ポイントは？").fill("割れ方");

    // 起承転結を本文に反映する
    await page.getByLabel("9.起(フリ：導入)").fill("起の一文。");
    await page.getByLabel("10.承(フリ：起の情報を深める)").fill("承の一文。");
    await page.getByLabel("11.転(フリ：話の山場。聞き手の興味関心を惹く)").fill("転の一文。");
    await page.getByLabel("12.結(オチ：最終的にどうなったか)").fill("結の一文。");
    const body = page.getByLabel("■足りない所を補足して完成！（必須）");
    await body.fill("消えるはずの下書き");
    await page.getByRole("button", { name: "起承転結の内容を反映" }).click();
    await expect(body).toHaveValue("起の一文。\n承の一文。\n転の一文。\n結の一文。");
    await expect(page.getByLabel("公開状態:")).toHaveValue("public");

    // 連打しても1件だけ保存され、作成画面のまま欄が空になる
    await page.getByRole("button", { name: "投稿する" }).dblclick();
    await expect(page.getByText("お疲れ様でした！エピソードを保存しました！")).toBeVisible();
    await expect(page).toHaveURL(/\/episode\/create$/);
    await expect(page.getByLabel("■タイトル(必須)")).toHaveValue("");
    await expect(body).toHaveValue("");
    await page.goto("/episode/myepisode");
    await expect(page.getByRole("link", { name: title, exact: true })).toHaveCount(1);

    // みんなの投稿から詳細へ
    await page.goto("/episode");
    await page.getByRole("link", { name: title, exact: true }).click();
    await expect(heading(page, "エピソード詳細画面")).toBeVisible();
    const detailUrl = page.url();
    const article = page.getByRole("article");
    await expect(article).toContainText(`作成者：${user("bob").name}`);
    await expect(article).toContainText(todayInJapan());
    const breakdown = page.locator("section", { hasText: "エピソード詳細" }).last();
    for (const text of [
      "いつ？ : 夏休みに",
      "どこで？：海で",
      "だれが？：兄が",
      "なにを？：スイカを",
      "どうした？：割った",
      "なぜ？：楽しかったから",
      "どうやって？：目隠しをして",
      "ポイント：割れ方",
      "起：起の一文。",
      "承：承の一文。",
      "転：転の一文。",
      "結：結の一文。",
    ]) {
      await expect(breakdown).toContainText(text);
    }

    // 編集画面には【例】と常時の案内が無く、保存しても編集画面のまま
    await page.getByRole("link", { name: "編集" }).click();
    await expect(heading(page, "エピソード編集画面")).toBeVisible();
    await expect(page.getByText("【例】", { exact: false })).toHaveCount(1); // 注意書きの中の1つだけ
    await expect(page.getByText("※個人名などは抽象的な表現にしてください。", { exact: false })).toBeVisible();
    await expect(page.getByLabel("公開状態:")).toHaveCount(0);
    await expect(page.getByLabel("■タイトル(必須)")).toHaveValue(title);
    const edited = `${title}（改）`;
    await page.getByLabel("■タイトル(必須)").fill(edited);
    await page.getByRole("button", { name: "保存する" }).click();
    await expect(page.getByText("エピソードを更新しました！")).toBeVisible();
    await expect(page).toHaveURL(/\/episode\/\d+\/edit$/);

    // 非公開にすると、他の会員の一覧と詳細から見えなくなる
    await page.goto(detailUrl);
    await expect(page.getByRole("heading", { name: edited })).toBeVisible();
    await page.getByRole("button", { name: "非公開にする" }).click();
    await expect(page.getByText("エピソードの公開状態が変更されました。")).toBeVisible();
    await expect(page.getByRole("button", { name: "公開する" })).toBeVisible();

    const other = await browser.newContext({ storageState: stateOf("dave") });
    const otherPage = await other.newPage();
    await otherPage.goto("/episode");
    // 一覧の読み込みが終わってから「出ていないこと」を確かめる
    await expect(otherPage.getByRole("article").first()).toBeVisible();
    await expect(otherPage.getByRole("link", { name: edited, exact: true })).toHaveCount(0);
    await otherPage.goto(detailUrl);
    await expect(heading(otherPage, "ページが見つかりません。")).toBeVisible();
    await other.close();

    // 削除：確認を取り消すと消えず、承認すると一覧に移って文言が出る
    page.once("dialog", (dialog) => {
      expect(dialog.message()).toBe("本当に削除しますか？");
      void dialog.dismiss();
    });
    await page.getByRole("button", { name: "削除", exact: true }).click();
    await expect(page.getByRole("heading", { name: edited })).toBeVisible();
    page.once("dialog", (dialog) => void dialog.accept());
    await page.getByRole("button", { name: "削除", exact: true }).click();
    await expect(page).toHaveURL(/\/episode$/);
    await expect(page.getByText("エピソードを削除しました！")).toBeVisible();
    await page.goto(detailUrl);
    await expect(heading(page, "ページが見つかりません。")).toBeVisible();
  });

  test("非公開で作成すると、自分の一覧にだけ出る（EP-01・EP-13）", async ({ page }) => {
    const title = unique("秘密の話");
    await page.goto("/episode/create");
    await page.getByLabel("■タイトル(必須)").fill(title);
    await page.getByLabel("■足りない所を補足して完成！（必須）").fill("非公開の本文です。");
    await page.getByLabel("公開状態:").selectOption({ label: "非公開" });
    await page.getByRole("button", { name: "投稿する" }).click();
    await expect(page.getByText("お疲れ様でした！エピソードを保存しました！")).toBeVisible();

    await page.goto("/episode");
    // 一覧の読み込みが終わってから「出ていないこと」を確かめる
    await expect(page.getByRole("article").first()).toBeVisible();
    await expect(page.getByRole("link", { name: title, exact: true })).toHaveCount(0);
    await page.goto("/episode/myepisode");
    await expect(page.getByRole("link", { name: title, exact: true })).toBeVisible();
  });

  test("1001文字の本文で保存すると、エラーが欄の下に出て入力が残る（CM0-01）", async ({ page }) => {
    await page.goto("/episode/create");
    await page.getByLabel("■タイトル(必須)").fill("長すぎる話");
    const body = page.getByLabel("■足りない所を補足して完成！（必須）");
    await body.fill("あ".repeat(1001));
    await expect(page.getByText("1001 / 1000")).toBeVisible();
    await page.getByRole("button", { name: "投稿する" }).click();
    await expect(page.getByText("は、1000文字以下で指定してください。", { exact: false })).toBeVisible();
    await expect(body).toHaveValue("あ".repeat(1001));
    await expect(page.getByLabel("■タイトル(必須)")).toHaveValue("長すぎる話");
  });
});

test.describe("エピソードカード（EP-06）", () => {
  test.use({ storageState: stateOf("bob") });

  test("長い本文は省略されて「続きを読む」で全文が出る。短い本文には出ない", async ({ page }) => {
    await page.goto(`/user/${user("carol").id}`);
    const long = page.getByRole("article").filter({ hasText: episode("carol_long").title });
    await expect(long).toContainText("...");
    await expect(long).not.toContainText("長い本文のおわり。");
    await long.getByRole("button", { name: "続きを読む" }).click();
    await expect(long).toContainText("長い本文のおわり。");
    await expect(long.getByRole("button", { name: "続きを読む" })).toHaveCount(0);

    const short = page.getByRole("article").filter({ hasText: episode("carol_short").title });
    await expect(short).toContainText("短い本文です。");
    await expect(short.getByRole("button", { name: "続きを読む" })).toHaveCount(0);
    // コメントが0件のカードには件数を出さない
    await expect(short).not.toContainText("コメント");
  });

  test("カードに作成者・バッジ・経過時間・コメント件数が出て、アバターからユーザーページへ移れる", async ({ page }) => {
    const alice = user("alice");
    await page.goto(`/user/${alice.id}`);
    const card = page.getByRole("article").filter({ hasText: episode("alice_public").title });
    await expect(card).toContainText(`作成者：${alice.name}`);
    await expect(card).toContainText("3日前");
    await expect(card).toContainText("コメント 1件");
    await expectImageLoaded(card.getByRole("img", { name: "レベルバッジ 1" }));
    await card.getByRole("link", { name: episode("alice_public").title }).click();
    await expect(page).toHaveURL(new RegExp(`/episode/show/${episode("alice_public").id}$`));
    await page.getByRole("article").getByRole("link", { name: `${alice.name} のプロフィール` }).click();
    await expect(heading(page, `${alice.name} のプロフィール`)).toBeVisible();
  });
});
