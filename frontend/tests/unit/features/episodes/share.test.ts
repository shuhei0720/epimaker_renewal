import { describe, expect, it } from "vitest";
import { shareText, shareUrl } from "../../../../src/features/episodes/share.ts";

describe("Xで共有", () => {
  it("文面は「タイトル - 本文 #エピソード #epimaker」", () => {
    expect(shareText("題名", "本文です")).toBe("題名 - 本文です #エピソード #epimaker");
  });

  it("文面をURLエンコードして投稿画面のURLに入れる", () => {
    const url = shareUrl("A&B", "1行目\n2行目 #タグ");
    expect(url.startsWith("https://twitter.com/intent/tweet?text=")).toBe(true);
    const text = new URL(url).searchParams.get("text");
    expect(text).toBe("A&B - 1行目\n2行目 #タグ #エピソード #epimaker");
    expect(url).not.toContain("\n");
    expect(url).not.toContain("#");
    expect(url).toContain("A%26B");
  });
});
