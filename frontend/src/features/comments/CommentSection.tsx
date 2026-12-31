import { useInfiniteQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { ErrorView } from "../../app/ErrorPages.tsx";
import { describeError } from "../../lib/describeError.ts";
import { useFlash } from "../../lib/flash.tsx";
import { relativeTime } from "../../lib/relativeTime.ts";
import { Avatar } from "../../lib/ui/Avatar.tsx";
import { FormError } from "../../lib/ui/FormError.tsx";
import { FieldErrors } from "../../lib/ui/FormField.tsx";
import { Spinner } from "../../lib/ui/Spinner.tsx";
import { useNow } from "../../lib/useNow.ts";
import { useSubmit } from "../../lib/useSubmit.ts";
import { deleteComment, listComments, postComment } from "./api.ts";
import type { Comment } from "./api.ts";

const DELETED_USER = "削除されたユーザー";

function CommentItem({
  comment,
  now,
  onDelete,
  deleting,
}: {
  comment: Comment;
  now: Date;
  onDelete: () => void;
  deleting: boolean;
}) {
  return (
    <li className="card p-4">
      <p className="text-sm break-words whitespace-pre-line text-slate-800 sm:text-base">
        {comment.body}
      </p>
      <div className="mt-3 flex items-center gap-2 text-xs text-slate-500 sm:text-sm">
        <Avatar src={comment.author?.avatar_url} size="sm" />
        <span className="font-semibold text-slate-700">{comment.author?.name ?? DELETED_USER}</span>
        <span>{relativeTime(comment.created_at, now)}</span>
        {comment.can_delete ? (
          <button
            type="button"
            className="ml-auto text-sm font-semibold text-red-600 hover:underline disabled:opacity-50"
            disabled={deleting}
            onClick={onDelete}
          >
            削除する
          </button>
        ) : null}
      </div>
    </li>
  );
}

// コメントの一覧と入力欄（CM-01・CM-02）。古い順に100件ずつ読み込む
export function CommentSection({ episodeId }: { episodeId: number }) {
  const now = useNow();
  const flash = useFlash();
  const client = useQueryClient();
  const [body, setBody] = useState("");
  // この画面で投稿した分。取り直しが届くまでと、まだ読み込んでいないページにある間だけ表示に使う
  const [added, setAdded] = useState<{ comment: Comment; at: number }[]>([]);
  const [removed, setRemoved] = useState<number[]>([]);

  const query = useInfiniteQuery({
    queryKey: ["comments", episodeId],
    queryFn: ({ pageParam }) => listComments(episodeId, pageParam),
    initialPageParam: 1,
    getNextPageParam: (last) =>
      last.page * last.per_page < last.total ? last.page + 1 : undefined,
  });

  // コメントは取り直す（ほかの画面から戻ったときに、投稿・削除が反映されているように）。
  // 一覧のコメント数は、次に開いたときに取り直す
  const markListsStale = () => {
    void client.invalidateQueries({ queryKey: ["comments", episodeId] });
    void client.invalidateQueries({ queryKey: ["episodes"], refetchType: "none" });
    void client.invalidateQueries({ queryKey: ["users"], refetchType: "none" });
  };

  const post = useSubmit((text: string) => postComment(episodeId, text), {
    fields: ["body"],
    onSuccess: (comment) => {
      setAdded((current) => [...current, { comment, at: Date.now() }]);
      setBody("");
      markListsStale();
    },
  });

  const remove = useMutation({
    mutationFn: (commentId: number) => deleteComment(commentId),
    onSuccess: ({ message }, commentId) => {
      setRemoved((current) => [...current, commentId]);
      markListsStale();
      flash.show(message);
    },
    onError: (error) => flash.show(describeError(error), { kind: "error" }),
  });

  if (query.isPending) return <Spinner label="コメントを読み込み中" />;
  // 続きの取得に失敗しただけなら、読み込み済みのコメントと入力欄は残す
  if (!query.data) return <ErrorView error={query.error} />;

  // 読み込み済みのページと、この画面で投稿した分を、重複なく古い順に並べる
  const loaded = query.data.pages.flatMap((page) => page.items);
  const loadedIds = new Set(loaded.map((comment) => comment.id));
  // すべて読み込み済みで、投稿より後に取り直してあれば、サーバーの一覧が正しい
  // （別のタブや端末で消したコメントを、画面で足した分として出し続けない）
  const stillNeeded = added
    .filter(({ comment }) => !loadedIds.has(comment.id))
    .filter(({ at }) => query.hasNextPage || at >= query.dataUpdatedAt)
    .map(({ comment }) => comment);
  const comments = [...loaded, ...stillNeeded].filter((comment) => !removed.includes(comment.id));

  return (
    <section aria-label="コメント" className="mt-6">
      {comments.length > 0 ? (
        <ul className="space-y-3">
          {comments.map((comment) => (
            <CommentItem
              key={comment.id}
              comment={comment}
              now={now}
              deleting={remove.isPending}
              onDelete={() => remove.mutate(comment.id)}
            />
          ))}
        </ul>
      ) : null}
      {query.hasNextPage ? (
        <div className="mt-3 text-center">
          <button
            type="button"
            className="btn-secondary"
            // 取り直しの途中で続きを読むと、ページの境目のコメントが抜けるので待たせる
            disabled={query.isFetching}
            onClick={() => void query.fetchNextPage()}
          >
            さらに表示
          </button>
          {query.isFetchNextPageError ? (
            <p role="alert" className="mt-2 text-sm font-semibold text-red-700">
              {describeError(query.error)} もう一度お試しください。
            </p>
          ) : null}
        </div>
      ) : null}

      <form
        noValidate
        className="mt-6"
        onSubmit={(event) => {
          event.preventDefault();
          post.submit(body);
        }}
      >
        <FormError message={post.formError} />
        <label htmlFor="comment-body" className="sr-only">
          コメント
        </label>
        <textarea
          id="comment-body"
          rows={4}
          className="field"
          placeholder="コメントを入力してください"
          value={body}
          onChange={(event) => setBody(event.target.value)}
        />
        <FieldErrors errors={post.fieldErrors.body} />
        <button type="submit" className="btn-primary mt-3" disabled={post.isPending}>
          コメントする
        </button>
      </form>
    </section>
  );
}
