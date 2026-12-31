// ランキング上位3件に付けるメダル（EP-12）。
const MEDALS: Record<number, string> = { 1: "👑", 2: "🥈", 3: "🥉" };

export function medalFor(rank: number | null | undefined): string {
  return rank ? (MEDALS[rank] ?? "") : "";
}
