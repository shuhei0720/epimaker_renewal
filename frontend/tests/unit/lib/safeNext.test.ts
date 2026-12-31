import { describe, expect, it } from "vitest";
import { destinationAfterSignIn, safeNext } from "../../../src/lib/safeNext.ts";

describe("ログイン後の戻り先", () => {
  it("サイト内のパスは通す", () => {
    expect(safeNext("/episode/show/1")).toBe("/episode/show/1");
    expect(safeNext("/ranking?page=2")).toBe("/ranking?page=2");
    expect(safeNext("/episode?q=100%25&from=/api/x")).toBe("/episode?q=100%25&from=/api/x");
    expect(safeNext("/episode/v1.2")).toBe("/episode/v1.2");
    expect(safeNext("/apiary")).toBe("/apiary");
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
      "/episode\x7f",
      "",
      null,
      undefined,
    ]) {
      expect(safeNext(value)).toBe("/episode");
    }
  });

  it("API のURLは行き先にしない", () => {
    for (const value of ["/api", "/api/auth/line/redirect", "/API/profile", "/api?x=1"]) {
      expect(safeNext(value)).toBe("/episode");
    }
  });

  it("ブラウザやサーバーが別のパスに読み替える書き方は受け付けない", () => {
    for (const value of [
      "/./api/auth/line/redirect",
      "/episode/../api/profile",
      "/episode/..",
      "/%2e/api/profile",
      "/%2E%2e/api/profile",
      "/%61pi/auth/line/redirect",
      "/episode/%31",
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

describe("ログイン・登録の直後の行き先", () => {
  it("利用開始済みなら、開こうとしていたページ（なければみんなの投稿）", () => {
    expect(destinationAfterSignIn({ activated: true, from: "/login", next: "/ranking" })).toBe("/ranking");
    expect(destinationAfterSignIn({ activated: true, from: "/register", next: null })).toBe("/episode");
  });

  it("登録した直後は、行き先が利用開始前でも開けるページでも、確認待ち画面へ移す", () => {
    expect(destinationAfterSignIn({ activated: false, from: "/register", next: "/user/5" })).toBe(
      "/verify-email?next=%2Fuser%2F5",
    );
    expect(destinationAfterSignIn({ activated: false, from: "/register", next: "/profile" })).toBe(
      "/verify-email?next=%2Fprofile",
    );
    expect(destinationAfterSignIn({ activated: false, from: "/register", next: null })).toBe("/verify-email");
  });

  it("登録した直後の行き先に、確認リンクや確認待ち画面は引き継がない", () => {
    const next = "/verify-email/confirm?token=someone-else";
    expect(destinationAfterSignIn({ activated: false, from: "/register", next })).toBe("/verify-email");
  });

  it("利用開始前の会員がログインしたときは、開こうとしていたページへ移す（確認リンクを開けるように）", () => {
    const next = "/verify-email/confirm?token=mine";
    expect(destinationAfterSignIn({ activated: false, from: "/login", next })).toBe(next);
    expect(destinationAfterSignIn({ activated: false, from: "/login", next: "/profile" })).toBe("/profile");
  });

  it("外部サイトへは移さない", () => {
    expect(destinationAfterSignIn({ activated: true, from: "/login", next: "https://evil.example/" })).toBe("/episode");
    expect(destinationAfterSignIn({ activated: false, from: "/register", next: "//evil.example" })).toBe(
      "/verify-email?next=%2Fepisode",
    );
  });
});
