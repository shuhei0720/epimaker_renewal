import { useState } from "react";
import { Link } from "react-router";
import { FlashMessage, useFlash } from "../../lib/flash.tsx";
import { HOME_PATH } from "../../lib/safeNext.ts";
import { FormError } from "../../lib/ui/FormError.tsx";
import { FormField } from "../../lib/ui/FormField.tsx";
import { TextField } from "../../lib/ui/TextField.tsx";
import { useAuth } from "../../lib/useAuth.ts";
import { useSubmit } from "../../lib/useSubmit.ts";
import { sendContact } from "./api.ts";
import type { ContactInput } from "./api.ts";

const COPY_NOT_SENT =
  "お問い合わせを受け付けました。確認メールは送信できませんでしたが、内容は届いています。";

const EMPTY: ContactInput = { title: "", body: "", email: "" };

// お問い合わせ（CT-01）。ゲストも会員も使える
export function ContactPage() {
  const { user } = useAuth();
  const flash = useFlash();
  const [values, setValues] = useState<ContactInput>(EMPTY);
  const set = (name: keyof ContactInput) => (value: string) =>
    setValues((current) => ({ ...current, [name]: value }));

  const form = useSubmit(sendContact, {
    fields: ["title", "body", "email"],
    onSuccess: ({ message, mail_sent }) => {
      setValues(EMPTY);
      flash.show(mail_sent ? message : COPY_NOT_SENT);
    },
  });

  return (
    <div
      className="min-h-screen bg-slate-100 bg-cover bg-center"
      style={{ backgroundImage: "url(/img/contact-bg.jpg)" }}
    >
      <div className="min-h-screen bg-white/70 px-4 py-6">
        <header className="mx-auto flex max-w-3xl items-center justify-between">
          <Link to="/" aria-label="EpiMaker トップへ">
            <img src="/img/logo.png" alt="EpiMaker" className="h-12 w-12 rounded-xl shadow-sm" />
          </Link>
          <nav aria-label="お問い合わせのメニュー" className="flex gap-4 text-sm font-semibold">
            {user ? (
              <Link to={HOME_PATH} className="link">
                EpiMaker
              </Link>
            ) : (
              <>
                <Link to="/login" className="link">
                  ログイン
                </Link>
                <Link to="/register" className="link">
                  新規登録
                </Link>
              </>
            )}
          </nav>
        </header>

        <main className="card mx-auto mt-6 max-w-3xl p-6 sm:p-8">
          <h1 className="mb-5 text-xl font-bold text-slate-900">お問い合わせ</h1>
          <FlashMessage />
          <form
            noValidate
            className="space-y-5"
            onSubmit={(event) => {
              event.preventDefault();
              flash.clear();
              form.submit(values);
            }}
          >
            <FormError message={form.formError} />
            <TextField
              id="title"
              label="件名"
              type="text"
              value={values.title}
              onChange={set("title")}
              errors={form.fieldErrors.title}
            />
            <FormField label="本文" htmlFor="body" errors={form.fieldErrors.body}>
              <textarea
                id="body"
                rows={8}
                className="field"
                value={values.body}
                onChange={(event) => set("body")(event.target.value)}
              />
            </FormField>
            <TextField
              id="email"
              label="メールアドレス"
              type="email"
              autoComplete="email"
              value={values.email}
              onChange={set("email")}
              errors={form.fieldErrors.email}
            />
            <button type="submit" className="btn-primary" disabled={form.isPending}>
              送信する
            </button>
          </form>
        </main>
      </div>
    </div>
  );
}
