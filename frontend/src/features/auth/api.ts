import { api } from "../../lib/apiClient.ts";
import type { Account, Message } from "../../lib/types.ts";

type SessionOut = { user: Account };

export type LoginInput = { email: string; password: string; remember: boolean };
export type RegisterInput = {
  name: string;
  email: string;
  password: string;
  password_confirmation: string;
  avatar: File | null;
};
export type ResetPasswordInput = {
  token: string;
  email: string;
  password: string;
  password_confirmation: string;
};
export type UpdatePasswordInput = {
  current_password: string;
  password: string;
  password_confirmation: string;
};

export const login = (input: LoginInput) => api.post<SessionOut>("/api/auth/login", input);

export const logout = () => api.post("/api/auth/logout");

export function register(input: RegisterInput) {
  const form = new FormData();
  form.append("name", input.name);
  form.append("email", input.email);
  form.append("password", input.password);
  form.append("password_confirmation", input.password_confirmation);
  if (input.avatar) form.append("avatar", input.avatar);
  return api.post<SessionOut & { mail_sent: boolean }>("/api/auth/register", form);
}

export const resendVerification = () =>
  api.post<Message & { already_verified: boolean }>("/api/auth/verification-notification");
export const verifyEmail = (token: string) =>
  api.post<SessionOut>("/api/auth/verify-email", { token });
export const forgotPassword = (email: string) =>
  api.post<Message>("/api/auth/forgot-password", { email });
export const resetPassword = (input: ResetPasswordInput) =>
  api.post<Message>("/api/auth/reset-password", input);
export const updatePassword = (input: UpdatePasswordInput) =>
  api.put<Message>("/api/auth/password", input);
