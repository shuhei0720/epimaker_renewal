import { describe, expect, it } from "vitest";
import { SITE_DATA, isMemberData } from "../../../src/lib/memberData.ts";

const SESSION = ["session"] as const;

describe("isMemberData（会員が替わったときに捨てるデータの見分け）", () => {
  it("エピソードや会員の取得結果は、会員ごとのデータとして捨てる", () => {
    expect(isMemberData({ queryKey: ["episodes", "public", 1] }, SESSION)).toBe(true);
    expect(isMemberData({ queryKey: ["users", 3] }, SESSION)).toBe(true);
    expect(isMemberData({ queryKey: ["admin-users"], meta: {} }, SESSION)).toBe(true);
  });

  it("ログイン状態そのものは残す（別に入れ替えるため）", () => {
    expect(isMemberData({ queryKey: ["session"] }, SESSION)).toBe(false);
  });

  it("「サイトのデータ」と印を付けたもの（使えるSNSの一覧など）は残す", () => {
    expect(isMemberData({ queryKey: ["oauth-providers"], meta: SITE_DATA }, SESSION)).toBe(false);
  });

  it("印の無いデータは、名前が何であっても捨てる側に倒す", () => {
    expect(isMemberData({ queryKey: ["oauth-providers"] }, SESSION)).toBe(true);
  });
});
