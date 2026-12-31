import { describe, expect, it } from "vitest";
import { safeNext } from "../../../src/lib/safeNext.ts";

describe("ログイン後の戻り先", () => {
  it("サイト内のパスは通す", () => {
    expect(safeNext("/episode/show/1")).toBe("/episode/show/1");
    expect(safeNext("/ranking?page=2")).toBe("/ranking?page=2");
  });

  it("外部へ出られる形と空は、みんなの投稿にする", () => {
    for (const value of [
      "//evil.example",
      "https://evil.example",
      "/\\evil.example",
      "\\\\evil.example",
      "javascript:alert(1)",
      "episode",
      " /episode",
      "/\tevil",
      "",
      null,
      undefined,
    ]) {
      expect(safeNext(value)).toBe("/episode");
    }
  });

  it("ログイン系の画面には戻さない", () => {
    expect(safeNext("/login")).toBe("/episode");
    expect(safeNext("/login?next=/login")).toBe("/episode");
    expect(safeNext("/register")).toBe("/episode");
  });
});
