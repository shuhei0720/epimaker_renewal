// レベルバッジの画像（PF-04）。どのバッジを出すかはサーバーが決めて badge_level で返す。
export function badgeImage(badgeLevel: number): string {
  return `/img/badges/badge_${badgeLevel}.png`;
}
