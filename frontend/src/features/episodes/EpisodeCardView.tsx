import { useState } from "react";
import { Link } from "react-router";
import { relativeTime } from "../../lib/relativeTime.ts";
import { formatDate } from "../../lib/dates.ts";
import { Avatar } from "../../lib/ui/Avatar.tsx";
import { badgeImage } from "../users/badge.ts";
import { excerpt } from "./excerpt.ts";
import { LikeButton } from "./LikeButton.tsx";
import { medalFor } from "./medal.ts";
import type { EpisodeCard } from "./types.ts";

export const DELETED_USER = "削除されたユーザー";

// 非公開の投稿に付ける印（一覧と詳細で共通）
export function PrivateChip() {
  return (
    <span className="rounded-full bg-slate-200 px-2 py-0.5 text-xs font-semibold text-slate-600">
      非公開
    </span>
  );
}

function TitleLine({ episode }: { episode: EpisodeCard }) {
  return (
    <h2 className="flex flex-wrap items-center gap-2 text-base font-bold text-slate-900 sm:text-lg">
      <span>
        タイトル：
        <Link to={`/episode/show/${episode.id}`} className="link">
          {episode.title}
        </Link>
      </span>
      {episode.is_public ? null : <PrivateChip />}
    </h2>
  );
}

// 一覧のカード（EP-06）。本文は表示幅450で省略し、「続きを読む」で全文を出す
export function EpisodeCardView({ episode, now }: { episode: EpisodeCard; now: Date }) {
  const [expanded, setExpanded] = useState(false);
  const short = excerpt(episode.body);
  const author = episode.author;
  const medal = medalFor(episode.rank);

  return (
    <article className="card p-4 sm:p-6">
      {episode.rank ? (
        <p className="mb-3 text-lg font-bold text-slate-900">
          {medal ? <span aria-hidden="true">{medal}</span> : null}
          {episode.rank}位
        </p>
      ) : null}
      <div className="flex items-center gap-3">
        {author ? (
          <Link to={`/user/${author.id}`} aria-label={`${author.name} のプロフィール`}>
            <Avatar src={author.avatar_url} />
          </Link>
        ) : (
          <Avatar src={null} />
        )}
        <div className="min-w-0">
          <p className="flex items-center gap-1 text-sm font-semibold text-slate-800">
            <span className="truncate">作成者：{author ? author.name : DELETED_USER}</span>
            {author ? (
              <img src={badgeImage(author.badge_level)} alt={`レベルバッジ ${author.badge_level}`} className="h-[30px] w-[30px]" />
            ) : null}
          </p>
          <p className="text-xs text-slate-500">{relativeTime(episode.created_at, now)}</p>
        </div>
      </div>

      <div className="mt-4">
        <TitleLine episode={episode} />
        <p className="mt-2 text-sm break-words whitespace-pre-line text-slate-700 sm:text-base">
          {expanded ? episode.body : short.text}
        </p>
        {short.truncated && !expanded ? (
          <button type="button" className="link mt-1 text-sm" onClick={() => setExpanded(true)}>
            続きを読む
          </button>
        ) : null}
      </div>

      <div className="mt-4 flex items-center gap-4">
        <LikeButton episodeId={episode.id} count={episode.like_count} liked={episode.liked_by_me} />
        {episode.comment_count > 0 ? (
          <span className="text-sm text-slate-600">コメント {episode.comment_count}件</span>
        ) : null}
      </div>
    </article>
  );
}

// 自分の一覧3画面の1件（EP-13〜15）。全文と日付を出し、詳細へのボタンを置く
export function EpisodeFullItem({ episode, now }: { episode: EpisodeCard; now: Date }) {
  const author = episode.author;
  return (
    <article className="card p-4 sm:p-6">
      <div className="flex items-start gap-3">
        <Avatar src={author?.avatar_url} />
        <div className="min-w-0 flex-1">
          <TitleLine episode={episode} />
          <p className="mt-2 text-sm break-words whitespace-pre-line text-slate-700 sm:text-base">
            {episode.body}
          </p>
          <p className="mt-3 flex flex-wrap gap-x-4 text-xs text-slate-500 sm:text-sm">
            <span>作成者：{author ? author.name : DELETED_USER}</span>
            <span>{relativeTime(episode.created_at, now)}</span>
            <span>{formatDate(episode.created_at)}</span>
          </p>
        </div>
      </div>
      <div className="mt-4 flex flex-wrap items-center gap-4">
        <LikeButton episodeId={episode.id} count={episode.like_count} liked={episode.liked_by_me} />
        <span className="text-sm text-slate-600">
          {episode.comment_count > 0
            ? `返信 ${episode.comment_count}件`
            : "コメントはまだありません。"}
        </span>
        <Link to={`/episode/show/${episode.id}`} className="btn-secondary ml-auto">
          コメントする
        </Link>
      </div>
    </article>
  );
}
