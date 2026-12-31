import { expect, test } from "@playwright/test";
import { episode, expectImageLoaded, heading, stateOf, unique, user } from "./support.ts";

test.describe("いいね（LIKE-01）", () => {
  test.use({ storageState: stateOf("bob") });

  test("押すと数と画像が変わり、もう一度押すと戻る", async ({ page }) => {
    await page.goto(`/episode/show/${episode("dave_public").id}`);
    const article = page.getByRole("article");
    const count = article.getByLabel("いいねの数");
    await expect(count).toHaveText("0");

    const like = article.getByRole("button", { name: "いいねする" });
    await expect(like.locator("img")).toHaveAttribute("src", "/img/unnicebutton.png");
    await expectImageLoaded(like.locator("img"));
    await like.click();
    await expect(count).toHaveText("1");
    const unlike = article.getByRole("button", { name: "いいねを取り消す" });
    await expect(unlike.locator("img")).toHaveAttribute("src", "/img/nicebutton.png");
    await expectImageLoaded(unlike.locator("img"));

    // 開き直しても付いたまま
    await page.reload();
    await expect(article.getByLabel("いいねの数")).toHaveText("1");
    await article.getByRole("button", { name: "いいねを取り消す" }).click();
    await expect(article.getByLabel("いいねの数")).toHaveText("0");
    await expect(article.getByRole("button", { name: "いいねする" })).toBeVisible();
  });
});

test.describe("いいねランキング（EP-12）", () => {
  test.use({ storageState: stateOf("alice") });

  test("いいねの多い順に順位が付き、上位3件にだけメダルが付く", async ({ page }) => {
    await page.goto("/ranking");
    await expect(heading(page, "いいねランキング")).toBeVisible();
    const cards = page.getByRole("article");
    await expect(cards).toHaveCount(10);
    for (const [index, medal, key] of [
      [0, "👑", "rank1"],
      [1, "🥈", "rank2"],
      [2, "🥉", "rank3"],
    ] as const) {
      await expect(cards.nth(index)).toContainText(`${medal}${index + 1}位`);
      await expect(cards.nth(index)).toContainText(episode(key).title);
    }
    await expect(cards.nth(3)).toContainText("4位");
    await expect(cards.nth(3)).not.toContainText(/👑|🥈|🥉/);

    // 広い画面のページ送り：前後の矢印（文字つき）・番号・件数の範囲（CM0-03）
    const pager = page.getByRole("navigation", { name: "ページ送り" });
    await expect(pager.getByText(/^表示中： 1 から 10 件目、全： \d+ 件$/)).toBeVisible();
    await expect(pager.getByText("« 前", { exact: true })).toBeVisible();
    await expect(pager.getByRole("link", { name: "前のページ" })).toHaveCount(0); // 1ページ目では押せない
    await expect(pager.getByRole("link", { name: "次のページ" }).getByText("次 »", { exact: true })).toBeVisible();
    await expect(pager.locator('[aria-current="page"]')).toHaveText("1");

    // 2ページ目は通し順位が続く
    await pager.getByRole("link", { name: "2", exact: true }).click();
    await expect(page).toHaveURL(/\/ranking\?page=2$/);
    await expect(page.getByRole("article").first()).toContainText("11位");
  });
});

test.describe("いいねの失敗（CM0-06）", () => {
  test.use({ storageState: stateOf("bob") });

  test("失敗したら、その場にエラーとお問い合わせ番号が出る", async ({ page }) => {
    await page.route("**/api/episodes/*/like", (route) =>
      route.fulfill({
        status: 500,
        contentType: "application/json",
        body: JSON.stringify({ message: "エラーが発生しました。", code: "internal_error", errors: {}, request_id: "req-e2e-3" }),
      }),
    );
    await page.goto(`/episode/show/${episode("alice_public").id}`);
    const article = page.getByRole("article");
    const before = await article.getByLabel("いいねの数").textContent();
    await article.getByRole("button", { name: "いいねする" }).click();

    await expect(page.getByRole("alert")).toContainText("お問い合わせ番号：req-e2e-3");
    await expect(article.getByLabel("いいねの数")).toHaveText(before ?? "");
    await expect(article.getByRole("button", { name: "いいねする" })).toBeEnabled();
  });
});

