import { describe, expect, it } from "vitest";
import { relativeTime } from "../../../src/lib/relativeTime.ts";

const NOW = new Date("2026-06-01T03:00:00Z");
const SECOND = 1000;
const MINUTE = 60 * SECOND;
const HOUR = 60 * MINUTE;
const DAY = 24 * HOUR;

function ago(milliseconds: number): string {
  return relativeTime(new Date(NOW.getTime() - milliseconds).toISOString(), NOW);
}

describe("経過時間の表記", () => {
  it("0秒と未来の時刻は「1秒前」", () => {
    expect(ago(0)).toBe("1秒前");
    expect(ago(-5 * MINUTE)).toBe("1秒前");
  });

  it("秒と分の境目", () => {
    expect(ago(1 * SECOND)).toBe("1秒前");
    expect(ago(59 * SECOND)).toBe("59秒前");
    expect(ago(60 * SECOND)).toBe("1分前");
    expect(ago(59 * MINUTE + 59 * SECOND)).toBe("59分前");
  });

  it("分と時間、時間と日の境目", () => {
    expect(ago(60 * MINUTE)).toBe("1時間前");
    expect(ago(23 * HOUR + 59 * MINUTE)).toBe("23時間前");
    expect(ago(24 * HOUR)).toBe("1日前");
  });

  it("日と週、週と月の境目", () => {
    expect(ago(6 * DAY)).toBe("6日前");
    expect(ago(7 * DAY)).toBe("1週間前");
    expect(ago(29 * DAY)).toBe("4週間前");
    expect(ago(30 * DAY)).toBe("1ヶ月前");
  });

  it("月と年の境目", () => {
    expect(ago(364 * DAY)).toBe("12ヶ月前");
    expect(ago(365 * DAY)).toBe("1年前");
    expect(ago(800 * DAY)).toBe("2年前");
  });
});
