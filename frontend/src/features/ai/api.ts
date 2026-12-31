import { api } from "../../lib/apiClient.ts";
import type { FiveWOneH } from "../episodes/types.ts";

// 5W1H1D から本文を生成する。Claude はサーバーが呼ぶ（キーはブラウザに出さない）
export const generateEpisode = (input: FiveWOneH) =>
  api.post<{ body: string }>("/api/ai/episode", input);
