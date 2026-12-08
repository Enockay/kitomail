import { useQuery } from "@tanstack/react-query";
import { api } from "./client";
import type { Schema } from "./schema";

export type Usage = Schema<"UsageOut">;
export type AuditEntry = Schema<"AuditOut">;

export const accountApi = {
  usage: () => api.get<Usage>("/usage").then((r) => r.data),
  audit: (limit = 20) => api.get<AuditEntry[]>("/audit", { params: { limit } }).then((r) => r.data),
};

export function useUsage() {
  return useQuery({ queryKey: ["usage"], queryFn: accountApi.usage, staleTime: 30_000 });
}

export function formatMb(mb: number): string {
  if (mb >= 1024) {
    const gb = mb / 1024;
    return `${gb >= 10 ? Math.round(gb) : gb.toFixed(1).replace(/\.0$/, "")} GB`;
  }
  return `${mb} MB`;
}
