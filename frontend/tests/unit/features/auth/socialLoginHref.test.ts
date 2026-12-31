import { describe, expect, it } from "vitest";
import { socialLoginHref } from "../../../../src/features/auth/socialLoginHref.ts";

describe("socialLoginHref（SNSログインの開始URL。AUTH-08）", () => {
  it("開こうとしていたページが無ければ、行き先を付けない", () => {
    expect(socialLoginHref("google", null)).toBe("/api/auth/google/redirect");
    expect(socialLoginHref("line", "")).toBe("/api/auth/line/redirect");
  });

  it("開こうとしていたページを、サーバーへ預ける", () => {
    expect(socialLoginHref("x", "/episode/12")).toBe("/api/auth/x/redirect?next=%2Fepisode%2F12");
  });

  it("クエリつきの行き先は、まるごと1つの値として渡す", () => {
    expect(socialLoginHref("google", "/episode?page=2&sort=likes")).toBe(
      "/api/auth/google/redirect?next=%2Fepisode%3Fpage%3D2%26sort%3Dlikes",
    );
  });

  it("サイトの外やログイン画面を指す行き先は付けない", () => {
    for (const next of ["https://evil.example/", "//evil.example/", "/\\evil.example/", "/login", "/register?a=1"]) {
      expect(socialLoginHref("google", next)).toBe("/api/auth/google/redirect");
    }
  });

  it("行き先が「みんなの投稿」なら、付けない（付けなくても同じ場所へ移る）", () => {
    expect(socialLoginHref("google", "/episode")).toBe("/api/auth/google/redirect");
  });
});
