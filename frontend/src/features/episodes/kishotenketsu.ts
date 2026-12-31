// 「起承転結の内容を反映」で本文に入れる文字列（EP-03）。
// 1000文字を超えても切り詰めない（保存時にサーバーが文字数のエラーを返す）。
export type Kishotenketsu = {
  beginning: string;
  development: string;
  turn: string;
  conclusion: string;
};

export function composeBody(parts: Kishotenketsu): string {
  return [parts.beginning, parts.development, parts.turn, parts.conclusion].join("\n");
}
