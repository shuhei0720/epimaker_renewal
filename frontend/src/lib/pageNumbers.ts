// ページ送りの番号の並びと、表示中の範囲（CM0-03）。

export type PageItem = number | "...";

const AROUND = 3; // 現在ページの前後に出す数

export function lastPage(total: number, perPage: number): number {
  return Math.max(1, Math.ceil(total / perPage));
}

export function pageItems(current: number, last: number): PageItem[] {
  if (last <= 1) return [];
  const shown = new Set<number>([1, last]);
  for (let page = current - AROUND; page <= current + AROUND; page += 1) {
    if (page >= 1 && page <= last) shown.add(page);
  }
  const items: PageItem[] = [];
  let previous = 0;
  for (const page of [...shown].sort((a, b) => a - b)) {
    if (page - previous > 1) items.push("...");
    items.push(page);
    previous = page;
  }
  return items;
}

export function pageRange(
  page: number,
  perPage: number,
  total: number,
): { from: number; to: number } {
  if (total === 0) return { from: 0, to: 0 };
  return { from: (page - 1) * perPage + 1, to: Math.min(page * perPage, total) };
}
