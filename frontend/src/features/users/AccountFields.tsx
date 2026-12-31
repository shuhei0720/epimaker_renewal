import { Avatar } from "../../lib/ui/Avatar.tsx";
import { FormField } from "../../lib/ui/FormField.tsx";
import { avatarProblem } from "./avatarRules.ts";

export type AccountValues = { name: string; email: string; bio: string; avatar: File | null };

type Props = {
  values: AccountValues;
  onChange: (values: AccountValues) => void;
  errors: Record<string, string[]>;
  avatarUrl: string | null;
  canChangeEmail: boolean;
};

export const EMAIL_LOCKED = "SNSログインの会員はメールアドレスを変更できません。";
const EMAIL_REQUIRED = "メールアドレスは必ず指定してください。";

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

// 名前・メールアドレス・プロフィール画像・自己紹介の入力欄（本人の編集と管理者の編集で共通）
export function AccountFields({ values, onChange, errors, avatarUrl, canChangeEmail }: Props) {
  const set = <K extends keyof AccountValues>(name: K, value: AccountValues[K]) =>
    onChange({ ...values, [name]: value });
  // 大きすぎる画像は、送る前にここでエラーにする（呼び出し側は accountProblems で送信を止める）
  const avatarError = avatarProblem(values.avatar);

  return (
    <>
      <FormField label="名前" htmlFor="name" errors={errors.name}>
        <input
          id="name"
          type="text"
          autoComplete="name"
          className="field"
          value={values.name}
          onChange={(event) => set("name", event.target.value)}
        />
      </FormField>
      <FormField
        label="メールアドレス"
        htmlFor="email"
        errors={errors.email}
        hint={canChangeEmail ? null : <span className="text-slate-500">{EMAIL_LOCKED}</span>}
      >
        <input
          id="email"
          type="email"
          autoComplete="username"
          className="field"
          disabled={!canChangeEmail}
          value={values.email}
          onChange={(event) => set("email", event.target.value)}
        />
      </FormField>
      <FormField
        label="プロフィール画像（1MBまで）"
        htmlFor="avatar"
        errors={avatarError ? [avatarError] : errors.avatar}
      >
        <div className="flex items-center gap-4">
          <Avatar src={avatarUrl} size="lg" alt="現在のプロフィール画像" />
          <input
            id="avatar"
            type="file"
            accept="image/jpeg,image/png,image/gif,image/webp"
            className="field"
            onChange={(event) => set("avatar", event.target.files?.[0] ?? null)}
          />
        </div>
      </FormField>
      <FormField label="自己紹介" htmlFor="bio" errors={errors.bio}>
        <textarea
          id="bio"
          rows={5}
          className="field"
          value={values.bio}
          onChange={(event) => set("bio", event.target.value)}
        />
      </FormField>
    </>
  );
}
