import { describe, expect, it } from "vitest";
import { visibleProviders } from "../../../../src/features/auth/visibleProviders.ts";

const ALL = [{ id: "google" }, { id: "line" }, { id: "x" }] as const;

describe("visibleProviders（出すSNSボタンの決め方）", () => {
  it("設定済みと分かったSNSだけを、画面の並び順のまま返す", () => {
    expect(visibleProviders(ALL, ["x", "google"])).toEqual([{ id: "google" }, { id: "x" }]);
    expect(visibleProviders(ALL, ["line"])).toEqual([{ id: "line" }]);
  });

  it("どれも設定されていなければ、何も出さない", () => {
    expect(visibleProviders(ALL, [])).toEqual([]);
  });

  it("まだ分かっていない間（取得中・取得できなかったとき）は、何も出さない", () => {
    expect(visibleProviders(ALL, undefined)).toEqual([]);
  });

  it("画面が知らないSNS名が返ってきても、ボタンを増やさない", () => {
    expect(visibleProviders(ALL, ["github", "line"])).toEqual([{ id: "line" }]);
  });
});
