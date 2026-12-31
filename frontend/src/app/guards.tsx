import { Fragment } from "react";
import type { ReactNode } from "react";
import { Navigate, Outlet, useLocation, useSearchParams } from "react-router";
import { destinationAfterSignIn } from "../lib/safeNext.ts";
import { Spinner } from "../lib/ui/Spinner.tsx";
import { useAuth } from "../lib/useAuth.ts";
import { ErrorView, ForbiddenPage } from "./ErrorPages.tsx";

function useNextParam(): string {
  const location = useLocation();
  return encodeURIComponent(location.pathname + location.search);
}

// ログイン必須。未ログインならログイン画面へ移し、ログイン後に元のページへ戻す
export function RequireUser({ children }: { children?: ReactNode }) {
  const { user, isLoading, error } = useAuth();
  const next = useNextParam();
  if (isLoading) return <Spinner />;
  // ログイン状態を確かめられなかったときは、ログイン画面へ移さずエラーを出す（CM0-06）
  if (error) return <ErrorView error={error} />;
  if (!user) return <Navigate to={`/login?next=${next}`} replace />;
  // 会員が替わったら（別のタブでログインし直した場合）、中の画面を作り直す。
  // 書きかけの入力を残すと、そのまま送信したときに別の会員の投稿・変更になってしまう
  return <Fragment key={user.id}>{children ?? <Outlet />}</Fragment>;
}

// 利用開始済み（メール確認済み、またはSNS連携済み）が必要。まだなら確認待ち画面へ移す
export function RequireActivated({ children }: { children?: ReactNode }) {
  const { user } = useAuth();
  const next = useNextParam();
  return (
    <RequireUser>
      {user && !user.is_activated ? (
        <Navigate to={`/verify-email?next=${next}`} replace />
      ) : (
        (children ?? <Outlet />)
      )}
    </RequireUser>
  );
}

// 管理者専用。権限がなければ「権限がありません」の画面にする
export function RequireAdmin() {
  const { user } = useAuth();
  return <RequireActivated>{user?.is_admin ? <Outlet /> : <ForbiddenPage />}</RequireActivated>;
}

// ゲスト専用（ログイン・登録・再設定）。ログイン済みなら、開こうとしていたページ（なければ
// 「みんなの投稿」）へ移す。ログイン・登録に成功した直後の行き先も、ここだけが決める
// （画面側でも移動すると、どちらが先に動くかで行き先が変わってしまうため）。
// 行き先の決め方は destinationAfterSignIn にまとめてある
export function GuestOnly() {
  const { user, isLoading, error } = useAuth();
  const [searchParams] = useSearchParams();
  const location = useLocation();
  if (isLoading) return <Spinner />;
  // ログイン状態を確かめられないうちは、ログイン・登録の入力もさせない（CM0-06）
  if (error) return <ErrorView error={error} />;
  if (!user) return <Outlet />;
  const destination = destinationAfterSignIn({
    activated: user.is_activated,
    from: location.pathname,
    next: searchParams.get("next"),
  });
  return <Navigate to={destination} replace />;
}
