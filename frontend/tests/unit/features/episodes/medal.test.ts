import { describe, expect, it } from "vitest";
import { medalFor } from "../../../../src/features/episodes/medal.ts";

describe("ランキングのメダル", () => {
  it("1位は👑、2位は🥈、3位は🥉", () => {
    expect([1, 2, 3].map(medalFor)).toEqual(["👑", "🥈", "🥉"]);
  });

  it("4位以降と順位なしはメダルなし", () => {
    expect([4, 10, 11, 0].map(medalFor)).toEqual(["", "", "", ""]);
    expect(medalFor(null)).toBe("");
  });
});
