import { describe, expect, it } from "vitest";
import { AVATAR_TOO_LARGE, avatarProblem } from "../../../../src/features/users/avatarRules.ts";

describe("プロフィール画像を送る前の確認", () => {
  it("1MBちょうどまでは止めない", () => {
    expect(avatarProblem({ size: 1_048_576 })).toBeNull();
    expect(avatarProblem({ size: 1 })).toBeNull();
  });

  it("1MBを1バイトでも超えたら、欄に出す文言を返す", () => {
    expect(avatarProblem({ size: 1_048_577 })).toBe(AVATAR_TOO_LARGE);
    expect(AVATAR_TOO_LARGE).toBe("プロフィール画像は、1MB以下のファイルを指定してください。");
  });

  it("選んでいなければ問題なし", () => {
    expect(avatarProblem(null)).toBeNull();
  });
});
