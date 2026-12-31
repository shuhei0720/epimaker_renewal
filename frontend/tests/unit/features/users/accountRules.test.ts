import { describe, expect, it } from "vitest";
import { accountProblems, toAccountValues } from "../../../../src/features/users/accountRules.ts";
import { AVATAR_TOO_LARGE } from "../../../../src/features/users/avatarRules.ts";

const withEmail = { name: "山田", email: "yamada@example.com", bio: "こんにちは", can_change_email: true };
const snsOnly = { name: "山田", email: null, bio: null, can_change_email: false };
const file = (size: number) => ({ size }) as File;

describe("toAccountValues", () => {
  it("保存されている内容を入力欄の初期値にする（画像は未選択）", () => {
    expect(toAccountValues(withEmail)).toEqual({
      name: "山田",
      email: "yamada@example.com",
      bio: "こんにちは",
      avatar: null,
    });
  });

  it("メールアドレスや自己紹介が無い会員は、空欄にする", () => {
    expect(toAccountValues(snsOnly)).toEqual({ name: "山田", email: "", bio: "", avatar: null });
  });
});

describe("accountProblems", () => {
  it("誤りが無ければ空を返す", () => {
    expect(accountProblems(toAccountValues(withEmail), withEmail)).toEqual({});
  });

  it("メールアドレスを持つ会員が空にしたら、メールアドレスの欄のエラーにする", () => {
    const values = { ...toAccountValues(withEmail), email: "  " };
    expect(accountProblems(values, withEmail)).toEqual({
      email: ["メールアドレスは必ず指定してください。"],
    });
  });

  it("メールアドレスを変えられない会員（SNSログインのみ）の空欄は、誤りにしない", () => {
    expect(accountProblems(toAccountValues(snsOnly), snsOnly)).toEqual({});
  });

  it("メールアドレスを変えられない会員は、メールアドレスを持っていても空欄を誤りにしない", () => {
    const locked = { ...withEmail, can_change_email: false };
    const values = { ...toAccountValues(locked), email: "" };
    expect(accountProblems(values, locked)).toEqual({});
  });

  it("メールアドレスをまだ持たない会員の空欄は、誤りにしない", () => {
    const noEmailYet = { ...snsOnly, can_change_email: true };
    expect(accountProblems(toAccountValues(noEmailYet), noEmailYet)).toEqual({});
  });

  it("1MBを超える画像は、画像の欄のエラーにする（ほかの誤りと同時に出す）", () => {
    const values = { ...toAccountValues(withEmail), email: "", avatar: file(1_048_577) };
    expect(accountProblems(values, withEmail)).toEqual({
      avatar: [AVATAR_TOO_LARGE],
      email: ["メールアドレスは必ず指定してください。"],
    });
  });
});
