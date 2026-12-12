import { api } from "./client";
import type { Schema } from "./schema";

export type SupportIn = Schema<"SupportIn">;
export type SupportOut = Schema<"SupportOut">;
export type AdminSupport = Schema<"AdminSupport">;

export const SUPPORT_EMAIL = "support@kitomailer.com";

export const TOPICS: [SupportIn["topic"] & string, string][] = [
  ["billing", "Billing and payments"], ["domains", "Domains and DNS"], ["mailboxes", "Mailboxes and phones"],
  ["sending", "Sending and receiving mail"], ["email_api", "Email API"], ["account", "My account"], ["other", "Something else"],
];

export const supportApi = {
  send: (body: SupportIn) => api.post<SupportOut>("/support/requests", body).then((r) => r.data),
  adminList: (params: { status?: string; kind?: string }) =>
    api.get<Schema<"AdminSupportList">>("/admin/support", { params }).then((r) => r.data),
  close: (id: string) => api.post(`/admin/support/${id}/close`),
  reopen: (id: string) => api.post(`/admin/support/${id}/reopen`),
};
