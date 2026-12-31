import { useState } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router";
import { GuestCard } from "../../app/GuestLayout.tsx";
import { useFlash } from "../../lib/flash.tsx";
import { FormError } from "../../lib/ui/FormError.tsx";
import { FormField } from "../../lib/ui/FormField.tsx";
import { useSubmit } from "../../lib/useSubmit.ts";
import { resetPassword } from "./api.ts";

export function ResetPasswordPage() {
  const { token = "" } = useParams();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const flash = useFlash();
  const [email, setEmail] = useState(searchParams.get("email") ?? "");
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");

  const form = useSubmit(resetPassword, {
    fields: ["email", "password", "password_confirmation"],
    onSuccess: ({ message }) => {
      flash.show(message, { afterNavigation: true });
      navigate("/login", { replace: true });
    },
  });

  return (
    <GuestCard>
      <form
        noValidate
        className="space-y-4"
        onSubmit={(event) => {
          event.preventDefault();
          form.submit({ token, email, password, password_confirmation: confirmation });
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
        <div className="flex justify-end">
          <button type="submit" className="btn-primary" disabled={form.isPending}>
            パスワードのリセット
          </button>
        </div>
      </form>
    </GuestCard>
  );
}
