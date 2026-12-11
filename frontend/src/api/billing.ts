import { api } from "./client";
import type { Schema } from "./schema";

export type Billing = Schema<"BillingOut">;
export type BillingPlan = Schema<"BillingPlanOut">;
export type Payment = Schema<"PaymentOut">;

export const billingApi = {
  get: () => api.get<Billing>("/billing").then((r) => r.data),
  checkout: (plan_code: string, months: number) =>
    api.post<Schema<"CheckoutOut">>("/billing/checkout", { plan_code, months }).then((r) => r.data),
  payment: (reference: string) => api.get<Payment>(`/billing/payments/${reference}`).then((r) => r.data),
  check: (reference: string) => api.post<Payment>(`/billing/payments/${reference}/check`).then((r) => r.data),
};

export function formatKes(cents: number, currency = "KES"): string {
  return `${currency} ${(cents / 100).toLocaleString("en-KE", { maximumFractionDigits: cents % 100 ? 2 : 0 })}`;
}

export function formatUsd(cents: number): string {
  return `$${(cents / 100).toLocaleString("en-US", { maximumFractionDigits: cents % 100 ? 2 : 0 })}`;
}

export const CHANNEL_LABEL: Record<string, string> = { card: "Card", mobile_money: "M-Pesa / Airtel Money" };
