import { describe, expect, it } from "vitest";
import { parseId } from "../../../src/lib/recordId.ts";

describe("URL に含まれる番号を読む", () => {
  it("1以上の整数は、その数にする", () => {
    expect(parseId("1")).toBe(1);
    expect(parseId("42")).toBe(42);
  });

  it("16桁までは番号として読む", () => {
    expect(parseId("1234567890123456")).toBe(1234567890123456);
  });

  it("17桁以上は番号にしない", () => {
    expect(parseId("12345678901234567")).toBeNull();
  });

  it("0 や、0 で始まる値は番号にしない", () => {
    expect(parseId("0")).toBeNull();
    expect(parseId("01")).toBeNull();
  });

  it("数字だけでない値は番号にしない", () => {
    for (const raw of ["", "abc", "1a", "1.5", "-1", " 1", "1 ", "１"]) {
      expect(parseId(raw)).toBeNull();
    }
  });

  it("値が無ければ null", () => {
    expect(parseId(undefined)).toBeNull();
  });
});
