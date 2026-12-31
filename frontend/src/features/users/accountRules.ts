// アカウント情報の入力欄の値と、送る前に画面で確かめること（本人の編集と管理者の編集で共通）
import { avatarProblem } from "./avatarRules.ts";

export type AccountValues = { name: string; email: string; bio: string; avatar: File | null };

// 保存されている会員情報のうち、入力欄と確認に使う分
type SavedAccount = { name: string; email: string | null; bio: string | null };

const EMAIL_REQUIRED = "メールアドレスは必ず指定してください。";

// 保存されている内容を、入力欄の初期値にする（画像は選んでいない状態）
export function toAccountValues(account: SavedAccount): AccountValues {
  return { name: account.name, email: account.email ?? "", bio: account.bio ?? "", avatar: null };
}

// 送る前に画面で分かる入力の誤り（欄の名前 → 文言）。空なら送ってよい
export function accountProblems(
  values: AccountValues,
  account: { email: string | null; can_change_email: boolean },
): Record<string, string[]> {
  const problems: Record<string, string[]> = {};
  const avatar = avatarProblem(values.avatar);
  if (avatar) problems.avatar = [avatar];
  // メールアドレスを持つ会員が空にした場合。空のまま送ると「変更なし」と扱われ、
  // 変わっていないのに「保存されました」と出てしまう
  if (account.can_change_email && account.email && values.email.trim() === "") {
    problems.email = [EMAIL_REQUIRED];
  }
  return problems;
}
