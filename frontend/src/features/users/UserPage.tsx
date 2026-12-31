import { useQuery } from "@tanstack/react-query";
import { Link, useParams, useSearchParams } from "react-router";
import { Page } from "../../app/AppLayout.tsx";
import { ErrorView, NotFoundPage } from "../../app/ErrorPages.tsx";
import { Avatar } from "../../lib/ui/Avatar.tsx";
import { Spinner } from "../../lib/ui/Spinner.tsx";
import { usePageParam } from "../../lib/ui/usePageParam.ts";
import { EpisodeList } from "../episodes/EpisodeList.tsx";
import { getUserPage, listUserEpisodes, USERS_KEY } from "./api.ts";
import type { UserTab } from "./api.ts";
import { badgeImage } from "./badge.ts";

const TABS: { id: UserTab; label: string }[] = [
  { id: "posts", label: "全ての投稿" },
  { id: "liked", label: "いいねした投稿" },
  { id: "commented", label: "コメントした投稿" },
];

function useTab(): UserTab {
  const [searchParams] = useSearchParams();
  const value = searchParams.get("tab");
  return TABS.some((tab) => tab.id === value) ? (value as UserTab) : "posts";
}

function TabPanel({ userId, tab }: { userId: number; tab: UserTab }) {
  const page = usePageParam();
  const query = useQuery({
    queryKey: [USERS_KEY, userId, tab, page],
    queryFn: () => listUserEpisodes(userId, tab, page),
  });
  return <EpisodeList query={query} emptyText="まだ投稿がありません！" />;
}

// ユーザーページ（PF-01・PF-02）
export function UserPage() {
  const { id = "" } = useParams();
  const userId = /^[1-9]\d{0,15}$/.test(id) ? Number(id) : null;
  const tab = useTab();
  const query = useQuery({
    queryKey: [USERS_KEY, userId, "page"],
    queryFn: () => getUserPage(userId ?? 0),
    enabled: userId !== null,
  });

  if (userId === null) return <NotFoundPage />;
  if (query.isPending) return <Spinner />;
  if (query.isError) return <ErrorView error={query.error} />;
  const user = query.data;
  const progress =
    user.next_level_xp > 0 ? Math.min(100, (user.current_xp / user.next_level_xp) * 100) : 0;

  return (
    <Page title={`${user.name} のプロフィール`}>
      <section className="card p-4 sm:p-6">
        <div className="flex flex-col items-center gap-4 sm:flex-row sm:items-start">
          <Avatar src={user.avatar_url} size="xl" alt={`${user.name} のプロフィール画像`} />
          <div className="w-full min-w-0 flex-1">
            <p className="flex items-center justify-center gap-2 text-xl font-bold text-slate-900 sm:justify-start">
              <span className="truncate">{user.name}</span>
              <img
                src={badgeImage(user.badge_level)}
                alt={`レベルバッジ ${user.badge_level}`}
                className="h-10 w-10"
              />
            </p>
            <p className="mt-2 text-sm font-semibold text-slate-700">レベル: {user.level}</p>
            <div
              role="progressbar"
              aria-label="次のレベルまでの経験値"
              aria-valuemin={0}
              aria-valuemax={user.next_level_xp}
              aria-valuenow={user.current_xp}
              className="mt-1 h-3 w-full overflow-hidden rounded-full bg-slate-200"
            >
              <div className="h-full rounded-full bg-brand-600" style={{ width: `${progress}%` }} />
            </div>
            <p className="mt-1 text-xs text-slate-500">
              {user.current_xp} / {user.next_level_xp} XP
            </p>
            <p className="mt-4 text-sm break-words whitespace-pre-line text-slate-700 sm:text-base">
              {user.bio ?? "自己紹介がありません。"}
            </p>
            {user.is_me ? (
              <Link to="/profile" className="btn-secondary mt-4">
                アカウント編集
              </Link>
            ) : null}
          </div>
        </div>
      </section>

      {/*
        狭い画面でも、タブの文字を途中で折り返さない。画面の幅に合わせて文字と余白を段階的に詰め、320px まで1行に収める
        （端末ごとに文字の幅が少し違っても収まるよう、どの幅でも 15px 以上の余裕を残す）。
        それより狭い画面や文字を大きくしている端末では、タブの列だけを横に送る。
        下の罫線は外側の要素に引く（送れる要素の外へタブがはみ出すと、不要なスクロールが出て下線と枠が欠けるため）。
      */}
      <div className="mt-6 border-b border-slate-200">
        <div role="tablist" aria-label="投稿の種類" className="-mb-px flex gap-0.5 overflow-x-auto min-[360px]:gap-1">
          {TABS.map((item) => (
            <Link
              key={item.id}
              role="tab"
              aria-selected={item.id === tab}
              to={item.id === "posts" ? "?" : `?tab=${item.id}`}
              preventScrollReset
              className={`border-b-2 px-1 py-2 text-xs font-semibold whitespace-nowrap focus-visible:-outline-offset-2 min-[360px]:px-2 min-[400px]:text-sm sm:px-3 ${
                item.id === tab
                  ? "border-brand-600 text-brand-700"
                  : "border-transparent text-slate-500 hover:text-slate-700"
              }`}
            >
              {item.label}
            </Link>
          ))}
        </div>
      </div>
      <div role="tabpanel" className="mt-4">
        <TabPanel key={tab} userId={user.id} tab={tab} />
      </div>
    </Page>
  );
}
