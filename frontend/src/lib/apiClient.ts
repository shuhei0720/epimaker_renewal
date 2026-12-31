// API 呼び出しの唯一の入口。失敗は ApiError にそろえる。

export const GENERIC_ERROR_MESSAGE = "エラーが発生しました。時間をおいて再度お試しください。";

export type ErrorKind =
  | "validation" // 422：入力の誤り
  | "unauthenticated" // 401：未ログイン
  | "unverified" // 403：利用開始前（メール未確認）
  | "forbidden" // 403：権限なし
  | "not_found" // 404
  | "rate_limited" // 429
  | "server" // 5xx・通信不能・想定外の応答
  | "other";

type ErrorBody = {
  message?: unknown;
  code?: unknown;
  errors?: unknown;
  request_id?: unknown;
};

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly fieldErrors: Record<string, string[]>;
  readonly requestId: string | null;

  constructor(status: number, body: ErrorBody | null) {
    // 文言はサーバーが決める（想定外のエラーにはサーバーが固定の文言を返す）。読めなければ規定の文言
    super(typeof body?.message === "string" && body.message ? body.message : GENERIC_ERROR_MESSAGE);
    this.name = "ApiError";
    this.status = status;
    this.code = typeof body?.code === "string" ? body.code : "";
    this.fieldErrors = isFieldErrors(body?.errors) ? body.errors : {};
    this.requestId = typeof body?.request_id === "string" ? body.request_id : null;
  }

  get kind(): ErrorKind {
    if (this.status === 0 || this.status >= 500) return "server";
    if (this.status === 422) return "validation";
    if (this.status === 401) return "unauthenticated";
    if (this.status === 403) return this.code === "email_unverified" ? "unverified" : "forbidden";
    if (this.status === 404) return "not_found";
    if (this.status === 429) return "rate_limited";
    return this.code ? "other" : "server";
  }
}

function isFieldErrors(value: unknown): value is Record<string, string[]> {
  if (typeof value !== "object" || value === null) return false;
  return Object.values(value).every(
    (messages) => Array.isArray(messages) && messages.every((item) => typeof item === "string"),
  );
}

async function readJson(response: Response): Promise<unknown> {
  const type = response.headers.get("content-type") ?? "";
  if (!type.includes("application/json")) return null;
  try {
    return await response.json();
  } catch {
    return null;
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const headers = new Headers({ Accept: "application/json" });
  let payload: BodyInit | undefined;
  if (body instanceof FormData) {
    payload = body; // multipart の境界はブラウザが付ける
  } else if (body !== undefined) {
    headers.set("Content-Type", "application/json");
    payload = JSON.stringify(body);
  }

  let response: Response;
  try {
    response = await fetch(path, { method, headers, body: payload, credentials: "same-origin" });
  } catch {
    throw new ApiError(0, null);
  }
  const data = await readJson(response);
  if (!response.ok) {
    throw new ApiError(response.status, typeof data === "object" ? (data as ErrorBody) : null);
  }
  return (data ?? undefined) as T;
}

export const api = {
  get: <T>(path: string) => request<T>("GET", path),
  post: <T>(path: string, body?: unknown) => request<T>("POST", path, body ?? {}),
  put: <T>(path: string, body?: unknown) => request<T>("PUT", path, body ?? {}),
  patch: <T>(path: string, body?: unknown) => request<T>("PATCH", path, body ?? {}),
  delete: <T>(path: string) => request<T>("DELETE", path),
};
