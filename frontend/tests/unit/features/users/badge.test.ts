import { describe, expect, it } from "vitest";
import { badgeImage } from "../../../../src/features/users/badge.ts";

// 配信するバッジ画像の一覧（public/ 配下のファイル名から求める。読み込みはしない）
const SERVED = Object.keys(import.meta.glob("../../../../public/img/badges/*.png")).map((path) =>
  path.replace(/^.*\/public/, ""),
);

// サーバーが返しうるバッジの区切り（1, 10, 20, …, 100, 150, …, 500）
const BADGE_LEVELS = [1, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 150, 200, 250, 300, 350, 400, 450, 500];

describe("レベルバッジの画像", () => {
  it("バッジのレベルから画像のパスを求める", () => {
    expect(badgeImage(1)).toBe("/img/badges/badge_1.png");
    expect(badgeImage(150)).toBe("/img/badges/badge_150.png");
  });

  it("配信するバッジ画像は、区切りの数だけある", () => {
    expect(SERVED).toHaveLength(BADGE_LEVELS.length);
  });

  it.each(BADGE_LEVELS)("レベル %i のバッジ画像が、配信するファイルとして実在する", (level) => {
    expect(SERVED).toContain(badgeImage(level));
  });
});
