import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { describeError } from "../../lib/describeError.ts";
import { useFlash } from "../../lib/flash.tsx";
import { USERS_KEY } from "../users/api.ts";
import { EPISODES_KEY, setLike } from "./api.ts";
import type { LikeState } from "./types.ts";

type Props = { episodeId: number; count: number; liked: boolean };

// いいねの付け外し（LIKE-01）。押した結果はサーバーの応答で表示を更新する
export function LikeButton({ episodeId, count, liked }: Props) {
  const client = useQueryClient();
  const flash = useFlash();
  const [latest, setLatest] = useState<LikeState | null>(null);
  const shown = latest ?? { like_count: count, liked_by_me: liked };

  const mutation = useMutation({
    mutationFn: (next: boolean) => setLike(episodeId, next),
    onSuccess: (state) => {
      setLatest(state);
      // 一覧やランキングは、次に開いたときに取り直す
      void client.invalidateQueries({ queryKey: [EPISODES_KEY], refetchType: "none" });
      void client.invalidateQueries({ queryKey: [USERS_KEY], refetchType: "none" });
    },
    // 非公開・削除と入れ違いになった場合や、サーバーの不調を知らせる（CM0-05・CM0-06）
    onError: (error) => flash.show(describeError(error), { kind: "error" }),
  });

  return (
    <span className="inline-flex items-center gap-1.5">
      <button
        type="button"
        aria-pressed={shown.liked_by_me}
        aria-label={shown.liked_by_me ? "いいねを取り消す" : "いいねする"}
        disabled={mutation.isPending}
        onClick={() => mutation.mutate(!shown.liked_by_me)}
        className="rounded-full p-1 transition hover:bg-slate-100 disabled:opacity-60"
      >
        <img
          src={shown.liked_by_me ? "/img/nicebutton.png" : "/img/unnicebutton.png"}
          alt=""
          className="h-7 w-7"
        />
      </button>
      <span className="text-sm font-semibold text-slate-700" aria-label="いいねの数">
        {shown.like_count}
      </span>
    </span>
  );
}
