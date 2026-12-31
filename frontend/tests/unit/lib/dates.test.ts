import { describe, expect, it } from "vitest";
import { formatDate } from "../../../src/lib/dates.ts";

describe("日付の表記", () => {
  it("日本時間の「年/月/日」にする", () => {
    expect(formatDate("2026-03-04T03:00:00Z")).toBe("2026/03/04");
  });

  it("UTCで日付が変わる前でも、日本時間で翌日なら翌日にする", () => {
    expect(formatDate("2026-12-31T14:59:59Z")).toBe("2026/12/31");
    expect(formatDate("2026-12-31T15:00:00Z")).toBe("2027/01/01");
  });
});
