import { describe, expect, it } from "vitest";
import { composeBody } from "../../../../src/features/episodes/kishotenketsu.ts";

describe("起承転結の反映", () => {
  it("4項目を改行でつなぐ", () => {
    const parts = { beginning: "起", development: "承", turn: "転", conclusion: "結" };
    expect(composeBody(parts)).toBe("起\n承\n転\n結");
  });

  it("空の項目があっても行は保つ", () => {
    const parts = { beginning: "起", development: "", turn: "", conclusion: "結" };
    expect(composeBody(parts)).toBe("起\n\n\n結");
  });

  it("各400文字なら1603文字のまま返す（切り詰めない）", () => {
    const long = "あ".repeat(400);
    const body = composeBody({ beginning: long, development: long, turn: long, conclusion: long });
    expect([...body]).toHaveLength(1603);
  });
});
