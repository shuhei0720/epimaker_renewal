import { QueryClient } from "@tanstack/react-query";
import { ApiError } from "./apiClient.ts";

// 入力の誤りや権限の拒否は、やり直しても結果が変わらないので再試行しない
function shouldRetry(failureCount: number, error: unknown): boolean {
  if (error instanceof ApiError && error.kind !== "server") return false;
  return failureCount < 1;
}

export const queryClient = new QueryClient({
  defaultOptions: {
    // networkMode: 圏外のときも送って失敗させる（既定では電波が戻るまで黙って保留され、
    // 押したボタンが「実行中」のまま止まり、電波が戻ると断りなく送信されてしまう）
    queries: {
      retry: shouldRetry,
      refetchOnWindowFocus: false,
      staleTime: 10_000,
      networkMode: "always",
    },
    mutations: { retry: false, networkMode: "always" },
  },
});
