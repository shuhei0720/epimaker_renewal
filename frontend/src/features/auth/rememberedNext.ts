import { safeNext } from "../../lib/safeNext.ts";

const STORAGE_KEY = "epimaker.next";
const KEEP_MS = 24 * 60 * 60 * 1000;

type Remembered = { userId: number; path: string; expires: number };

// 保存する文字列を作る。覚えてはいけないパスなら null
export function writeRememberedNext(path: string, userId: number, now: number): string | null {
  // 外部サイトなど、移動先にできない値は safeNext が既定のパスに置き換える
  if (safeNext(path) !== path) return null;
  // 確認待ち画面や確認リンク自身は覚えない（確認後に同じ画面へ戻って止まってしまう）
  if (path.startsWith("/verify-email")) return null;
  const remembered: Remembered = { userId, path, expires: now + KEEP_MS };
  return JSON.stringify(remembered);
}

// 保存してあった文字列から、この会員の戻り先を取り出す。使えなければ null
export function readRememberedNext(raw: string | null, userId: number, now: number): string | null {
  if (!raw) return null;
  try {
    const value = JSON.parse(raw) as Partial<Remembered>;
    if (value.userId !== userId || typeof value.path !== "string") return null;
    if (typeof value.expires !== "number" || now >= value.expires) return null;
    return safeNext(value.path) === value.path ? value.path : null;
  } catch {
    return null;
  }
}

// メール確認の前に開こうとしていたページを覚えておく。
// 確認メールのリンクは別のタブで開かれるので、タブをまたいで読める場所（localStorage）に置く
export function rememberNext(path: string | null, userId: number): void {
  if (!path) return;
  try {
    const value = writeRememberedNext(path, userId, Date.now());
    if (value) window.localStorage.setItem(STORAGE_KEY, value);
  } catch {
    // 保存できないブラウザでは、確認後に「みんなの投稿」へ移すだけにする
  }
}

// 覚えておいた戻り先を1回だけ取り出す。なければ「みんなの投稿」
export function takeRememberedNext(userId: number): string {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    window.localStorage.removeItem(STORAGE_KEY);
    return readRememberedNext(raw, userId, Date.now()) ?? safeNext(null);
  } catch {
    return safeNext(null);
  }
}
