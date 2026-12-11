import { api } from "./client";
import type { Schema } from "./schema";

export type ApiKey = Schema<"ApiKeyOut">;
export type ApiKeyCreated = Schema<"ApiKeyCreated">;
export type ApiEmail = Schema<"EmailOut">;
export type ApiEmailList = Schema<"EmailList">;
export type ApiUsage = Schema<"Usage">;

/** Where customers' apps call the API from. */
export const API_BASE = "https://api.kitomailer.com/v1";

export const emailApi = {
  keys: () => api.get<ApiKey[]>("/api-keys").then((r) => r.data),
  createKey: (b: Schema<"ApiKeyIn">) => api.post<ApiKeyCreated>("/api-keys", b).then((r) => r.data),
  updateKey: (id: string, b: Schema<"ApiKeyPatch">) => api.patch<ApiKey>(`/api-keys/${id}`, b).then((r) => r.data),
  revokeKey: (id: string) => api.delete<ApiKey>(`/api-keys/${id}`).then((r) => r.data),
  emails: (params: { status?: string; q?: string; limit?: number; offset?: number }) =>
    api.get<ApiEmailList>("/api-emails", { params }).then((r) => r.data),
  email: (id: string) => api.get<ApiEmail>(`/api-emails/${id}`).then((r) => r.data),
  usage: () => api.get<ApiUsage>("/api-usage").then((r) => r.data),
};
