import { describe, expect, it } from "vitest";
import { withAiSuffix } from "../../../../src/features/episodes/aiTitle.ts";

describe("AI作成の付記（作成画面のタイトル）", () => {
  it("末尾に「 (AI作成)」を付ける", () => {
    expect(withAiSuffix("夏の思い出")).toBe("夏の思い出 (AI作成)");
  });

  it("前後の空白を除いてから付ける", () => {
    expect(withAiSuffix("  夏の思い出  ")).toBe("夏の思い出 (AI作成)");
  });

  it("すでに付いていれば付けない", () => {
    expect(withAiSuffix("夏の思い出 (AI作成)")).toBe("夏の思い出 (AI作成)");
  });

  it("193文字は付けて200文字になり、194文字は付けない", () => {
    const fits = "あ".repeat(193);
    const tooLong = "あ".repeat(194);
    expect([...withAiSuffix(fits)]).toHaveLength(200);
    expect(withAiSuffix(tooLong)).toBe(tooLong);
  });

  it("長さは絵文字も1文字として数える", () => {
    const title = "😀".repeat(193);
    expect(withAiSuffix(title)).toBe(`${title} (AI作成)`);
  });

  it("空のタイトルにも付ける", () => {
    expect(withAiSuffix("")).toBe(" (AI作成)".trim());
  });
});
