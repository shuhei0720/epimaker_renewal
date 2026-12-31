// 取得結果に付ける印。「サイトのデータ」は、会員が替わっても中身が変わらない（サイトの設定など）
export const SITE_DATA = { scope: "site" } as const;

type CachedQuery = { queryKey: readonly unknown[]; meta?: Record<string, unknown> | undefined };

// 会員が替わったときに捨てるデータかどうか。
// ログイン状態そのもの（別に入れ替える）と、「サイトのデータ」の印があるものだけを残す。印の無いものは捨てる側に倒す
export function isMemberData(query: CachedQuery, sessionKey: readonly unknown[]): boolean {
  return query.queryKey[0] !== sessionKey[0] && query.meta?.scope !== SITE_DATA.scope;
}
