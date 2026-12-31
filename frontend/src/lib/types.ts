// API の応答の形（backend の schemas と対応する）。

export type Account = {
  id: number;
  name: string;
  email: string | null;
  avatar_url: string | null;
  bio: string | null;
  is_admin: boolean;
  is_activated: boolean;
  email_verified: boolean;
  has_password: boolean;
  can_change_email: boolean;
};

export type Session = { user: Account | null };

export type Message = { message: string };

export type Page<T> = {
  items: T[];
  page: number;
  per_page: number;
  total: number;
};
