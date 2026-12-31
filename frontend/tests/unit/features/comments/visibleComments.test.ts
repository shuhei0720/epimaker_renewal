import { describe, expect, it } from "vitest";
import { visibleComments } from "../../../../src/features/comments/visibleComments.ts";

const comment = (id: number) => ({ id });
const FETCHED_AT = 1_000;

describe("画面に出すコメントを決める", () => {
  it("読み込み済みのコメントを、そのままの順で出す", () => {
    const result = visibleComments({
      loaded: [comment(1), comment(2)],
      added: [],
      removed: [],
      hasNextPage: false,
      dataUpdatedAt: FETCHED_AT,
    });
    expect(result).toEqual([comment(1), comment(2)]);
  });

  it("この画面で投稿した分は、取り直しが届くまで末尾に足す", () => {
    const result = visibleComments({
      loaded: [comment(1)],
      added: [{ comment: comment(5), at: FETCHED_AT + 1 }],
      removed: [],
      hasNextPage: false,
      dataUpdatedAt: FETCHED_AT,
    });
    expect(result).toEqual([comment(1), comment(5)]);
  });

  it("取り直しと同時刻に投稿した分も足す", () => {
    const result = visibleComments({
      loaded: [],
      added: [{ comment: comment(5), at: FETCHED_AT }],
      removed: [],
      hasNextPage: false,
      dataUpdatedAt: FETCHED_AT,
    });
    expect(result).toEqual([comment(5)]);
  });

  it("取り直しで届いた分は、二重に出さない", () => {
    const result = visibleComments({
      loaded: [comment(1), comment(5)],
      added: [{ comment: comment(5), at: FETCHED_AT + 1 }],
      removed: [],
      hasNextPage: false,
      dataUpdatedAt: FETCHED_AT,
    });
    expect(result).toEqual([comment(1), comment(5)]);
  });

  it("すべて読み込み済みで、投稿より後に取り直してあれば、サーバーの一覧に無い分は出さない", () => {
    const result = visibleComments({
      loaded: [comment(1)],
      added: [{ comment: comment(5), at: FETCHED_AT - 1 }],
      removed: [],
      hasNextPage: false,
      dataUpdatedAt: FETCHED_AT,
    });
    expect(result).toEqual([comment(1)]);
  });

  it("まだ読み込んでいないページがある間は、投稿した分を出し続ける", () => {
    const result = visibleComments({
      loaded: [comment(1)],
      added: [{ comment: comment(5), at: FETCHED_AT - 1 }],
      removed: [],
      hasNextPage: true,
      dataUpdatedAt: FETCHED_AT,
    });
    expect(result).toEqual([comment(1), comment(5)]);
  });

  it("この画面で削除した分は、読み込み済みでも投稿した分でも出さない", () => {
    const result = visibleComments({
      loaded: [comment(1), comment(2)],
      added: [{ comment: comment(5), at: FETCHED_AT + 1 }],
      removed: [2, 5],
      hasNextPage: false,
      dataUpdatedAt: FETCHED_AT,
    });
    expect(result).toEqual([comment(1)]);
  });
});
