import { api } from "../../lib/apiClient.ts";
import type { Message, Page } from "../../lib/types.ts";
import { profileForm } from "../users/api.ts";

export type AdminUserRow = {
  id: number;
  name: string;
  email: string | null;
  avatar_url: string | null;
};

export type Role = { id: number; name: string; assigned: boolean };

export type AdminUser = AdminUserRow & {
  bio: string | null;
  can_change_email: boolean;
  roles: Role[];
};

export type AdminUserInput = { name: string; email: string; bio: string; avatar: File | null };

export const ADMIN_USERS_KEY = "admin-users";

export const listUsers = (page: number) =>
  api.get<Page<AdminUserRow>>(`/api/admin/users?page=${page}`);

export const getUser = (id: number) => api.get<AdminUser>(`/api/admin/users/${id}`);

export const updateUser = (id: number, input: AdminUserInput) =>
  api.patch<{ user: AdminUser }>(`/api/admin/users/${id}`, profileForm(input));

export const deleteUser = (id: number) => api.delete<Message>(`/api/admin/users/${id}`);

export const setRole = (userId: number, roleId: number, assigned: boolean) =>
  assigned
    ? api.put<AdminUser>(`/api/admin/users/${userId}/roles/${roleId}`)
    : api.delete<AdminUser>(`/api/admin/users/${userId}/roles/${roleId}`);
