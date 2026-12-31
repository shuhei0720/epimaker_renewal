import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import type { ReactNode } from "react";
import { Link, Navigate, useLocation } from "react-router";
import { ApiError, GENERIC_ERROR_MESSAGE } from "../lib/apiClient.ts";
import { Spinner } from "../lib/ui/Spinner.tsx";
import { SESSION_KEY } from "../lib/useAuth.ts";

function Notice({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="mx-auto max-w-xl px-4 py-16 text-center">
      <h1 className="text-xl font-bold text-slate-900">{title}</h1>
      {children}
      <p className="mt-8">
        <Link to="/" className="link">
          トップへ戻る
        </Link>
      </p>
    </div>
  );
}

export function NotFoundPage() {
  return <Notice title="ページが見つかりません。" />;
}

export function ForbiddenPage() {
  return <Notice title="このページを表示する権限がありません。" />;
}

export function ServerErrorNotice({ requestId }: { requestId?: string | null }) {
  return (
    <Notice title={GENERIC_ERROR_MESSAGE}>
      {requestId ? (
        <p className="mt-3 text-sm text-slate-500">お問い合わせ番号：{requestId}</p>
      ) : null}
    </Notice>
  );
}

// ログインが切れていたら、ログイン状態を取り直す（ガードがログイン画面へ移す）
function SessionExpired() {
  const client = useQueryClient();
  useEffect(() => {
    void client.invalidateQueries({ queryKey: SESSION_KEY });
  }, [client]);
  return null;
}

// 「メール未確認」で断られたら、ログイン状態を取り直してから確認待ち画面へ移す。
// 取り直さずに移すと、画面が覚えている古い状態（確認済み）のせいで元のページへ戻され、往復してしまう
function Unverified({ next }: { next: string }) {
  const client = useQueryClient();
  const [ready, setReady] = useState(false);
  useEffect(() => {
    let active = true;
    void client.refetchQueries({ queryKey: SESSION_KEY }).finally(() => {
      if (active) setReady(true);
    });
    return () => {
      active = false;
    };
  }, [client]);
  if (!ready) return <Spinner />;
  return <Navigate to={`/verify-email?next=${encodeURIComponent(next)}`} replace />;
}

// データ取得の失敗を、種類に応じた画面にする（CM0-05・CM0-06）
export function ErrorView({ error }: { error: unknown }) {
  const location = useLocation();
  if (!(error instanceof ApiError)) return <ServerErrorNotice />;
  switch (error.kind) {
    case "not_found":
    case "validation":
      return <NotFoundPage />;
    case "forbidden":
      return <ForbiddenPage />;
    case "unauthenticated":
      return <SessionExpired />;
    case "unverified":
      return <Unverified next={location.pathname + location.search} />;
    case "rate_limited":
      return <Notice title={error.message} />;
    default:
      return <ServerErrorNotice requestId={error.requestId} />;
  }
}
