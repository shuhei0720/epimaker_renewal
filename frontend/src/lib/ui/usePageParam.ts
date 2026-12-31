import { useSearchParams } from "react-router";

// 一覧のページ番号を載せる、URL のパラメータ名
export const PAGE_PARAM = "page";

// サーバーが受け付けるページ番号の上限（これを超えると入力エラーになる）
const MAX_PAGE = 1_000_000;

// URL の ?page=N を読む。数字でない・1未満は1ページ目に、大きすぎる値は上限にする
export function usePageParam(): number {
  const [searchParams] = useSearchParams();
  const value = Number(searchParams.get(PAGE_PARAM));
  if (!Number.isInteger(value) || value < 1) return 1;
  return Math.min(value, MAX_PAGE);
}
