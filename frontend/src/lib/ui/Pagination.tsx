import { Link, useSearchParams } from "react-router";
import { lastPage, pageItems, pageRange } from "../pageNumbers.ts";
import { PAGE_PARAM } from "./usePageParam.ts";

type Props = { page: number; perPage: number; total: number };

// 一覧のページ送り（CM0-03）。1ページに収まるときは出さない
export function Pagination({ page, perPage, total }: Props) {
  const [searchParams] = useSearchParams();
  const last = lastPage(total, perPage);
  const items = pageItems(page, last);
  if (items.length === 0) return null;

  const hrefFor = (target: number): string => {
    const next = new URLSearchParams(searchParams);
    if (target <= 1) next.delete(PAGE_PARAM);
    else next.set(PAGE_PARAM, String(target));
    const query = next.toString();
    return query ? `?${query}` : "?";
  };
  const range = pageRange(page, perPage, total);
  const cell = "inline-flex min-w-9 items-center justify-center rounded-lg px-2.5 py-1.5 text-sm";
  const idle = `${cell} border border-slate-200 bg-white text-slate-700 hover:bg-slate-100`;
  const muted = `${cell} border border-slate-200 bg-slate-100 text-slate-400`;

  const step = (target: number, enabled: boolean, wide: string, narrow: string, name: string) =>
    enabled ? (
      <Link to={hrefFor(target)} className={idle} aria-label={name} rel={name === "前のページ" ? "prev" : "next"}>
        <span className="hidden lg:inline">{wide}</span>
        <span className="lg:hidden">{narrow}</span>
      </Link>
    ) : (
      <span className={muted} aria-disabled="true">
        <span className="hidden lg:inline">{wide}</span>
        <span className="lg:hidden">{narrow}</span>
      </span>
    );

  return (
    <nav aria-label="ページ送り" className="mt-6 flex flex-col items-center gap-3 lg:flex-row lg:justify-between">
      <p className="hidden text-sm text-slate-600 lg:block">
        表示中： {range.from} から {range.to} 件目、全： {total} 件
      </p>
      <div className="flex flex-wrap items-center justify-center gap-1.5">
        {step(page - 1, page > 1, "« 前", "‹", "前のページ")}
        {items.map((item, index) =>
          item === "..." ? (
            <span key={`gap-${index}`} className={`${cell} text-slate-400`}>
              ...
            </span>
          ) : item === page ? (
            <span key={item} aria-current="page" className={`${cell} bg-slate-900 font-semibold text-white`}>
              {item}
            </span>
          ) : (
            <Link key={item} to={hrefFor(item)} className={idle}>
              {item}
            </Link>
          ),
        )}
        {step(page + 1, page < last, "次 »", "›", "次のページ")}
      </div>
    </nav>
  );
}
