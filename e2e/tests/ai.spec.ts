import { readdirSync, readFileSync, statSync } from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { DIST_DIR, episode, stateOf } from "./support.ts";

const BODY_LABEL = "■足りない所を補足して完成！（必須）";
const GENERATED = "AIが清書したエピソードです。";

test.describe("AI生成（AI-01〜03）", () => {
  test.use({ storageState: stateOf("bob") });

  test("作成画面：待っている間は押せず、終わると本文が入りタイトルに付記が付く。通信先は自サイトだけ", async ({ page, baseURL }) => {
    const requested: string[] = [];
    page.on("request", (request) => requested.push(request.url()));

    await page.goto("/episode/create");
    await expect(page.getByText("🌟 5W1H1Dの入力を反映して、 AI生成できます🌟")).toBeVisible();
    await page.getByLabel("■タイトル(必須)").fill("AIの話");
    await page.getByLabel("1.いつ？").fill("昨日");
    await page.getByLabel(BODY_LABEL).fill("置き換えられる下書き");
    await page.getByRole("button", { name: "AIで生成" }).click();

    const busy = page.getByRole("button", { name: "生成中..." });
    await expect(busy).toBeVisible();
    await expect(busy).toBeDisabled();
    // 生成の結果が、投稿して空になったフォームへ入らないよう、待つ間は投稿もできない
    await expect(page.getByRole("button", { name: "投稿する" })).toBeDisabled();

    await expect(page.getByText("AI生成が完了しました。エピソード欄をご確認ください。")).toBeVisible();
    await expect(page.getByLabel(BODY_LABEL)).toHaveValue(GENERATED);
    await expect(page.getByLabel("■タイトル(必須)")).toHaveValue("AIの話 (AI作成)");
    await expect(page.getByRole("button", { name: "AIで生成" })).toBeEnabled();
    await expect(page.getByRole("button", { name: "投稿する" })).toBeEnabled();

    // もう一度生成しても、付記は重ねて付かない
    await page.getByRole("button", { name: "AIで生成" }).click();
    await expect(page.getByRole("button", { name: "AIで生成" })).toBeEnabled();
    await expect(page.getByLabel("■タイトル(必須)")).toHaveValue("AIの話 (AI作成)");

    expect(requested.length).toBeGreaterThan(0);
    expect(requested.filter((url) => !url.startsWith(`${baseURL}/`))).toEqual([]);
  });

  test("編集画面：本文は置き換わるが、タイトルは変わらない", async ({ page }) => {
    const target = episode("bob_edit");
    await page.goto(`/episode/${target.id}/edit`);
    await expect(page.getByLabel("■タイトル(必須)")).toHaveValue(target.title);
    await page.getByRole("button", { name: "AIで生成" }).click();
    await expect(page.getByLabel(BODY_LABEL)).toHaveValue(GENERATED);
    await expect(page.getByLabel("■タイトル(必須)")).toHaveValue(target.title);
  });

  test("失敗すると文言が出て、入力は消えない", async ({ page }) => {
    await page.goto("/episode/create");
    await page.getByLabel("■タイトル(必須)").fill("失敗する話");
    await page.getByLabel("1.いつ？").fill("E2E_FAIL");
    await page.getByLabel(BODY_LABEL).fill("残るはずの下書き");
    await page.getByRole("button", { name: "AIで生成" }).click();

    await expect(page.getByText("エピソードの生成中にエラーが発生しました。")).toBeVisible();
    await expect(page.getByLabel(BODY_LABEL)).toHaveValue("残るはずの下書き");
    await expect(page.getByLabel("1.いつ？")).toHaveValue("E2E_FAIL");
    await expect(page.getByLabel("■タイトル(必須)")).toHaveValue("失敗する話");
    await expect(page.getByRole("button", { name: "AIで生成" })).toBeEnabled();
  });
});

test.describe("AI生成の上限（AI-04）", () => {
  test.use({ storageState: stateOf("limited") });

  test("上限に達した会員には文言が出て、入力は消えない", async ({ page }) => {
    await page.goto("/episode/create");
    await page.getByLabel(BODY_LABEL).fill("残るはずの下書き");
    await page.getByRole("button", { name: "AIで生成" }).click();
    await expect(
      page.getByText("本日のAI生成の上限に達しました。時間をおいてお試しください。"),
    ).toBeVisible();
    await expect(page.getByLabel(BODY_LABEL)).toHaveValue("残るはずの下書き");
  });
});

function filesUnder(directory: string): string[] {
  return readdirSync(directory).flatMap((name) => {
    const full = path.join(directory, name);
    return statSync(full).isDirectory() ? filesUnder(full) : [full];
  });
}

test("ビルド成果物に Claude のキーや接続先が含まれない（NFR：キーはサーバーだけが持つ）", () => {
  const sources = filesUnder(DIST_DIR).filter((file) => /\.(js|css|html|json|map)$/.test(file));
  expect(sources.length).toBeGreaterThan(2);
  for (const file of sources) {
    const text = readFileSync(file, "utf-8");
    expect(text, file).not.toContain("e2e-dummy-claude-key-do-not-ship");
    expect(text, file).not.toContain("api.anthropic.com");
    expect(text, file).not.toContain("ANTHROPIC_API_KEY");
  }
});
