import { describe, expect, it } from "vitest";
import { readRememberedNext, writeRememberedNext } from "../../../../src/features/auth/rememberedNext.ts";

const NOW = Date.parse("2026-06-01T03:00:00Z");
const DAY = 24 * 60 * 60 * 1000;

describe("メール確認の前に開こうとしていたページを覚える", () => {
  it("同じ会員が期限内に読めば、覚えたパスを返す", () => {
    const saved = writeRememberedNext("/ranking?page=2", 7, NOW);
    expect(readRememberedNext(saved, 7, NOW + DAY - 1)).toBe("/ranking?page=2");
  });

  it("別の会員には使わない（同じブラウザで別の人が登録した場合）", () => {
    const saved = writeRememberedNext("/ranking", 7, NOW);
    expect(readRememberedNext(saved, 8, NOW)).toBeNull();
  });

  it("24時間たったら使わない", () => {
    const saved = writeRememberedNext("/ranking", 7, NOW);
    expect(readRememberedNext(saved, 7, NOW + DAY)).toBeNull();
  });

  it("確認待ち画面や確認リンク自身は覚えない（確認後に同じ画面へ戻って止まるため）", () => {
    expect(writeRememberedNext("/verify-email", 7, NOW)).toBeNull();
    expect(writeRememberedNext("/verify-email/confirm?token=abc", 7, NOW)).toBeNull();
  });

  it("外部サイトのURLは覚えない", () => {
    expect(writeRememberedNext("https://evil.example/", 7, NOW)).toBeNull();
    expect(writeRememberedNext("//evil.example/", 7, NOW)).toBeNull();
  });

  it("壊れた保存値や、書き換えられた保存値は使わない", () => {
    expect(readRememberedNext("not json", 7, NOW)).toBeNull();
    expect(readRememberedNext(null, 7, NOW)).toBeNull();
    const forged = JSON.stringify({ userId: 7, path: "https://evil.example/", expires: NOW + DAY });
    expect(readRememberedNext(forged, 7, NOW)).toBeNull();
  });
});
