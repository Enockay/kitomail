import { api } from "./client";
import type { Schema } from "./schema";

export type AdminOverview = Schema<"AdminOverview">;
export type AdminAccountRow = Schema<"AdminAccountRow">;
export type AdminAccountDetail = Schema<"AdminAccountDetail">;
export type AdminPayment = Schema<"AdminPayment">;
export type AdminPlan = Schema<"AdminPlan">;
export type PlansOut = Schema<"PlansOut">;
export type PausedMailbox = Schema<"PausedMailbox">;
export type AdminActivity = Schema<"AdminActivity">;
export type AddTimeIn = Schema<"AddTimeIn">;
export type PlanPatch = Schema<"PlanPatch">;
export type PublicPlans = Schema<"PublicPlans">;

const d = <T,>(p: Promise<{ data: T }>) => p.then((r) => r.data);

export const adminApi = {
  overview: () => d(api.get<AdminOverview>("/admin/overview")),
  accounts: (params: { q?: string; status?: string; limit?: number; offset?: number }) =>
    d(api.get<Schema<"AdminAccountList">>("/admin/accounts", { params })),
  account: (id: string) => d(api.get<AdminAccountDetail>(`/admin/accounts/${id}`)),
  addTime: (id: string, body: AddTimeIn) => d(api.post<AdminAccountDetail>(`/admin/accounts/${id}/add-time`, body)),
  changePlan: (id: string, plan_code: string) =>
    d(api.post<AdminAccountDetail>(`/admin/accounts/${id}/plan`, { plan_code })),
  suspend: (id: string, reason: string) => d(api.post<AdminAccountDetail>(`/admin/accounts/${id}/suspend`, { reason })),
  restore: (id: string) => d(api.post<AdminAccountDetail>(`/admin/accounts/${id}/restore`)),
  plans: () => d(api.get<PlansOut>("/admin/plans")),
  updatePlan: (code: string, patch: PlanPatch) => d(api.patch<PlansOut>(`/admin/plans/${code}`, patch)),
  showPrices: (show_prices: boolean) => d(api.put<PlansOut>("/admin/settings/show-prices", { show_prices })),
  payments: (status?: string) => d(api.get<AdminPayment[]>("/admin/payments", { params: { status: status || undefined } })),
  recheck: (reference: string) => api.post(`/admin/payments/${reference}/check`),
  paused: () => d(api.get<PausedMailbox[]>("/admin/sending/paused")),
  resume: (mailboxId: string) => api.post(`/admin/sending/${mailboxId}/resume`),
  activity: () => d(api.get<AdminActivity[]>("/admin/activity")),
};

export const publicApi = {
  plans: () => d(api.get<PublicPlans>("/plans")),
};

export const ACCOUNT_STATUS: Record<string, { label: string; tone: string }> = {
  trial: { label: "Trial", tone: "bg-primary-soft text-primary-ink" },
  active: { label: "Active", tone: "bg-ok-soft text-ok" },
  past_due: { label: "Ended", tone: "bg-warn-soft text-warn" },
  suspended: { label: "Suspended", tone: "bg-danger-soft text-danger" },
  restricted: { label: "Restricted", tone: "bg-danger-soft text-danger" },
  closed: { label: "Closed", tone: "bg-neutral-soft text-neutral" },
};

export const PAYMENT_STATUS: Record<string, string> = {
  success: "bg-ok-soft text-ok", pending: "bg-warn-soft text-warn",
  failed: "bg-danger-soft text-danger", abandoned: "bg-neutral-soft text-neutral",
};

export const MANUAL_CHANNEL: Record<string, string> = {
  bank: "Bank transfer", cash: "Cash", mpesa_direct: "M-Pesa (direct)", complimentary: "Free of charge",
};

export function methodLabel(p: { provider: string; channel: string | null }): string {
  if (p.provider === "manual") return MANUAL_CHANNEL[p.channel ?? ""] ?? "By hand";
  return p.channel === "mobile_money" ? "Mobile money" : p.channel === "card" ? "Card" : p.channel ?? "Paystack";
}