test.describe("最終ページより先（CM0-03）", () => {
  test.use({ storageState: stateOf("reader") });

  test("存在しないページ番号を開くと、最後のページに移る", async ({ page }) => {
    await page.goto("/ranking?page=99");
    await expect(page).toHaveURL(/\/ranking\?page=2$/);
    await expect(page.getByRole("article").first()).toContainText("11位");
    await expect(page.getByText(/^表示中： 11 から \d+ 件目、全： \d+ 件$/)).toBeVisible();
  });
});

test.describe("コメント（CM-01・CM-02）", () => {
  test.use({ storageState: stateOf("bob") });

  test("投稿したコメントは、ほかの画面から戻ってきても出ている", async ({ page }) => {
    const text = unique("戻っても残るコメント");
    await page.goto("/episode");
    const card = page.getByRole("article").filter({ hasText: episode("alice_public").title });
    await card.getByRole("link", { name: episode("alice_public").title, exact: true }).click();
    const comments = page.getByRole("region", { name: "コメント" });
    await comments.getByPlaceholder("コメントを入力してください").fill(text);
    await comments.getByRole("button", { name: "コメントする" }).click();
    await expect(comments.getByRole("listitem").filter({ hasText: text })).toBeVisible();

    // 読み直しをはさまずに、一覧へ移ってすぐ戻る
    await page.goBack();
    await expect(heading(page, "みんなのエピソード一覧")).toBeVisible();
    await page.goForward();
    await expect(comments.getByRole("listitem").filter({ hasText: text })).toBeVisible();
  });

  test("投稿すると名前つきで出る。自分のコメントだけ削除でき、消すと文言が出る", async ({ page }) => {
    const text = unique("ボブのコメント");
    await page.goto(`/episode/show/${episode("dave_public").id}`);
    const comments = page.getByRole("region", { name: "コメント" });

    // 他人のコメントには「削除する」が出ない
    const others = comments.getByRole("listitem").filter({ hasText: "キャロルのコメントです。" });
    await expect(others).toContainText(user("carol").name);
    await expect(others.getByRole("button", { name: "削除する" })).toHaveCount(0);

    await comments.getByPlaceholder("コメントを入力してください").fill(text);
    await comments.getByRole("button", { name: "コメントする" }).click();
    const mine = comments.getByRole("listitem").filter({ hasText: text });
    await expect(mine).toContainText(user("bob").name);
    await expect(comments.getByPlaceholder("コメントを入力してください")).toHaveValue("");

    // 開き直しても残っている
    await page.reload();
    await expect(mine).toBeVisible();
    await mine.getByRole("button", { name: "削除する" }).click();
    await expect(page.getByText("コメントが削除されました")).toBeVisible();
    await expect(mine).toHaveCount(0);
  });

  test("空のコメントは送れず、エラーが出る", async ({ page }) => {
    await page.goto(`/episode/show/${episode("dave_public").id}`);
    const comments = page.getByRole("region", { name: "コメント" });
    await comments.getByRole("button", { name: "コメントする" }).click();
    await expect(comments.getByText("コメントは必ず指定してください。")).toBeVisible();
  });
});

