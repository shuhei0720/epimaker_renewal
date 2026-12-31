import { useState } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router";
import { GuestCard } from "../../app/GuestLayout.tsx";
import { useFlash } from "../../lib/flash.tsx";
import { FormError } from "../../lib/ui/FormError.tsx";
import { TextField } from "../../lib/ui/TextField.tsx";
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
        <TextField
          id="email"
          label="メールアドレス"
          type="email"
          autoComplete="username"
          autoFocus
          value={email}
          onChange={setEmail}
          errors={form.fieldErrors.email}
        />
        <TextField
          id="password"
          label="パスワード"
          type="password"
          autoComplete="new-password"
          value={password}
          onChange={setPassword}
          errors={form.fieldErrors.password}
        />
        <TextField
          id="password_confirmation"
          label="パスワードを再入力"
          type="password"
          autoComplete="new-password"
          value={confirmation}
          onChange={setConfirmation}
          errors={form.fieldErrors.password_confirmation}
        />
        <div className="flex justify-end">
          <button type="submit" className="btn-primary" disabled={form.isPending}>
            パスワードのリセット
          </button>
        </div>
      </form>
    </GuestCard>
  );
}
