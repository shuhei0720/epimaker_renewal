import { api } from "../../lib/apiClient.ts";
import type { Message, Page } from "../../lib/types.ts";

export type Comment = {
  id: number;
  body: string;
  created_at: string;
  author: { id: number; name: string; avatar_url: string | null } | null;
  can_delete: boolean;
};

export const COMMENTS_KEY = "comments";

export const listComments = (episodeId: number, page: number) =>
  api.get<Page<Comment>>(`/api/episodes/${episodeId}/comments?page=${page}`);

export const postComment = (episodeId: number, body: string) =>
  api.post<Comment>(`/api/episodes/${episodeId}/comments`, { body });

export const deleteComment = (commentId: number) =>
  api.delete<Message>(`/api/comments/${commentId}`);
