import { describe, expect, it } from "vitest";
import { buildSummary } from "../../../../src/features/episodes/summary.ts";

describe("5W1H1Dの要約", () => {
  it("空でない項目だけを「、」でつなぐ", () => {
    expect(buildSummary(["昨日", "", "友人が", "", "転んだ", "", ""])).toBe("昨日、友人が、転んだ");
  });

  it("全部空なら空文字にする", () => {
    expect(buildSummary(["", "", "", "", "", "", ""])).toBe("");
  });

  it("空白だけの項目は除く", () => {
    expect(buildSummary(["昨日", "   ", "\n", "転んだ"])).toBe("昨日、転んだ");
  });

  it("項目の中身はそのまま出す", () => {
    expect(buildSummary([" 昨日 ", "学校で"])).toBe(" 昨日 、学校で");
  });
});
