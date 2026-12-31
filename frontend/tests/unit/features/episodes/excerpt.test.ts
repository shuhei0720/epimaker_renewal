import { describe, expect, it } from "vitest";
import { displayWidth, excerpt } from "../../../../src/features/episodes/excerpt.ts";

describe("カード本文の省略（表示幅450。全角は2、半角は1）", () => {
  it("全角225文字（幅450ちょうど）は省略しない", () => {
    const body = "あ".repeat(225);
    expect(excerpt(body)).toEqual({ text: body, truncated: false });
  });

  it("全角226文字は225文字＋「...」に省略する", () => {
    expect(excerpt("あ".repeat(226))).toEqual({ text: "あ".repeat(225) + "...", truncated: true });
  });

  it("半角450文字は省略せず、451文字で省略する", () => {
    expect(excerpt("a".repeat(450)).truncated).toBe(false);
    expect(excerpt("a".repeat(451))).toEqual({ text: "a".repeat(450) + "...", truncated: true });
  });

  it("全角と半角が混ざっていても幅で数える", () => {
    const body = "a".repeat(449) + "あ" + "b";
    expect(excerpt(body)).toEqual({ text: "a".repeat(449) + "...", truncated: true });
  });

  it("絵文字（サロゲートペア）を途中で切らない", () => {
    const result = excerpt("a".repeat(449) + "😀😀");
    expect(result.text).toBe("a".repeat(449) + "...");
    expect(excerpt("a".repeat(448) + "😀😀").text).toBe("a".repeat(448) + "😀...");
  });

  it("切った位置の末尾の空白や改行は「...」の前から除く", () => {
    expect(excerpt("a".repeat(448) + " \n" + "b".repeat(10)).text).toBe("a".repeat(448) + "...");
  });

  it("空の本文はそのまま返す", () => {
    expect(excerpt("")).toEqual({ text: "", truncated: false });
  });

  it("表示幅は、ひらがな・漢字・全角記号・絵文字が2、半角英数・半角カナ・改行が1", () => {
    expect(displayWidth("あ漢！　😀")).toBe(10);
    expect(displayWidth("aZ0 ｱ\n")).toBe(6);
  });
});
