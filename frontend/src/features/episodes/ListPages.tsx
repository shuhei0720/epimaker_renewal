import { useQuery } from "@tanstack/react-query";
import { Page } from "../../app/AppLayout.tsx";
import { usePageParam } from "../../lib/ui/usePageParam.ts";
import { EPISODES_KEY, listEpisodes } from "./api.ts";
import type { ListKind } from "./api.ts";
import { EpisodeList } from "./EpisodeList.tsx";

type Props = { kind: ListKind; title: string; emptyText: string; variant?: "card" | "full" };

function ListPage({ kind, title, emptyText, variant }: Props) {
  const page = usePageParam();
  const query = useQuery({
    queryKey: [EPISODES_KEY, kind, page],
    queryFn: () => listEpisodes(kind, page),
  });
  return (
    <Page title={title}>
      <EpisodeList query={query} emptyText={emptyText} variant={variant} />
    </Page>
  );
}

const NO_EPISODES = "まだ投稿がありません！";

// みんなの投稿（EP-05）
export const EpisodeIndexPage = () => (
  <ListPage kind="public" title="みんなのエピソード一覧" emptyText={NO_EPISODES} />
);

// いいねランキング（EP-12）
export const RankingPage = () => (
  <ListPage kind="ranking" title="いいねランキング" emptyText={NO_EPISODES} />
);

// 自分のエピソード一覧（EP-13）
export const MyEpisodesPage = () => (
  <ListPage kind="mine" title="自分のエピソード一覧" emptyText={NO_EPISODES} variant="full" />
);

// コメントしたエピソード一覧（EP-14）
export const MyCommentedPage = () => (
  <ListPage
    kind="commented"
    title="コメントしたエピソード一覧"
    emptyText="まだコメントした投稿がありません！"
    variant="full"
  />
);

// いいねしたエピソード一覧（EP-15）
export const MyLikedPage = () => (
  <ListPage
    kind="liked"
    title="いいねしたエピソード一覧"
    emptyText="まだいいねした投稿がありません！"
    variant="full"
  />
);
