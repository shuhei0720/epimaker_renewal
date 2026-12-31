// 出すSNSボタンを決める。設定済みと分かったSNSだけを、画面の並び順のまま返す。
// configured が undefined（取得中・取得できなかった）の間は、押して失敗するボタンを出さないよう空にする
export function visibleProviders<T extends { id: string }>(
  all: readonly T[],
  configured: readonly string[] | undefined,
): T[] {
  if (!configured) return [];
  return all.filter((provider) => configured.includes(provider.id));
}
