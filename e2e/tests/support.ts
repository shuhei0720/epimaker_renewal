import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { expect } from "@playwright/test";
import type { Locator, Page } from "@playwright/test";
import { MAIL_SINK_HTTP_PORT } from "../ports.ts";

const E2E_DIR = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const MAIL_API = `http://127.0.0.1:${MAIL_SINK_HTTP_PORT}`;

type Seed = {
  password: string;
  users: Record<string, { id: number; name: string; email: string }>;
  episodes: Record<string, { id: number; title: string }>;
};

let cached: Seed | null = null;

// シード投入時に書き出された、会員・エピソードの番号
export function seed(): Seed {
  cached ??= JSON.parse(readFileSync(path.join(E2E_DIR, ".state", "seed.json"), "utf-8")) as Seed;
  return cached;
}

export const user = (key: string) => seed().users[key]!;
export const episode = (key: string) => seed().episodes[key]!;

// 準備（auth.setup.ts）で保存した、会員ごとのログイン状態
export const stateOf = (key: string) => path.join(E2E_DIR, ".state", "auth", `${key}.json`);
export const DIST_DIR = path.resolve(E2E_DIR, "..", "frontend", "dist");

// 開いているログイン画面の欄を埋めて「ログイン」を押す
export async function submitLogin(page: Page, email: string, password = seed().password): Promise<void> {
  await page.getByLabel("メールアドレス").fill(email);
  await page.getByLabel("パスワード", { exact: true }).fill(password);
  await page.getByRole("button", { name: "ログイン", exact: true }).click();
}

export async function login(page: Page, email: string, password = seed().password): Promise<void> {
  await page.goto("/login");
  await submitLogin(page, email, password);
}

// 開いている登録画面の4つの欄を埋める（「登録」を押すのは呼ぶ側）
export async function fillRegistration(
  page: Page,
  { name, email, password = seed().password }: { name: string; email: string; password?: string },
): Promise<void> {
  await page.getByLabel("名前").fill(name);
  await page.getByLabel("メールアドレス").fill(email);
  await page.getByLabel("パスワード", { exact: true }).fill(password);
  await page.getByLabel("パスワードを再入力").fill(password);
}

// 新しい会員を登録し、確認待ち画面が出たところで、そのメールアドレスを返す
export async function registerNew(page: Page): Promise<string> {
  const email = `${unique("fresh")}@example.com`;
  await page.goto("/register");
  await fillRegistration(page, { name: "確認前の会員", email });
  await page.getByRole("button", { name: "登録", exact: true }).click();
  await expect(page.getByRole("button", { name: "メールアドレス確認リンクの再送" })).toBeVisible();
  return email;
}

// サーバーエラー（500）の応答。検証環境では起こせない失敗の画面を確かめるときに route.fulfill へ渡す
export const serverError = (requestId: string) => ({
  status: 500,
  contentType: "application/json",
  body: JSON.stringify({ message: "エラーが発生しました。", code: "internal_error", errors: {}, request_id: requestId }),
});

type Mail = { to: string[]; subject: string; text: string; html: string; reply_to: string | null };

// メールアドレスの確認メールの件名
export const VERIFY_SUBJECT = "メールアドレスの確認";

// 宛先に届いたメールを、届くまで待って返す（件名で絞れる。count 通目が届くまで待つ）
export async function waitForMail(to: string, subject?: string, count = 1): Promise<Mail> {
  let found: Mail[] = [];
  await expect
    .poll(
      async () => {
        const response = await fetch(`${MAIL_API}/messages?to=${encodeURIComponent(to)}`);
        const all = (await response.json()) as Mail[];
        found = subject ? all.filter((mail) => mail.subject === subject) : all;
        return found.length;
      },
      { message: `${to} 宛のメール（${subject ?? "件名を問わない"}）` },
    )
    .toBeGreaterThanOrEqual(count);
  return found[count - 1]!;
}

export function linkIn(mail: Mail): string {
  const match = mail.text.match(/https?:\/\/\S+/);
  if (!match) throw new Error(`メールにURLがない: ${mail.text}`);
  return match[0];
}

// テストごとに重複しない文字列（題名・メールアドレス用）
export function unique(prefix: string): string {
  return `${prefix}${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;
}

export const heading = (page: Page, name: string) =>
  page.getByRole("heading", { level: 1, name, exact: true });

export const flash = (page: Page) => page.getByRole("status");

// 画像が実際に読み込めて表示できていること（src の文字列が合っていても、ファイルがなければ落ちる）
export async function expectImageLoaded(image: Locator): Promise<void> {
  await expect(image).toBeVisible();
  await expect
    .poll(() => image.evaluate((element) => (element as HTMLImageElement).naturalWidth), {
      message: "画像が読み込めていること",
    })
    .toBeGreaterThan(0);
}
