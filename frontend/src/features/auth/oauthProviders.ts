import { useQuery } from "@tanstack/react-query";
import type { QueryClient } from "@tanstack/react-query";
import { api } from "../../lib/apiClient.ts";
import { SITE_DATA } from "../../lib/memberData.ts";

// 設定済みのSNS。サーバーの設定で決まり、デプロイし直すまで変わらない
const options = {
  queryKey: ["oauth-providers"],
  queryFn: () => api.get<{ providers: string[] }>("/api/auth/providers"),
  // 一度取れたら取り直さず、画面が使っていない間も捨てない（ログイン画面で、ボタンが後から現れてフォームがずれないように）
  staleTime: Infinity,
  gcTime: Infinity,
  // 取れなかったときは、この画面に戻ってきたときに取り直す（取れたあとは古くならないので、取り直しは起きない）
  refetchOnWindowFocus: true,
  // 会員が替わっても同じ内容なので、ログイン・ログアウトで捨てない
  meta: SITE_DATA,
};

// まだ分かっていない間（取得中・取得できなかったとき）は undefined を返す
export function useOAuthProviders(): string[] | undefined {
  return useQuery(options).data?.providers;
}

// 画面を開いたときに先に取っておく
export function prefetchOAuthProviders(client: QueryClient): void {
  void client.prefetchQuery(options);
}
