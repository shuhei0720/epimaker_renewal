import { api } from "../../lib/apiClient.ts";
import type { Message, Page } from "../../lib/types.ts";
import type { EpisodeCard, EpisodeDetail, EpisodeFormValues, LikeState } from "./types.ts";

export type ListKind = "public" | "ranking" | "mine" | "commented" | "liked";

const LIST_PATHS: Record<ListKind, string> = {
  public: "/api/episodes",
  ranking: "/api/episodes/ranking",
  mine: "/api/episodes/mine",
  commented: "/api/episodes/commented",
  liked: "/api/episodes/liked",
};

export const EPISODES_KEY = "episodes";

export const listEpisodes = (kind: ListKind, page: number) =>
  api.get<Page<EpisodeCard>>(`${LIST_PATHS[kind]}?page=${page}`);

export const getEpisode = (id: number) => api.get<EpisodeDetail>(`/api/episodes/${id}`);

export const createEpisode = (input: EpisodeFormValues & { is_public: boolean }) =>
  api.post<EpisodeDetail>("/api/episodes", input);

export const updateEpisode = (id: number, input: EpisodeFormValues) =>
  api.patch<EpisodeDetail>(`/api/episodes/${id}`, input);

export const deleteEpisode = (id: number) => api.delete<Message>(`/api/episodes/${id}`);

export const setVisibility = (id: number, isPublic: boolean) =>
  api.put<EpisodeDetail>(`/api/episodes/${id}/visibility`, { is_public: isPublic });

export const setLike = (id: number, liked: boolean) =>
  liked
    ? api.put<LikeState>(`/api/episodes/${id}/like`)
    : api.delete<LikeState>(`/api/episodes/${id}/like`);