// 件数を確かめているほかのテストに影響しないよう、作者だけが見られる専用のエピソードで試す
test.describe("コメントの取り直し（CM-01・CM-02）", () => {
  test.use({ storageState: stateOf("commenter") });

  test("101件あるときは「さらに表示」で残りが出る。取り直している間は押せない", async ({ page }) => {
    const target = episode("many_comments");
    const text = unique("多いところへのコメント");
    await page.goto(`/episode/show/${target.id}`);
    const comments = page.getByRole("region", { name: "コメント" });
    const more = comments.getByRole("button", { name: "さらに表示" });
    await expect(comments.getByRole("listitem")).toHaveCount(100);
    await expect(comments.getByText("まとめて入れたコメント101", { exact: true })).toHaveCount(0);
    await expect(more).toBeEnabled();

    // 投稿後の取り直し（1ページ目）を、こちらが放すまで止めておく
    let release: () => void = () => {};
    const held = new Promise<void>((resolve) => {
      release = resolve;
    });
    await page.route(`**/api/episodes/${target.id}/comments?page=1`, async (route) => {
      if (route.request().method() === "GET") await held;
      await route.continue();
    });
    await comments.getByPlaceholder("コメントを入力してください").fill(text);
    await comments.getByRole("button", { name: "コメントする" }).click();
    await expect(comments.getByRole("listitem").filter({ hasText: text })).toBeVisible();
    // 取り直しが終わる前に続きを読むと、ページの境目のコメントが抜けるので、押せなくしておく
    await expect(more).toBeDisabled();
    release();
    await expect(more).toBeEnabled();

    await more.click();
    await expect(comments.getByText("まとめて入れたコメント101", { exact: true })).toBeVisible();
    await expect(comments.getByRole("listitem").filter({ hasText: text })).toHaveCount(1);
    await expect(more).toHaveCount(0);
  });

  test("別のタブで消したコメントは、取り直したあとに残らない", async ({ page, context }) => {
    const first = unique("あとで消すコメント");
    const second = unique("続けて書くコメント");
    const url = `/episode/show/${episode("comment_playground").id}`;
    await page.goto(url);
    const comments = page.getByRole("region", { name: "コメント" });
    await comments.getByPlaceholder("コメントを入力してください").fill(first);
    await comments.getByRole("button", { name: "コメントする" }).click();
    await expect(comments.getByRole("listitem").filter({ hasText: first })).toBeVisible();

    const other = await context.newPage();
    await other.goto(url);
    const mine = other.getByRole("region", { name: "コメント" }).getByRole("listitem").filter({ hasText: first });
    await mine.getByRole("button", { name: "削除する" }).click();
    await expect(other.getByText("コメントが削除されました")).toBeVisible();

    await comments.getByPlaceholder("コメントを入力してください").fill(second);
    await comments.getByRole("button", { name: "コメントする" }).click();
    await expect(comments.getByRole("listitem").filter({ hasText: second })).toBeVisible();
    await expect(comments.getByRole("listitem").filter({ hasText: first })).toHaveCount(0);
  });
});

test.describe("自分の一覧3画面（EP-13〜15）", () => {
  test.describe("データのある会員", () => {
    test.use({ storageState: stateOf("reader") });

    test("自分のエピソード一覧は公開・非公開とも全文・日付・返信数・コメントするを出す", async ({ page }) => {
      await page.goto("/episode/myepisode");
      await expect(heading(page, "自分のエピソード一覧")).toBeVisible();
      const open = page.getByRole("article").filter({ hasText: episode("reader_public").title });
      await expect(open).toContainText("リーダーが書いた公開の本文です。");
      await expect(open).toContainText(`作成者：${user("reader").name}`);
      await expect(open).toContainText(/\d{4}\/\d{2}\/\d{2}/);
      await expect(open).toContainText("1週間前");
      await expect(open).toContainText("返信 2件");
      await expect(open.getByLabel("いいねの数")).toHaveText("0");

      const closed = page.getByRole("article").filter({ hasText: episode("reader_private").title });
      await expect(closed).toContainText("コメントはまだありません。");
      await open.getByRole("link", { name: "コメントする" }).click();
      await expect(page).toHaveURL(new RegExp(`/episode/show/${episode("reader_public").id}$`));
    });

    test("コメントした一覧・いいねした一覧に、該当するエピソードが出る", async ({ page }) => {
      await page.goto("/episode/mycomment");
      await expect(heading(page, "コメントしたエピソード一覧")).toBeVisible();
      await expect(page.getByRole("article")).toHaveCount(1);
      await expect(page.getByRole("article")).toContainText(episode("alice_public").title);

      await page.goto("/episode/mynice");
      await expect(heading(page, "いいねしたエピソード一覧")).toBeVisible();
      await expect(page.getByRole("article")).toHaveCount(1);
      await expect(page.getByRole("article")).toContainText(episode("rank1").title);
    });
  });

  test.describe("データのない会員", () => {
    test.use({ storageState: stateOf("empty") });
    for (const [path, message] of [
      ["/episode/myepisode", "まだ投稿がありません！"],
      ["/episode/mycomment", "まだコメントした投稿がありません！"],
      ["/episode/mynice", "まだいいねした投稿がありません！"],
    ] as const) {
      test(`${path} は「${message}」を出す`, async ({ page }) => {
        await page.goto(path);
        await expect(page.getByText(message, { exact: true })).toBeVisible();
        await expect(page.getByRole("article")).toHaveCount(0);
      });
    }
  });
});
