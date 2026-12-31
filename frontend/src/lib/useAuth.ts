import { useQuery, useQueryClient } from "@tanstack/react-query";
import type { Query, QueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { api } from "./apiClient.ts";
import { isMemberData } from "./memberData.ts";
import type { Account, Session } from "./types.ts";

export const SESSION_KEY = ["session"] as const;

// 会員が替わったときに捨てる取得結果（ログイン状態そのものと、サイトのデータは残す）
const memberData = { predicate: (query: Query) => isMemberData(query, SESSION_KEY) };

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

// 別のタブでログアウト・別の会員でログインしたあと、このタブに戻ってきたときのための見張り。
// 会員が替わったら、前の会員のために取ってあったデータを捨てる（画面のいちばん外側で1回だけ使う）
export function useForgetPreviousMember(): void {
  const client = useQueryClient();
  const { user, isLoading } = useAuth();
  const current = user ? user.id : null;
  const previous = useRef<number | null>(null);
  useEffect(() => {
    if (isLoading) return;
    const before = previous.current;
    previous.current = current;
    if (before === null || before === current) return;
    // 別の会員になったなら、表示中のデータを取り直す。ログアウトなら捨てるだけ（ガードが画面を移す）
    if (current === null) client.removeQueries(memberData);
    else void client.resetQueries(memberData);
  }, [client, current, isLoading]);
}

// ログイン状態を取り直し、その結果を返す（「ログイン切れ」「メール未確認」と断られたときに使う）
export async function refetchSession(
  client: QueryClient,
): Promise<{ ok: true; user: Account | null } | { ok: false; error: unknown }> {
  await client.refetchQueries({ queryKey: SESSION_KEY });
  const state = client.getQueryState<Session>(SESSION_KEY);
  if (!state || state.status !== "success") return { ok: false, error: state?.error ?? null };
  return { ok: true, user: state.data?.user ?? null };
}

// ログイン・ログアウト・アカウント更新のあとに、覚えているログイン状態を入れ替える
export function useSetSession(): (user: Account | null) => void {
  const client = useQueryClient();
  return (user) => {
    client.setQueryData<Session>(SESSION_KEY, { user });
    // 会員が変わると見えるデータも変わるので、ほかの取得結果は捨てる
    client.removeQueries(memberData);
  };
}
