// ログイン後・メール確認後の戻り先。サイト内のパスだけを受け付ける（外部サイトへ飛ばされないように）。
// SNSログインの戻り先はサーバーが同じ判定をしている（backend/app/features/oauth/next_path.py）。
// 片方を変えたら、もう片方も変えること。

export const HOME_PATH = "/episode";
const AUTH_PAGES = ["/login", "/register", "/forgot-password", "/reset-password"];

// バックスラッシュと制御文字（改行・タブ・DEL など）
function isUnsafeCharacter(character: string): boolean {
  const code = character.charCodeAt(0);
  return character === "\\" || code < 0x20 || code === 0x7f;
}

// 画面のパスとして受け付けるか
function isPagePath(path: string): boolean {
  // 「%」つきの書き方（%2e・%61 など）は、ブラウザやサーバーが別のパスに読み替えうる。
  // このサイトの画面のパスには使っていないので、まとめて受け付けない（クエリの「%」は構わない）
  if (path.includes("%")) return false;
  // 「.」「..」の区切りは、ブラウザが取り除いて別のパスにする
  if (path.split("/").some((segment) => segment === "." || segment === "..")) return false;
  // API は画面ではない
  const lowered = path.toLowerCase();
  return lowered !== "/api" && !lowered.startsWith("/api/");
}

export function safeNext(value: string | null | undefined): string {
  if (!value || !value.startsWith("/")) return HOME_PATH;
  // 「//host」や「/\host」は、ブラウザが別サイトとして解釈しうる。制御文字も受け付けない
  if (/^\/[/\\]/.test(value) || [...value].some(isUnsafeCharacter)) return HOME_PATH;
  const path = value.split(/[?#]/)[0] ?? "";
  if (!isPagePath(path)) return HOME_PATH;
  if (AUTH_PAGES.some((page) => path === page || path.startsWith(`${page}/`))) return HOME_PATH;
  return value;
}

// ログイン・登録に成功した直後（＝ログイン済みでゲスト専用の画面にいるとき）の行き先。
// - 登録の直後は、必ず確認待ち画面へ移す（行き先が利用開始前でも開けるページのときも、
//   確認メールを送ったことを伝えるため）。確認リンクや確認待ち画面は、行き先として引き継がない
// - ログインの直後は、開こうとしていたページへ移す。利用開始前かどうかは、移った先のガードが見る
//   （確認メールのリンクやアカウント編集のように、利用開始前でも開けるページがあるため）
export function destinationAfterSignIn(input: {
  activated: boolean;
  from: string;
  next: string | null;
}): string {
  const target = safeNext(input.next);
  if (input.activated || input.from !== "/register") return target;
  if (input.next === null || target.startsWith("/verify-email")) return "/verify-email";
  return `/verify-email?next=${encodeURIComponent(target)}`;
}
