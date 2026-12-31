import { useState } from "react";
import { GuestCard } from "../../app/GuestLayout.tsx";
import { useFlash } from "../../lib/flash.tsx";
import { FormError } from "../../lib/ui/FormError.tsx";
import { FormField } from "../../lib/ui/FormField.tsx";
import { useSubmit } from "../../lib/useSubmit.ts";
import { forgotPassword } from "./api.ts";

export function ForgotPasswordPage() {
  const flash = useFlash();
  const [email, setEmail] = useState("");
  const form = useSubmit(forgotPassword, {
    fields: ["email"],
    onSuccess: ({ message }) => flash.show(message),
  });

  return (
    <GuestCard>
      <p className="mb-4 text-sm text-slate-600">
        パスワードをお忘れですか？ご登録時のメールアドレスを入力頂ければ、パスワードリセットのためのリンクをメールで送信いたします
      </p>
      <form
        noValidate
        className="space-y-4"
        onSubmit={(event) => {
          event.preventDefault();
          flash.clear();
          form.submit(email);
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
        <div className="flex justify-end">
          <button type="submit" className="btn-primary" disabled={form.isPending}>
            パスワードリセットメールを送信
          </button>
        </div>
      </form>
    </GuestCard>
  );
}
