import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router";
import { Page } from "../../app/AppLayout.tsx";
import { ErrorView, NotFoundPage } from "../../app/ErrorPages.tsx";
import { describeError } from "../../lib/describeError.ts";
import { formatDate } from "../../lib/dates.ts";
import { useFlash } from "../../lib/flash.tsx";
import { relativeTime } from "../../lib/relativeTime.ts";
import { Avatar } from "../../lib/ui/Avatar.tsx";
import { Spinner } from "../../lib/ui/Spinner.tsx";
import { useNow } from "../../lib/useNow.ts";
import { CommentSection } from "../comments/CommentSection.tsx";
import { deleteEpisode, EPISODES_KEY, getEpisode, setVisibility } from "./api.ts";
import { episodeKey, useEpisodeId } from "./EditPage.tsx";
import { DELETED_USER } from "./EpisodeCardView.tsx";
import { FIVE_W_FIELDS, POINT_FIELD, STORY_FIELDS } from "./fields.ts";
import { LikeButton } from "./LikeButton.tsx";
import { shareUrl } from "./share.ts";
import type { EpisodeDetail } from "./types.ts";

function OwnerActions({ episode }: { episode: EpisodeDetail }) {
  const client = useQueryClient();
  const navigate = useNavigate();
  const flash = useFlash();
  const onError = (error: unknown) => flash.show(describeError(error), { kind: "error" });

  const toggle = useMutation({
    mutationFn: () => setVisibility(episode.id, !episode.is_public),
    onSuccess: (updated) => {
      client.setQueryData(episodeKey(episode.id), updated);
      void client.invalidateQueries({ queryKey: [EPISODES_KEY], refetchType: "none" });
      void client.invalidateQueries({ queryKey: ["users"], refetchType: "none" });
      flash.show("エピソードの公開状態が変更されました。");
    },
    onError,
  });

  const remove = useMutation({
    mutationFn: () => deleteEpisode(episode.id),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: [EPISODES_KEY] });
      void client.invalidateQueries({ queryKey: ["users"] });
      flash.show("エピソードを削除しました！", { afterNavigation: true });
      navigate("/episode");
    },
    onError,
  });

  const busy = toggle.isPending || remove.isPending;
  if (!episode.can_toggle_visibility && !episode.can_edit && !episode.can_delete) return null;

  return (
    <div className="mb-4 flex flex-wrap justify-end gap-2">
      {episode.can_toggle_visibility ? (
        <button type="button" className="btn-secondary" disabled={busy} onClick={() => toggle.mutate()}>
          {episode.is_public ? "非公開にする" : "公開する"}
        </button>
      ) : null}
      {episode.can_edit ? (
        <Link to={`/episode/${episode.id}/edit`} className="btn-primary">
          編集
        </Link>
      ) : null}
      {episode.can_delete ? (
        <button
          type="button"
          className="btn-danger"
          disabled={busy}
          onClick={() => {
            if (window.confirm("本当に削除しますか？")) remove.mutate();
          }}
        >
          削除
        </button>
      ) : null}
    </div>
  );
}

function Breakdown({ episode }: { episode: EpisodeDetail }) {
  const rows = [...FIVE_W_FIELDS, POINT_FIELD, ...STORY_FIELDS];
  return (
    <section className="card mt-8 p-4 sm:p-6">
      <h2 className="text-lg font-bold text-slate-900">エピソード詳細</h2>
      <dl className="mt-3 space-y-2 text-sm sm:text-base">
        {rows.map((row) => (
          <div key={row.name} className="flex flex-col sm:flex-row sm:gap-2">
            <dt className="shrink-0 font-semibold text-slate-700">{row.detailLabel}</dt>
            <dd className="break-words whitespace-pre-line text-slate-800">{episode[row.name]}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

// 詳細画面（EP-07・EP-09〜11）
export function ShowPage() {
  const id = useEpisodeId();
  const now = useNow();
  const query = useQuery({
    queryKey: episodeKey(id ?? 0),
    queryFn: () => getEpisode(id ?? 0),
    enabled: id !== null,
  });

  if (id === null) return <NotFoundPage />;
  if (query.isPending) return <Spinner />;
  if (query.isError) return <ErrorView error={query.error} />;
  const episode = query.data;
  const author = episode.author;

  return (
    <Page title="エピソード詳細画面">
      <OwnerActions episode={episode} />
      <article className="card p-4 sm:p-6">
        <div className="flex items-start gap-3">
          {author ? (
            <Link to={`/user/${author.id}`} aria-label={`${author.name} のプロフィール`}>
              <Avatar src={author.avatar_url} size="lg" />
            </Link>
          ) : (
            <Avatar src={null} size="lg" />
          )}
          <div className="min-w-0 flex-1">
            <h2 className="flex flex-wrap items-center gap-2 text-lg font-bold break-words text-slate-900 sm:text-xl">
              {episode.title}
              {episode.is_public ? null : (
                <span className="rounded-full bg-slate-200 px-2 py-0.5 text-xs font-semibold text-slate-600">
                  非公開
                </span>
              )}
            </h2>
            <p className="mt-3 text-sm break-words whitespace-pre-line text-slate-800 sm:text-base">
              {episode.body}
            </p>
            <p className="mt-4 flex flex-wrap gap-x-4 text-xs text-slate-500 sm:text-sm">
              <span>作成者：{author ? author.name : DELETED_USER}</span>
              <span>{relativeTime(episode.created_at, now)}</span>
              <span>{formatDate(episode.created_at)}</span>
            </p>
          </div>
        </div>
        <div className="mt-4 flex flex-wrap items-center gap-4">
          <LikeButton
            episodeId={episode.id}
            count={episode.like_count}
            liked={episode.liked_by_me}
          />
          {episode.can_share ? (
            <a
              href={shareUrl(episode.title, episode.body)}
              target="_blank"
              rel="noopener noreferrer"
              className="btn bg-black text-white hover:bg-gray-800"
            >
              Xで共有
            </a>
          ) : null}
        </div>
      </article>

      <CommentSection episodeId={episode.id} />
      <Breakdown episode={episode} />
    </Page>
  );
}
