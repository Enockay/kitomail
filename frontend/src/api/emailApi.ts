import { api } from "./client";
import type { Schema } from "./schema";

export type ApiKey = Schema<"ApiKeyOut">;
export type ApiKeyCreated = Schema<"ApiKeyCreated">;
export type ApiEmail = Schema<"EmailOut">;
export type ApiEmailList = Schema<"EmailList">;
export type ApiUsage = Schema<"Usage">;
export type ApiEmailDetail = Schema<"EmailDetail">;
export type ApiEvent = Schema<"EventOut">;
export type Suppression = Schema<"SuppressionOut">;
export type Webhook = Schema<"WebhookOut">;
export type WebhookCreated = Schema<"WebhookCreated">;
export type Template = Schema<"TemplateOut">;
export type TemplatePreview = Schema<"TemplatePreview">;

export const WEBHOOK_EVENTS: [string, string][] = [
  ["email.delivered", "Delivered: the recipient's server accepted it"],
  ["email.bounced", "Bounced: the recipient's server refused it"],
  ["email.complained", "Spam report: the recipient marked it as spam"],
  ["email.sent", "Sent: our mail server took it"],
  ["email.failed", "Failed: it could not be sent at all"],
];

/** Where customers' apps call the API from. */
export const API_BASE = "https://api.kitomailer.com/v1";

export const emailApi = {
  keys: () => api.get<ApiKey[]>("/api-keys").then((r) => r.data),
  createKey: (b: Schema<"ApiKeyIn">) => api.post<ApiKeyCreated>("/api-keys", b).then((r) => r.data),
  updateKey: (id: string, b: Schema<"ApiKeyPatch">) => api.patch<ApiKey>(`/api-keys/${id}`, b).then((r) => r.data),
  revokeKey: (id: string) => api.delete<ApiKey>(`/api-keys/${id}`).then((r) => r.data),
  emails: (params: { status?: string; q?: string; limit?: number; offset?: number }) =>
    api.get<ApiEmailList>("/api-emails", { params }).then((r) => r.data),
  email: (id: string) => api.get<ApiEmailDetail>(`/api-emails/${id}`).then((r) => r.data),
  cancelEmail: (id: string) => api.post<ApiEmail>(`/api-emails/${id}/cancel`).then((r) => r.data),
  usage: () => api.get<ApiUsage>("/api-usage").then((r) => r.data),
  suppressions: (params: { q?: string; reason?: string; limit?: number; offset?: number }) =>
    api.get<Schema<"SuppressionList">>("/api-suppressions", { params }).then((r) => r.data),
  suppress: (email: string) => api.post<Suppression>("/api-suppressions", { email }).then((r) => r.data),
  unsuppress: (email: string) => api.delete(`/api-suppressions/${encodeURIComponent(email)}`),
  webhooks: () => api.get<Webhook[]>("/api-webhooks").then((r) => r.data),
  createWebhook: (b: Schema<"WebhookIn">) => api.post<WebhookCreated>("/api-webhooks", b).then((r) => r.data),
  updateWebhook: (id: string, b: Schema<"WebhookPatch">) => api.patch<Webhook>(`/api-webhooks/${id}`, b).then((r) => r.data),
  deleteWebhook: (id: string) => api.delete(`/api-webhooks/${id}`),
  testWebhook: (id: string) => api.post<Schema<"WebhookTest">>(`/api-webhooks/${id}/test`).then((r) => r.data),
  templates: () => api.get<Template[]>("/api-templates").then((r) => r.data),
  createTemplate: (b: Schema<"TemplateIn">) => api.post<Template>("/api-templates", b).then((r) => r.data),
  updateTemplate: (id: string, b: Schema<"TemplatePatch">) => api.patch<Template>(`/api-templates/${id}`, b).then((r) => r.data),
  deleteTemplate: (id: string) => api.delete(`/api-templates/${id}`),
  previewTemplate: (b: Schema<"TemplatePreviewIn">) => api.post<TemplatePreview>("/api-templates/preview", b).then((r) => r.data),
};
