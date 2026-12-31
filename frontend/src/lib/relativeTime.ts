// 経過時間の表記（旧サイトの diffForHumans と同じ区切り）。
// 月は30日、年は365日として数える。0秒と未来の時刻は「1秒前」。

const SECOND = 1;
const MINUTE = 60 * SECOND;
const HOUR = 60 * MINUTE;
const DAY = 24 * HOUR;

const UNITS: readonly (readonly [number, number, string])[] = [
  [MINUTE, SECOND, "秒前"],
  [HOUR, MINUTE, "分前"],
  [DAY, HOUR, "時間前"],
  [7 * DAY, DAY, "日前"],
  [30 * DAY, 7 * DAY, "週間前"],
  [365 * DAY, 30 * DAY, "ヶ月前"],
  [Number.POSITIVE_INFINITY, 365 * DAY, "年前"],
];

export function relativeTime(iso: string, now: Date): string {
  const seconds = Math.max(1, Math.floor((now.getTime() - new Date(iso).getTime()) / 1000));
  for (const [limit, size, label] of UNITS) {
    if (seconds < limit) return `${Math.floor(seconds / size)}${label}`;
  }
  return "";
}
