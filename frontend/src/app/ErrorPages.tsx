import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import type { ReactNode } from "react";
import { Link, Navigate, useLocation } from "react-router";
import { ApiError, GENERIC_ERROR_MESSAGE } from "../lib/apiClient.ts";
import { Spinner } from "../lib/ui/Spinner.tsx";
import type { Account } from "../lib/types.ts";
import { refetchSession } from "../lib/useAuth.ts";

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

type Recheck = { state: "checking" } | { state: "failed"; error: unknown } | { state: "done"; user: Account | null };

// ページのAPIに「ログイン切れ」「メール未確認」と断られたら、ログイン状態を取り直して結果を返す
function useSessionRecheck(): Recheck {
  const client = useQueryClient();
  const [result, setResult] = useState<Recheck>({ state: "checking" });
  useEffect(() => {
    let active = true;
    void refetchSession(client).then((outcome) => {
      if (!active) return;
      setResult(outcome.ok ? { state: "done", user: outcome.user } : { state: "failed", error: outcome.error });
    });
    return () => {
      active = false;
    };
  }, [client]);
  return result;
}

// 取り直しに失敗したときの表示。ここで ErrorView に戻すと、同じ取り直しを繰り返してしまう
function RecheckFailed({ error }: { error: unknown }) {
  return <ServerErrorNotice requestId={error instanceof ApiError ? error.requestId : null} />;
}

// ログインが切れていたら、ログイン状態を取り直す（未ログインになれば、ガードがログイン画面へ移す）
function SessionExpired() {
  const recheck = useSessionRecheck();
  if (recheck.state === "checking") return <Spinner />;
  if (recheck.state === "failed") return <RecheckFailed error={recheck.error} />;
  // ログイン中のままなのにページだけ断られた（食い違い）なら、白い画面にせずエラーを出す
  return recheck.user ? <ServerErrorNotice /> : null;
}

// 「メール未確認」で断られたら、ログイン状態を取り直してから確認待ち画面へ移す。
// 取り直さずに移すと、画面が覚えている古い状態（確認済み）のせいで元のページへ戻され、往復してしまう
function Unverified({ next }: { next: string }) {
  const recheck = useSessionRecheck();
  if (recheck.state === "checking") return <Spinner />;
  if (recheck.state === "failed") return <RecheckFailed error={recheck.error} />;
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
