import { api } from "./client";
import type { Schema } from "./schema";

export type Alias = Schema<"AliasOut">;

export const aliasesApi = {
  list: (params: { domain_id?: string; q?: string } = {}) => api.get<Alias[]>("/aliases", { params }).then((r) => r.data),
  create: (b: Schema<"AliasIn">) => api.post<Alias>("/aliases", b).then((r) => r.data),
  update: (id: string, b: Schema<"AliasPatch">) => api.patch<Alias>(`/aliases/${id}`, b).then((r) => r.data),
  retry: (id: string) => api.post<Alias>(`/aliases/${id}/retry`).then((r) => r.data),
  remove: (id: string) => api.delete(`/aliases/${id}`),
};
