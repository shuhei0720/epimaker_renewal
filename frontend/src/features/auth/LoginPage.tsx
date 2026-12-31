import { useState } from "react";
import { Link, useSearchParams } from "react-router";
import { GuestCard } from "../../app/GuestLayout.tsx";
import { FormError } from "../../lib/ui/FormError.tsx";
import { FormField } from "../../lib/ui/FormField.tsx";
import { useSetSession } from "../../lib/useAuth.ts";
import { useSubmit } from "../../lib/useSubmit.ts";
import { login } from "./api.ts";
import { PROVIDER_NAMES, SocialButtons } from "./SocialButtons.tsx";

export function LoginPage() {
  const [searchParams] = useSearchParams();
  const setSession = useSetSession();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [remember, setRemember] = useState(false);
  const next = searchParams.get("next");
  const failedProvider = PROVIDER_NAMES[searchParams.get("error") ?? ""];

  const form = useSubmit(login, {
    fields: ["email", "password"],
    // 行き先（元のページ・確認待ち画面）は GuestOnly が決める
    onSuccess: ({ user }) => setSession(user),
  });

  return (
    <GuestCard>
      {failedProvider ? (
        <FormError message={`${failedProvider}でのログインに失敗しました。もう一度お試しください。`} />
      ) : null}
      <SocialButtons action="ログイン" next={next} />
      <hr className="my-6 border-slate-200" />
      <form
        noValidate
        className="space-y-4"
        onSubmit={(event) => {
          event.preventDefault();
          form.submit({ email, password, remember });
        }}
      >
        <FormError message={form.formError} />
        <FormField label="メールアドレス" htmlFor="email" errors={form.fieldErrors.email}>
          <input
            id="email"
            type="email"
            autoComplete="username"
            autoFocus
            className="field"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />
        </FormField>
        <FormField label="パスワード" htmlFor="password" errors={form.fieldErrors.password}>
          <input
            id="password"
            type="password"
            autoComplete="current-password"
            className="field"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
        </FormField>
        <label className="flex items-center gap-2 text-sm text-slate-600">
          <input
            type="checkbox"
            className="h-4 w-4 rounded border-slate-300"
            checked={remember}
            onChange={(event) => setRemember(event.target.checked)}
          />
          このブラウザに認証情報を記憶
        </label>
        <div className="flex items-center justify-end gap-4">
          <Link to="/forgot-password" className="link text-sm">
            パスワードを忘れた？
          </Link>
          <button type="submit" className="btn-primary" disabled={form.isPending}>
            ログイン
          </button>
        </div>
      </form>
      <p className="mt-6 text-center text-sm text-slate-600">
        <Link to={next ? `/register?next=${encodeURIComponent(next)}` : "/register"} className="link">
          ご登録はこちら
        </Link>
      </p>
    </GuestCard>
  );
}
