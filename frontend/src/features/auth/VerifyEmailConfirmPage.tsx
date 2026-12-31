import { useEffect, useRef, useState } from "react";
import { Link, Navigate, useSearchParams } from "react-router";
import { GuestCard } from "../../app/GuestLayout.tsx";
import { HOME_PATH } from "../../lib/safeNext.ts";
import { FormError } from "../../lib/ui/FormError.tsx";
import { Spinner } from "../../lib/ui/Spinner.tsx";
import { useAuth, useSetSession } from "../../lib/useAuth.ts";
import { useSubmit } from "../../lib/useSubmit.ts";
import { verifyEmail } from "./api.ts";
import { takeRememberedNext } from "./rememberedNext.ts";

// 確認メールのリンク先（AUTH-02）。ログイン中の会員として確認を完了し、元のページへ移す
export function VerifyEmailConfirmPage() {
  const { user } = useAuth();
  const [searchParams] = useSearchParams();
  const setSession = useSetSession();
  const token = searchParams.get("token") ?? "";
  const started = useRef(false);
  const [destination, setDestination] = useState<string | null>(null);

  const confirm = useSubmit(verifyEmail, {
    fields: [],
    onSuccess: ({ user: verified }) => {
      // 覚えておいた戻り先は、ここで1回だけ取り出す
      setDestination(takeRememberedNext(verified.id));
      setSession(verified);
    },
  });
  const { submit } = confirm;

  useEffect(() => {
    if (!user || user.email_verified || started.current) return;
    started.current = true; // 開発時の二重実行でも1回だけ送る
    submit(token);
  }, [user, token, submit]);

  if (destination) return <Navigate to={destination} replace />;
  // すでに確認済みの会員がリンクを開き直した場合（確認の送信はしていない）
  if (user?.email_verified && !confirm.isPending && !confirm.formError) {
    return <Navigate to={HOME_PATH} replace />;
  }
  if (!confirm.formError) return <Spinner label="メールアドレスを確認しています" />;

  return (
    <GuestCard>
      <FormError message={confirm.formError} />
      <p className="text-sm">
        <Link to="/verify-email" className="link">
          確認メールの再送はこちら
        </Link>
      </p>
    </GuestCard>
  );
}
