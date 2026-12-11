import { api } from "./client";
import type { Schema } from "./schema";

export type Domain = Schema<"DomainOut">;
export type DnsRecord = Schema<"RecordOut">;
export type Plan = Schema<"PlanOut">;
export type Connection = Schema<"ConnectionOut">;
export type DnsProviderInfo = Schema<"ProviderOut">;
export type Detected = Schema<"DetectOut">;

export const domainsApi = {
  list: () => api.get<Domain[]>("/domains").then((r) => r.data),
  get: (id: string) => api.get<Domain>(`/domains/${id}`).then((r) => r.data),
  add: (b: Schema<"DomainIn">) => api.post<Domain>("/domains", b).then((r) => r.data),
  retry: (id: string) => api.post<Domain>(`/domains/${id}/retry`).then((r) => r.data),
  records: (id: string) => api.get<DnsRecord[]>(`/domains/${id}/dns`).then((r) => r.data),
  latestPlan: (id: string) => api.get<Plan | null>(`/domains/${id}/dns/plans/latest`).then((r) => r.data),
  buildPlan: (id: string) => api.post(`/domains/${id}/dns/plan`),
  approvePlan: (id: string, planId: string, confirm_destructive: boolean) =>
    api.post<Plan>(`/domains/${id}/dns/plans/${planId}/approve`, { confirm_destructive }).then((r) => r.data),
  checkNow: (id: string) => api.post(`/domains/${id}/dns/check`),
};

export const providersApi = {
  list: () => api.get<DnsProviderInfo[]>("/dns-providers").then((r) => r.data),
  detect: (domain: string) => api.get<Detected>("/dns-providers/detect", { params: { domain } }).then((r) => r.data),
};

export const connectionsApi = {
  list: () => api.get<Connection[]>("/dns-connections").then((r) => r.data),
  create: (b: Schema<"ConnectionIn">) => api.post<Connection>("/dns-connections", b).then((r) => r.data),
  test: (id: string, domain: string) =>
    api.post<Connection>(`/dns-connections/${id}/test`, { domain }).then((r) => r.data),
  remove: (id: string) => api.delete(`/dns-connections/${id}`),
};
