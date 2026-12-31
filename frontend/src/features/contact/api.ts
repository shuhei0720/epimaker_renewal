import { api } from "../../lib/apiClient.ts";

export type ContactInput = { title: string; body: string; email: string };

export const sendContact = (input: ContactInput) =>
  api.post<{ message: string; mail_sent: boolean }>("/api/contact", input);
