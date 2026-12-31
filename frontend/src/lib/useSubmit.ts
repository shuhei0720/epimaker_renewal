import { useMutation } from "@tanstack/react-query";
import { useRef } from "react";
import { ApiError } from "./apiClient.ts";
import { describeError } from "./describeError.ts";

type Result<TInput> = {
  submit: (input: TInput) => void;
  isPending: boolean;
  fieldErrors: Record<string, string[]>;
  formError: string | null;
  reset: () => void;
};

// フォーム送信の共通処理。入力エラーは欄ごとに、それ以外の失敗は1つの文言にして返す。
// fields に無い欄のエラー（画面に出していない値の検証など）も formError に含める
export function useSubmit<TInput, TOutput>(
  send: (input: TInput) => Promise<TOutput>,
  options: { fields: readonly string[]; onSuccess?: (output: TOutput, input: TInput) => void },
): Result<TInput> {
  const inFlight = useRef(false);
  const mutation = useMutation({
    mutationFn: send,
    onSuccess: options.onSuccess,
    onSettled: () => {
      inFlight.current = false;
    },
  });
  const error = mutation.error;

  let fieldErrors: Record<string, string[]> = {};
  let formError: string | null = null;
  if (error instanceof ApiError && error.kind === "validation") {
    fieldErrors = error.fieldErrors;
    const hidden = Object.entries(error.fieldErrors)
      .filter(([field]) => !options.fields.includes(field))
      .flatMap(([, messages]) => messages);
    if (hidden.length > 0) formError = hidden.join(" ");
    else if (Object.keys(error.fieldErrors).length === 0) formError = error.message;
  } else if (error) {
    formError = describeError(error);
  }

  return {
    submit: (input) => {
      // 連打しても1回だけ送る（再描画を待たずに判定するため ref で持つ）
      if (inFlight.current) return;
      inFlight.current = true;
      mutation.mutate(input);
    },
    isPending: mutation.isPending,
    fieldErrors,
    formError,
    reset: mutation.reset,
  };
}
