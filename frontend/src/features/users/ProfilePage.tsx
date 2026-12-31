import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Page } from "../../app/AppLayout.tsx";
import type { Account } from "../../lib/types.ts";
import { FormError } from "../../lib/ui/FormError.tsx";
import { FormField } from "../../lib/ui/FormField.tsx";
import { SESSION_KEY, useAuth } from "../../lib/useAuth.ts";
import { useSubmit } from "../../lib/useSubmit.ts";
import { resendVerification, updatePassword } from "../auth/api.ts";
import { accountProblems, AccountFields } from "./AccountFields.tsx";
import type { AccountValues } from "./AccountFields.tsx";
import { updateProfile, USERS_KEY } from "./api.ts";

// 「保存されました」を約2秒だけ出す（PF-05）
function useSavedNotice(): [boolean, () => void] {
  const [visible, setVisible] = useState(false);
  const timer = useRef<number | undefined>(undefined);
  useEffect(() => () => window.clearTimeout(timer.current), []);
  const show = () => {
    setVisible(true);
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setVisible(false), 2000);
  };
  return [visible, show];
}

function Saved({ visible }: { visible: boolean }) {
  return visible ? (
    <p role="status" className="text-sm text-slate-600">
      保存されました
    </p>
  ) : null;
}

function SectionHeader({ title, description }: { title: string; description: string }) {
  return (
    <header className="mb-5">
      <h2 className="text-lg font-bold text-slate-900">{title}</h2>
      <p className="mt-1 text-sm text-slate-600">{description}</p>
    </header>
  );
}

function UnverifiedNotice() {
  const client = useQueryClient();
  const [sent, setSent] = useState(false);
  const sender = useSubmit(resendVerification, {
    fields: [],
    onSuccess: ({ already_verified: alreadyVerified }) => {
      // 別のタブで確認が済んでいたら、送っていないので「送信されました」とは出さず、案内を消す
      if (alreadyVerified) void client.invalidateQueries({ queryKey: SESSION_KEY });
      else setSent(true);
    },
  });
  return (
    <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
      <p>
        メールアドレスが未確認です
        <button
          type="button"
          className="link ml-2"
          disabled={sender.isPending}
          onClick={() => sender.submit(undefined)}
        >
          ここをクリックすると確認用メールを再送します
        </button>
      </p>
      {sent ? (
        <p role="status" className="mt-2 font-semibold text-emerald-700">
          あなたのメールアドレスに確認用のリンクが送信されました
        </p>
      ) : null}
      {sender.formError ? (
        <p role="alert" className="mt-2 font-semibold text-red-700">
          {sender.formError}
        </p>
      ) : null}
    </div>
  );
}

function AccountSection({ user }: { user: Account }) {
  const client = useQueryClient();
  const [saved, showSaved] = useSavedNotice();
  const [values, setValues] = useState<AccountValues>({
    name: user.name,
    email: user.email ?? "",
    bio: user.bio ?? "",
    avatar: null,
  });
  const [currentPassword, setCurrentPassword] = useState("");
  const [fileKey, setFileKey] = useState(0);
  // 送信を試みたあとは、入力を直すたびに確かめ直す（直した時点でエラーが消える）
  const [checked, setChecked] = useState(false);
  const problems = checked ? accountProblems(values, user) : {};
  const emailChanged = user.can_change_email && values.email.trim() !== (user.email ?? "");

  const form = useSubmit(updateProfile, {
    fields: ["name", "email", "bio", "avatar", "current_password"],
    onSuccess: ({ user: updated }) => {
      // ログイン状態は保ったまま、表示している会員情報だけ入れ替える
      client.setQueryData(SESSION_KEY, { user: updated });
      void client.invalidateQueries({ queryKey: [USERS_KEY] });
      void client.invalidateQueries({ queryKey: ["episodes"] });
      setValues({ name: updated.name, email: updated.email ?? "", bio: updated.bio ?? "", avatar: null });
      setCurrentPassword("");
      setChecked(false);
      setFileKey((key) => key + 1);
      showSaved();
    },
  });

  return (
    <section className="card p-4 sm:p-8">
      <SectionHeader title="アカウント情報" description="アカウント情報とメールアドレスを更新できます" />
      <form
        noValidate
        className="max-w-xl space-y-5"
        onSubmit={(event) => {
          event.preventDefault();
          setChecked(true);
          if (Object.keys(accountProblems(values, user)).length > 0) {
            form.reset();
            return;
          }
          form.submit({
            ...values,
            // メールアドレスを変えられない会員は、今の値を送らない
            email: user.can_change_email ? values.email : "",
            current_password: emailChanged ? currentPassword : "",
          });
        }}
      >
        <FormError message={form.formError} />
        <AccountFields
          key={fileKey}
          values={values}
          onChange={setValues}
          errors={{ ...form.fieldErrors, ...problems }}
          avatarUrl={user.avatar_url}
          canChangeEmail={user.can_change_email}
        />
        {emailChanged ? (
          <FormField
            label="現在のパスワード（メールアドレスの変更に必要です）"
            htmlFor="email_current_password"
            errors={form.fieldErrors.current_password}
          >
            <input
              id="email_current_password"
              type="password"
              autoComplete="current-password"
              className="field"
              value={currentPassword}
              onChange={(event) => setCurrentPassword(event.target.value)}
            />
          </FormField>
        ) : null}
        {user.email && !user.email_verified ? <UnverifiedNotice /> : null}
        <div className="flex items-center gap-4">
          <button type="submit" className="btn-primary" disabled={form.isPending}>
            保存
          </button>
          <Saved visible={saved} />
        </div>
      </form>
    </section>
  );
}

function PasswordSection() {
  const [saved, showSaved] = useSavedNotice();
  const empty = { current_password: "", password: "", password_confirmation: "" };
  const [values, setValues] = useState(empty);
  const form = useSubmit(updatePassword, {
    fields: Object.keys(empty),
    onSuccess: () => {
      setValues(empty);
      showSaved();
    },
  });
  const field = (name: keyof typeof empty, label: string, autoComplete: string) => (
    <FormField label={label} htmlFor={name} errors={form.fieldErrors[name]}>
      <input
        id={name}
        type="password"
        autoComplete={autoComplete}
        className="field"
        value={values[name]}
        onChange={(event) => setValues((current) => ({ ...current, [name]: event.target.value }))}
      />
    </FormField>
  );

  return (
    <section className="card p-4 sm:p-8">
      <SectionHeader
        title="パスワードの更新"
        description="十分に長くランダムなパスワードを使用して、アカウントのセキュリティを高めましょう"
      />
      <form
        noValidate
        className="max-w-xl space-y-5"
        onSubmit={(event) => {
          event.preventDefault();
          form.submit(values);
        }}
      >
        <FormError message={form.formError} />
        {field("current_password", "現在のパスワード", "current-password")}
        {field("password", "新しいパスワード", "new-password")}
        {field("password_confirmation", "パスワードを再入力", "new-password")}
        <div className="flex items-center gap-4">
          <button type="submit" className="btn-primary" disabled={form.isPending}>
            保存
          </button>
          <Saved visible={saved} />
        </div>
      </form>
    </section>
  );
}

// アカウント編集（PF-05・PF-06）
export function ProfilePage() {
  const { user } = useAuth();
  if (!user) return null;
  return (
    <Page title="アカウント">
      {/* 会員が替わったら（別のタブでログインし直した場合）、入力欄ごと作り直して前の会員の入力を残さない */}
      <div key={user.id} className="space-y-6">
        <AccountSection user={user} />
        {user.has_password ? <PasswordSection /> : null}
      </div>
    </Page>
  );
}
