import { Navigate, useSearchParams } from "react-router";
import { lastPage } from "../pageNumbers.ts";
import { PAGE_PARAM } from "./usePageParam.ts";

type Props = { perPage: number; total: number };

// 開いたページ番号が最後のページより先かどうか（0件の1ページ目は「0件」の表示に任せる）
export function isPastLastPage({ page, count }: { page: number; count: number }): boolean {
  return count === 0 && page > 1;
}

// 最後の1件を消したあとや、URL のページ番号が大きすぎるときに、最後のページへ移す（CM0-03）
export function PastLastPage({ perPage, total }: Props) {
  const [searchParams] = useSearchParams();
  const next = new URLSearchParams(searchParams);
  const last = lastPage(total, perPage);
  if (last <= 1) next.delete(PAGE_PARAM);
  else next.set(PAGE_PARAM, String(last));
  const query = next.toString();
  return <Navigate to={query ? `?${query}` : "."} replace />;
}
