import { HOME_PATH, safeNext } from "../../lib/safeNext.ts";

// SNSログインの開始URL。開こうとしていたページがあれば、サーバーに預けてログイン後に戻してもらう（AUTH-08）。
// SNSから戻ったあとはサーバーが直接そのページへ移すので、行き先はサーバーでも検証している
// （backend/app/features/oauth/next_path.py）
export function socialLoginHref(provider: string, next: string | null): string {
  const base = `/api/auth/${provider}/redirect`;
  const target = safeNext(next);
  return target === HOME_PATH ? base : `${base}?next=${encodeURIComponent(target)}`;
}
