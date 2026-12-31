import { useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { Link, Navigate, useSearchParams } from "react-router";
import { GuestCard } from "../../app/GuestLayout.tsx";
import { useLogout } from "../../app/useLogout.ts";
import { useFlash } from "../../lib/flash.tsx";
import { safeNext } from "../../lib/safeNext.ts";
import { FormError } from "../../lib/ui/FormError.tsx";
import { SESSION_KEY, useAuth } from "../../lib/useAuth.ts";
import { useSubmit } from "../../lib/useSubmit.ts";
import { resendVerification } from "./api.ts";
import { rememberNext } from "./nextPath.ts";

const RESENT =
  "ユーザ登録時に入力頂いたメールアドレス宛にメールアドレス確認リンクを再送しました";

// 確認待ち画面（AUTH-03）
export function VerifyEmailPage() {
  const { user } = useAuth();
  const [searchParams] = useSearchParams();
  const flash = useFlash();
  const { logout, isPending: loggingOut } = useLogout();
  const next = searchParams.get("next");
  const client = useQueryClient();
  const resend = useSubmit(resendVerification, {
    fields: [],
    onSuccess: ({ already_verified: alreadyVerified }) => {
      // 別のタブで確認が済んでいた場合は、送っていないので「再送しました」とは出さず、先へ進む
      if (alreadyVerified) void client.invalidateQueries({ queryKey: SESSION_KEY });
      else flash.show(RESENT);
    },
  });

  const userId = user?.id;
  useEffect(() => {
    if (userId !== undefined) rememberNext(next, userId);
  }, [next, userId]);

  if (user?.is_activated) return <Navigate to={safeNext(next)} replace />;
  const hasEmail = Boolean(user?.email);

  return (
    <GuestCard>
      <p className="mb-4 text-sm text-slate-600">
        ご登録頂きありがとうございます。メールアドレス確認のリンクを送付しましたので、メールに記載のリンクをクリックしてください。メールが届いていない場合には、再送も可能です
      </p>
      {user && !hasEmail ? (
        <p className="mb-4 text-sm text-slate-600">
          メールアドレスが登録されていません。
          <Link to="/profile" className="link">
            アカウント編集
          </Link>
          からメールアドレスを登録してください。
        </p>
      ) : null}
      <FormError message={resend.formError} />
      <div className="flex items-center justify-between gap-4">
        <button
          type="button"
          className="btn-primary"
          disabled={resend.isPending || !hasEmail}
          onClick={() => {
            flash.clear();
            resend.submit(undefined);
          }}
        >
          メールアドレス確認リンクの再送
        </button>
        <button type="button" className="link text-sm" disabled={loggingOut} onClick={logout}>
          ログアウト
        </button>
      </div>
    </GuestCard>
  );
}
