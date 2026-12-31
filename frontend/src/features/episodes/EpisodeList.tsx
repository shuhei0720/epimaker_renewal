import type { UseQueryResult } from "@tanstack/react-query";
import { ErrorView } from "../../app/ErrorPages.tsx";
import type { Page } from "../../lib/types.ts";
import { Pagination } from "../../lib/ui/Pagination.tsx";
import { isPastLastPage, PastLastPage } from "../../lib/ui/PastLastPage.tsx";
import { Spinner } from "../../lib/ui/Spinner.tsx";
import { useNow } from "../../lib/useNow.ts";
import { EpisodeCardView, EpisodeFullItem } from "./EpisodeCardView.tsx";
import type { EpisodeCard } from "./types.ts";

type Props = {
  query: UseQueryResult<Page<EpisodeCard>>;
  emptyText: string;
  variant?: "card" | "full";
  pageParam?: string;
};

// エピソード一覧の共通表示（読み込み中・失敗・0件・ページ送り）
export function EpisodeList({ query, emptyText, variant = "card", pageParam }: Props) {
  const now = useNow();
  if (query.isPending) return <Spinner />;
  if (query.isError) return <ErrorView error={query.error} />;
  const { items, page, per_page: perPage, total } = query.data;
  if (isPastLastPage({ page, count: items.length })) {
    return <PastLastPage perPage={perPage} total={total} param={pageParam} />;
  }
  if (items.length === 0 && page === 1) {
    return <p className="card p-6 text-center text-slate-600">{emptyText}</p>;
  }
  const Item = variant === "full" ? EpisodeFullItem : EpisodeCardView;
  return (
    <>
      <div className="space-y-4">
        {items.map((episode) => (
          <Item key={episode.id} episode={episode} now={now} />
        ))}
      </div>
      <Pagination page={page} perPage={perPage} total={total} param={pageParam} />
    </>
  );
}
