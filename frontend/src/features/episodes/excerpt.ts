// カードの本文の省略（EP-06）。表示幅で数え、全角は2、半角は1とする。

const MAX_WIDTH = 450;
const ELLIPSIS = "...";

// 幅2として数える文字の範囲（東アジアの全角・ワイド文字と絵文字）
const WIDE_RANGES: readonly (readonly [number, number])[] = [
  [0x1100, 0x115f],
  [0x2e80, 0x303e],
  [0x3041, 0x33ff],
  [0x3400, 0x4dbf],
  [0x4e00, 0x9fff],
  [0xa000, 0xa4cf],
  [0xac00, 0xd7a3],
  [0xf900, 0xfaff],
  [0xfe30, 0xfe4f],
  [0xff00, 0xff60],
  [0xffe0, 0xffe6],
  [0x1f300, 0x1faff],
  [0x20000, 0x3fffd],
];

function charWidth(char: string): number {
  const code = char.codePointAt(0) ?? 0;
  return WIDE_RANGES.some(([from, to]) => code >= from && code <= to) ? 2 : 1;
}

export function displayWidth(text: string): number {
  let width = 0;
  for (const char of text) width += charWidth(char);
  return width;
}

export function excerpt(text: string, maxWidth = MAX_WIDTH): { text: string; truncated: boolean } {
  if (displayWidth(text) <= maxWidth) return { text, truncated: false };
  let width = 0;
  let kept = "";
  // for...of は文字単位（サロゲートペアを分けない）で進む
  for (const char of text) {
    width += charWidth(char);
    if (width > maxWidth) break;
    kept += char;
  }
  return { text: kept.trimEnd() + ELLIPSIS, truncated: true };
}
