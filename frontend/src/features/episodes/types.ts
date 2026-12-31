import type { Kishotenketsu } from "./kishotenketsu.ts";

export type Author = {
  id: number;
  name: string;
  avatar_url: string | null;
  badge_level: number;
};

export type EpisodeCard = {
  id: number;
  title: string;
  body: string;
  is_public: boolean;
  created_at: string;
  author: Author | null; // 削除された会員なら null
  like_count: number;
  liked_by_me: boolean;
  comment_count: number;
  rank: number | null;
};

export type FiveWOneH = {
  when_text: string;
  where_text: string;
  who_text: string;
  what_text: string;
  do_text: string;
  why_text: string;
  how_text: string;
};

// 入力フォームの値（空欄は空文字で持ち、サーバーが未入力として扱う）
export type EpisodeFormValues = FiveWOneH &
  Kishotenketsu & {
    title: string;
    point: string;
    body: string;
  };

type Nullable<T> = { [K in keyof T]: T[K] | null };

export type EpisodeDetail = EpisodeCard &
  Nullable<FiveWOneH> &
  Nullable<Kishotenketsu> & {
    point: string | null;
    can_edit: boolean;
    can_delete: boolean;
    can_toggle_visibility: boolean;
    can_share: boolean;
  };

export type LikeState = { like_count: number; liked_by_me: boolean };
