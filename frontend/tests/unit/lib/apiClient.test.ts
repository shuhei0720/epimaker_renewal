import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, api } from "../../../src/lib/apiClient.ts";

function respondWith(status: number, body: unknown, contentType = "application/json"): void {
  const text = typeof body === "string" ? body : JSON.stringify(body);
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response(text, { status, headers: { "content-type": contentType } })),
  );
}

async function failure(promise: Promise<unknown>): Promise<ApiError> {
  try {
    await promise;
  } catch (error) {
    if (error instanceof ApiError) return error;
    throw error;
  }
  throw new Error("失敗するはずの呼び出しが成功した");
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("APIクライアント", () => {
  it("成功した応答の本体を返す", async () => {
    respondWith(200, { items: [1, 2] });
    await expect(api.get("/api/episodes")).resolves.toEqual({ items: [1, 2] });
  });

  it("JSONの本体と同一サイトのCookieを付けて送る", async () => {
    respondWith(201, { id: 1 });
    await api.post("/api/episodes", { title: "題名" });
    const [url, init] = vi.mocked(fetch).mock.calls[0]!;
    expect(url).toBe("/api/episodes");
    expect(init?.method).toBe("POST");
    expect(init?.credentials).toBe("same-origin");
    expect(init?.body).toBe('{"title":"題名"}');
    expect(new Headers(init?.headers).get("content-type")).toBe("application/json");
  });

  it("フォームデータは形式の指定をブラウザに任せて送る", async () => {
    respondWith(200, {});
    const form = new FormData();
    form.append("name", "太郎");
    await api.patch("/api/profile", form);
    const init = vi.mocked(fetch).mock.calls[0]![1];
    expect(init?.body).toBe(form);
    expect(new Headers(init?.headers).has("content-type")).toBe(false);
  });

  it("422 は欄ごとのエラーを取り出す", async () => {
    respondWith(422, {
      message: "タイトルは必ず指定してください。",
      code: "validation_error",
      errors: { title: ["タイトルは必ず指定してください。"] },
    });
    const error = await failure(api.post("/api/episodes", {}));
    expect(error.kind).toBe("validation");
    expect(error.fieldErrors.title).toEqual(["タイトルは必ず指定してください。"]);
    expect(error.message).toBe("タイトルは必ず指定してください。");
  });

  it("401・利用開始前の403・権限なしの403・404・429 を区別する", async () => {
    const cases: [number, string, string][] = [
      [401, "unauthenticated", "unauthenticated"],
      [403, "email_unverified", "unverified"],
      [403, "forbidden", "forbidden"],
      [404, "not_found", "not_found"],
      [429, "rate_limited", "rate_limited"],
    ];
    for (const [status, code, kind] of cases) {
      respondWith(status, { message: "文言", code });
      const error = await failure(api.get("/api/x"));
      expect([error.status, error.kind]).toEqual([status, kind]);
    }
  });

  it("5xx はお問い合わせ番号つきのサーバーエラーにする", async () => {
    respondWith(500, {
      message: "エラーが発生しました。時間をおいて再度お試しください。",
      code: "internal_error",
      request_id: "req-123",
    });
    const error = await failure(api.get("/api/x"));
    expect(error.kind).toBe("server");
    expect(error.requestId).toBe("req-123");
  });

  it("5xx でもサーバーが文言を返していればそれを使う（AI生成の失敗など）", async () => {
    respondWith(502, { message: "エピソードの生成中にエラーが発生しました。", code: "ai_failed" });
    const error = await failure(api.post("/api/ai/episode", {}));
    expect(error.kind).toBe("server");
    expect(error.code).toBe("ai_failed");
    expect(error.message).toBe("エピソードの生成中にエラーが発生しました。");
  });

  it("JSONでない応答やつながらない場合もサーバーエラーとして扱い、規定の文言にする", async () => {
    respondWith(502, "<html>Bad Gateway</html>", "text/html");
    const broken = await failure(api.get("/api/x"));
    expect(broken.kind).toBe("server");
    expect(broken.message).toBe("エラーが発生しました。時間をおいて再度お試しください。");

    vi.stubGlobal("fetch", vi.fn(async () => Promise.reject(new TypeError("Failed to fetch"))));
    const offline = await failure(api.get("/api/x"));
    expect(offline.kind).toBe("server");
    expect(offline.status).toBe(0);
  });

  it("本体のない成功応答は undefined を返す", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(null, { status: 204 })));
    await expect(api.delete("/api/x")).resolves.toBeUndefined();
  });
});
