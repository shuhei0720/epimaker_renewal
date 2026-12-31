import { Navigate, useSearchParams } from "react-router";
import { lastPage } from "../pageNumbers.ts";

type Props = { page: number; perPage: number; total: number; count: number; param?: string };

// 開いたページ番号が最後のページより先かどうか（0件の1ページ目は「0件」の表示に任せる）
export function isPastLastPage({ page, count }: { page: number; count: number }): boolean {
  return count === 0 && page > 1;
}

// 最後の1件を消したあとや、URL のページ番号が大きすぎるときに、最後のページへ移す（CM0-03）
export function PastLastPage({ perPage, total, param = "page" }: Omit<Props, "page" | "count">) {
  const [searchParams] = useSearchParams();
  const next = new URLSearchParams(searchParams);
  const last = lastPage(total, perPage);
  if (last <= 1) next.delete(param);
  else next.set(param, String(last));
  const query = next.toString();
  return <Navigate to={query ? `?${query}` : "."} replace />;
}
