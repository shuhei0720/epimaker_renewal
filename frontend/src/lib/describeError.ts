import { ApiError, GENERIC_ERROR_MESSAGE } from "./apiClient.ts";

// 操作（保存・削除など）の失敗を、その場に出す文言にする
export function describeError(error: unknown): string {
  if (!(error instanceof ApiError)) return GENERIC_ERROR_MESSAGE;
  if (error.kind === "server" && error.requestId) {
    return `${error.message}（お問い合わせ番号：${error.requestId}）`;
  }
  return error.message;
}
