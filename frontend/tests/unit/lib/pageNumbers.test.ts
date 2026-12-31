import { describe, expect, it } from "vitest";
import { lastPage, pageItems, pageRange } from "../../../src/lib/pageNumbers.ts";

describe("ページ送り", () => {
  it("1ページだけなら何も出さない", () => {
    expect(pageItems(1, 1)).toEqual([]);
    expect(pageItems(1, 0)).toEqual([]);
  });

  it("ページ数が少なければ全部の番号を出す", () => {
    expect(pageItems(2, 5)).toEqual([1, 2, 3, 4, 5]);
  });

  it("先頭にいるときは、現在の後ろ3ページと末尾を出し、間は「...」", () => {
    expect(pageItems(1, 20)).toEqual([1, 2, 3, 4, "...", 20]);
  });

  it("中間にいるときは、先頭・現在の前後3ページ・末尾を出す", () => {
    expect(pageItems(10, 20)).toEqual([1, "...", 7, 8, 9, 10, 11, 12, 13, "...", 20]);
  });

  it("最終ページにいるときは、先頭と現在の前3ページを出す", () => {
    expect(pageItems(20, 20)).toEqual([1, "...", 17, 18, 19, 20]);
  });

  it("隣り合う番号の間には「...」を入れない", () => {
    expect(pageItems(5, 9)).toEqual([1, 2, 3, 4, 5, 6, 7, 8, 9]);
    expect(pageItems(6, 10)).toEqual([1, "...", 3, 4, 5, 6, 7, 8, 9, 10]);
  });

  it("表示中の範囲を求める", () => {
    expect(pageRange(2, 10, 25)).toEqual({ from: 11, to: 20 });
    expect(pageRange(3, 10, 25)).toEqual({ from: 21, to: 25 });
    expect(pageRange(1, 10, 0)).toEqual({ from: 0, to: 0 });
  });

  it("最後のページ番号を求める", () => {
    expect(lastPage(25, 10)).toBe(3);
    expect(lastPage(20, 10)).toBe(2);
    expect(lastPage(0, 10)).toBe(1);
  });
});
