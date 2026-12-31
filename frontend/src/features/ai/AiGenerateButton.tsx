import { useMutation } from "@tanstack/react-query";
import { useRef } from "react";
import { ApiError } from "../../lib/apiClient.ts";
import type { FiveWOneH } from "../episodes/types.ts";
import { generateEpisode } from "./api.ts";

const DONE = "AI生成が完了しました。エピソード欄をご確認ください。";
const FAILED = "エピソードの生成中にエラーが発生しました。";

// 上限・入力エラーなど、利用者が内容を知るべき失敗はサーバーの文言を出す。それ以外は規定の文言（AI-03）
function failureText(error: unknown): string {
  if (error instanceof ApiError && ["rate_limited", "validation"].includes(error.kind)) {
    const details = Object.values(error.fieldErrors).flat();
    return details.length > 0 ? details.join(" ") : error.message;
  }
  return FAILED;
}

type Props = {
  input: FiveWOneH;
  onGenerated: (body: string) => void;
  // 生成を待っているかどうかを呼び出し側へ伝える（待つ間は投稿を止めるため）
  onPendingChange: (pending: boolean) => void;
  // 保存中など、いまは生成を始めてはいけないとき
  disabled: boolean;
};

// 「AIで生成」ボタン（AI-01〜04）。実行中は「生成中...」にして押せなくする
export function AiGenerateButton({ input, onGenerated, onPendingChange, disabled }: Props) {
  const inFlight = useRef(false);
  const mutation = useMutation({
    mutationFn: generateEpisode,
    onMutate: () => onPendingChange(true),
    onSuccess: ({ body }) => onGenerated(body),
    onSettled: () => {
      inFlight.current = false;
      onPendingChange(false);
    },
  });

  return (
    <div className="card border-brand-100 bg-brand-50 p-4">
      <div className="flex flex-wrap items-center gap-3">
        <button
          type="button"
          className="btn-accent"
          disabled={mutation.isPending || disabled}
          onClick={() => {
            if (inFlight.current) return;
            inFlight.current = true;
            mutation.mutate(input);
          }}
        >
          {mutation.isPending ? "生成中..." : "AIで生成"}
        </button>
        <span className="text-base font-medium text-slate-700 sm:text-lg">
          🌟 5W1H1Dの入力を反映して、 AI生成できます🌟
        </span>
      </div>
      {mutation.isSuccess ? (
        <p role="status" className="mt-3 text-sm font-semibold text-emerald-700">
          {DONE}
        </p>
      ) : null}
      {mutation.isError ? (
        <p role="alert" className="mt-3 text-sm font-semibold text-red-700">
          {failureText(mutation.error)}
        </p>
      ) : null}
    </div>
  );
}
