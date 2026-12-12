import { api } from "./client";
import type { Schema } from "./schema";

export type Mailbox = Schema<"MailboxOut">;
export type MailboxCreated = Schema<"MailboxCreated">;
export type SetupInfo = Schema<"SetupOut">;
export type SetupLink = Schema<"LinkOut">;
export type Sending = Schema<"SendingOut">;

export const mailboxesApi = {
  list: (params: { domain_id?: string; q?: string; include_deleted?: boolean } = {}) =>
    api.get<Mailbox[]>("/mailboxes", { params }).then((r) => r.data),
  get: (id: string) => api.get<Mailbox>(`/mailboxes/${id}`).then((r) => r.data),
  create: (b: Schema<"MailboxIn">) => api.post<MailboxCreated>("/mailboxes", b).then((r) => r.data),
  update: (id: string, b: Schema<"MailboxPatch">) => api.patch<Mailbox>(`/mailboxes/${id}`, b).then((r) => r.data),
  setPassword: (id: string, password: string | null) =>
    api.post<Schema<"PasswordOut">>(`/mailboxes/${id}/password`, { password }).then((r) => r.data),
  remove: (id: string) => api.delete<Mailbox>(`/mailboxes/${id}`).then((r) => r.data),
  restore: (id: string) => api.post<Mailbox>(`/mailboxes/${id}/restore`).then((r) => r.data),
  sending: (id: string) => api.get<Sending>(`/mailboxes/${id}/sending`).then((r) => r.data),
  resumeSending: (id: string) => api.post<Sending>(`/mailboxes/${id}/sending/resume`).then((r) => r.data),
  setup: (id: string) => api.get<SetupInfo>(`/mailboxes/${id}/setup`).then((r) => r.data),
  links: (id: string) => api.get<SetupLink[]>(`/mailboxes/${id}/setup-links`).then((r) => r.data),
  createLink: (id: string, b: Schema<"LinkIn">) =>
    api.post<Schema<"LinkCreated">>(`/mailboxes/${id}/setup-links`, b).then((r) => r.data),
  revokeLink: (linkId: string) => api.delete(`/setup-links/${linkId}`),
};

export const publicSetupApi = {
  get: (token: string) => api.get<SetupInfo>(`/setup/${token}`).then((r) => r.data),
  profileUrl: (token: string) => `/api/v1/setup/${token}/ios.mobileconfig`,
};

export type InboxFolder = Schema<"InboxFolder">;
export type InboxItem = Schema<"InboxItem">;
export type InboxPage = Schema<"InboxPage">;
export type InboxMessage = Schema<"InboxMessage">;

/** Reading a mailbox from the dashboard (owners and admins). Nothing here marks mail as read or changes it. */
export const inboxApi = {
  folders: (id: string) => api.get<InboxFolder[]>(`/mailboxes/${id}/inbox/folders`).then((r) => r.data),
  messages: (id: string, params: { folder: string; page: number; q?: string }) =>
    api.get<InboxPage>(`/mailboxes/${id}/inbox/messages`, { params: { ...params, size: 50 } }).then((r) => r.data),
  message: (id: string, uid: number, folder: string) =>
    api.get<InboxMessage>(`/mailboxes/${id}/inbox/messages/${uid}`, { params: { folder } }).then((r) => r.data),
  attachmentUrl: (id: string, uid: number, index: number, folder: string) =>
    `/api/v1/mailboxes/${id}/inbox/messages/${uid}/attachments/${index}?folder=${encodeURIComponent(folder)}`,
};
