import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./apiClient.ts";
import type { Account, Session } from "./types.ts";

export const SESSION_KEY = ["session"] as const;

// ログイン中の会員。ログイン状態はサーバーの Cookie が持ち、画面はここから読む
export function useAuth(): { user: Account | null; isLoading: boolean; error: unknown } {
  const query = useQuery({
    queryKey: SESSION_KEY,
    queryFn: () => api.get<Session>("/api/auth/me"),
    staleTime: 60_000,
    // 別のタブでメール確認・ログアウト・ログインし直しをしたあと、このタブに戻ったら状態を合わせる
    refetchOnWindowFocus: "always",
  });
  return {
    user: query.data?.user ?? null,
    isLoading: query.isPending,
    // 確かめられなかっただけで「未ログイン」と決めつけない（ガードがエラー画面を出す）
    error: query.data === undefined && query.isError ? query.error : null,
  };
}

// ログイン・ログアウト・アカウント更新のあとに、覚えているログイン状態を入れ替える
export function useSetSession(): (user: Account | null) => void {
  const client = useQueryClient();
  return (user) => {
    client.setQueryData<Session>(SESSION_KEY, { user });
    // 会員が変わると見えるデータも変わるので、ほかの取得結果は捨てる
    client.removeQueries({ predicate: (query) => query.queryKey[0] !== SESSION_KEY[0] });
  };
}
