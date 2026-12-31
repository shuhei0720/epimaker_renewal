// AI生成に成功したとき、作成画面のタイトルに付ける付記（AI-02）。
const SUFFIX = " (AI作成)";
const MAX_TITLE_LENGTH = 200;

export function withAiSuffix(title: string): string {
  const trimmed = title.trim();
  if (trimmed.endsWith(SUFFIX.trim())) return trimmed;
  const next = `${trimmed}${SUFFIX}`.trim();
  // サーバーと同じく文字単位（絵文字も1文字）で数える
  return [...next].length <= MAX_TITLE_LENGTH ? next : title;
}
