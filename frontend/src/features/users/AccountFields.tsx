import { Avatar } from "../../lib/ui/Avatar.tsx";
import { FormField } from "../../lib/ui/FormField.tsx";
import { TextField } from "../../lib/ui/TextField.tsx";
import type { AccountValues } from "./accountRules.ts";
import { AVATAR_ACCEPT, avatarProblem } from "./avatarRules.ts";

type Props = {
  values: AccountValues;
  onChange: (values: AccountValues) => void;
  errors: Record<string, string[]>;
  avatarUrl: string | null;
  canChangeEmail: boolean;
};

const EMAIL_LOCKED = "SNSログインの会員はメールアドレスを変更できません。";

// 名前・メールアドレス・プロフィール画像・自己紹介の入力欄（本人の編集と管理者の編集で共通）
export function AccountFields({ values, onChange, errors, avatarUrl, canChangeEmail }: Props) {
  const set = <K extends keyof AccountValues>(name: K, value: AccountValues[K]) =>
    onChange({ ...values, [name]: value });
  // 大きすぎる画像は、送る前にここでエラーにする（呼び出し側は accountProblems で送信を止める）
  const avatarError = avatarProblem(values.avatar);

  return (
    <>
      <TextField
        id="name"
        label="名前"
        type="text"
        autoComplete="name"
        value={values.name}
        onChange={(value) => set("name", value)}
        errors={errors.name}
      />
      <TextField
        id="email"
        label="メールアドレス"
        type="email"
        autoComplete="username"
        disabled={!canChangeEmail}
        value={values.email}
        onChange={(value) => set("email", value)}
        errors={errors.email}
        hint={canChangeEmail ? null : <span className="text-slate-500">{EMAIL_LOCKED}</span>}
      />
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
            accept={AVATAR_ACCEPT}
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
