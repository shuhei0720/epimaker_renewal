import { useState } from "react";
import { Link, useSearchParams } from "react-router";
import { GuestCard } from "../../app/GuestLayout.tsx";
import { useFlash } from "../../lib/flash.tsx";
import { FormError } from "../../lib/ui/FormError.tsx";
import { FormField } from "../../lib/ui/FormField.tsx";
import { useSetSession } from "../../lib/useAuth.ts";
import { useSubmit } from "../../lib/useSubmit.ts";
import { avatarProblem } from "../users/avatarRules.ts";
import { register } from "./api.ts";
import { SocialButtons } from "./SocialButtons.tsx";

export const MAIL_NOT_SENT =
  "確認メールを送信できませんでした。「メールアドレス確認リンクの再送」をお試しください。";

export function RegisterPage() {
  const [searchParams] = useSearchParams();
  const setSession = useSetSession();
  const flash = useFlash();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [avatar, setAvatar] = useState<File | null>(null);
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const next = searchParams.get("next");
  const avatarError = avatarProblem(avatar);

  const form = useSubmit(register, {
    fields: ["name", "email", "avatar", "password", "password_confirmation"],
    // 登録後はログイン状態になる。確認待ち画面へは GuestOnly が移す
    onSuccess: ({ user, mail_sent }) => {
      if (!mail_sent) flash.show(MAIL_NOT_SENT, { kind: "error", afterNavigation: true });
      setSession(user);
    },
  });

  return (
    <GuestCard>
      <SocialButtons action="登録" next={next} />
      <hr className="my-6 border-slate-200" />
      <form
        noValidate
        className="space-y-4"
        onSubmit={(event) => {
          event.preventDefault();
          // 大きすぎる画像は送らない（欄のエラーを出したままにする）
          if (avatarError) return;
          form.submit({ name, email, avatar, password, password_confirmation: confirmation });
        }}
      >
        <FormError message={form.formError} />
        <FormField label="名前" htmlFor="name" errors={form.fieldErrors.name}>
          <input
            id="name"
            type="text"
            autoComplete="name"
            autoFocus
            className="field"
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
        </FormField>
        <FormField label="メールアドレス" htmlFor="email" errors={form.fieldErrors.email}>
          <input
            id="email"
            type="email"
            autoComplete="username"
            className="field"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />
        </FormField>
        <FormField
          label="プロフィール画像（任意・1MBまで）"
          htmlFor="avatar"
          errors={avatarError ? [avatarError] : form.fieldErrors.avatar}
        >
          <input
            id="avatar"
            type="file"
            accept="image/jpeg,image/png,image/gif,image/webp"
            className="field"
            onChange={(event) => setAvatar(event.target.files?.[0] ?? null)}
          />
        </FormField>
        <FormField label="パスワード" htmlFor="password" errors={form.fieldErrors.password}>
          <input
            id="password"
            type="password"
            autoComplete="new-password"
            className="field"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
        </FormField>
        <FormField
          label="パスワードを再入力"
          htmlFor="password_confirmation"
          errors={form.fieldErrors.password_confirmation}
        >
          <input
            id="password_confirmation"
            type="password"
            autoComplete="new-password"
            className="field"
            value={confirmation}
            onChange={(event) => setConfirmation(event.target.value)}
          />
        </FormField>
        <div className="flex items-center justify-end gap-4">
          <Link to={next ? `/login?next=${encodeURIComponent(next)}` : "/login"} className="link text-sm">
            既に登録済みの方
          </Link>
          <button type="submit" className="btn-primary" disabled={form.isPending}>
            登録
          </button>
        </div>
      </form>
      <p className="mt-6 space-x-4 text-center text-sm">
        <Link to="/privacy-policy" className="link">
          プライバシーポリシー
        </Link>
        <Link to="/terms-of-service" className="link">
          利用規約
        </Link>
      </p>
    </GuestCard>
  );
}
