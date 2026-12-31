// ログイン後・メール確認後の戻り先。サイト内のパスだけを受け付ける（外部サイトへ飛ばされないように）。

export const HOME_PATH = "/episode";
const AUTH_PAGES = ["/login", "/register", "/forgot-password", "/reset-password"];

// バックスラッシュと制御文字（改行・タブなど）
function isUnsafeCharacter(character: string): boolean {
  return character === "\\" || character.charCodeAt(0) < 0x20;
}

export function safeNext(value: string | null | undefined): string {
  if (!value || !value.startsWith("/")) return HOME_PATH;
  // 「//host」や「/\host」は、ブラウザが別サイトとして解釈しうる。制御文字も受け付けない
  if (/^\/[/\\]/.test(value) || [...value].some(isUnsafeCharacter)) return HOME_PATH;
  const path = value.split(/[?#]/)[0] ?? "";
  if (AUTH_PAGES.some((page) => path === page || path.startsWith(`${page}/`))) return HOME_PATH;
  return value;
}
