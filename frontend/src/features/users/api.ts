import { api } from "../../lib/apiClient.ts";
import type { Account, Page } from "../../lib/types.ts";
import type { EpisodeCard } from "../episodes/types.ts";

export type UserPage = {
  id: number;
  name: string;
  avatar_url: string | null;
  bio: string | null;
  level: number;
  current_xp: number;
  next_level_xp: number;
  badge_level: number;
  is_me: boolean;
};

export type UserTab = "posts" | "liked" | "commented";

const TAB_PATHS: Record<UserTab, string> = {
  posts: "episodes",
  liked: "liked-episodes",
  commented: "commented-episodes",
};

export type ProfileInput = {
  name: string;
  email: string;
  bio: string;
  current_password: string;
  avatar: File | null;
};

export type ProfileResult = { user: Account; email_changed: boolean; notice_sent: boolean };

export const USERS_KEY = "users";

export const getUserPage = (id: number) => api.get<UserPage>(`/api/users/${id}`);

export const listUserEpisodes = (id: number, tab: UserTab, page: number) =>
  api.get<Page<EpisodeCard>>(`/api/users/${id}/${TAB_PATHS[tab]}?page=${page}`);

// 名前・メールアドレス・自己紹介・画像をまとめて送る（画像は選んだときだけ）
export function profileForm(input: Omit<ProfileInput, "current_password"> & { current_password?: string }) {
  const form = new FormData();
  form.append("name", input.name);
  if (input.email) form.append("email", input.email);
  form.append("bio", input.bio);
  if (input.current_password) form.append("current_password", input.current_password);
  if (input.avatar) form.append("avatar", input.avatar);
  return form;
}

export const updateProfile = (input: ProfileInput) =>
  api.patch<ProfileResult>("/api/profile", profileForm(input));
