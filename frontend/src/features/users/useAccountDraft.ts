import { useState } from "react";
import { accountProblems, toAccountValues } from "./accountRules.ts";
import type { AccountValues } from "./accountRules.ts";

type EditableAccount = {
  name: string;
  email: string | null;
  bio: string | null;
  can_change_email: boolean;
};

// アカウント情報の編集中の入力（本人の編集と管理者の編集で共通）
export function useAccountDraft(account: EditableAccount) {
  const [values, setValues] = useState<AccountValues>(() => toAccountValues(account));
  // ファイル選択欄は値を外から消せないので、保存のたびに番号を変えて入力欄ごと作り直す
  const [fileKey, setFileKey] = useState(0);
  // 送信を試みたあとは、入力を直すたびに確かめ直す（直した時点でエラーが消える）
  const [checked, setChecked] = useState(false);

  return {
    values,
    setValues,
    fileKey,
    problems: checked ? accountProblems(values, account) : {},
    // 送信の直前に呼ぶ。送ってよければ true
    check(): boolean {
      setChecked(true);
      return Object.keys(accountProblems(values, account)).length === 0;
    },
    // 保存できたあとに呼ぶ。保存後の内容で入力欄を作り直す
    reset(saved: EditableAccount): void {
      setChecked(false);
      setValues(toAccountValues(saved));
      setFileKey((key) => key + 1);
    },
  };
}
