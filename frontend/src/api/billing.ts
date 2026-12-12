import { api } from "./client";
import type { Schema } from "./schema";

export type Billing = Schema<"BillingOut">;
export type BillingPlan = Schema<"BillingPlanOut">;
export type Payment = Schema<"PaymentOut">;

export const billingApi = {
  get: () => api.get<Billing>("/billing").then((r) => r.data),
  checkout: (plan_code: string, months: number) =>
    api.post<Schema<"CheckoutOut">>("/billing/checkout", { plan_code, months }).then((r) => r.data),
  buyEmails: (amount_usd: number) =>
    api.post<Schema<"CheckoutOut">>("/billing/api-emails/checkout", { amount_usd }).then((r) => r.data),
  payment: (reference: string) => api.get<Payment>(`/billing/payments/${reference}`).then((r) => r.data),
  check: (reference: string) => api.post<Payment>(`/billing/payments/${reference}/check`).then((r) => r.data),
};

/** What a payment bought, in words: "Business plan, 3 months" or "10,000 Email API emails". */
export function paymentLabel(p: { kind?: string; api_emails?: number | null; plan_name: string; months: number }): string {
  if (p.kind === "api_emails") return `${(p.api_emails ?? 0).toLocaleString("en-US")} Email API emails`;
  return `${p.plan_name}, ${p.months === 1 ? "1 month" : `${p.months} months`}`;
}

/** Emails a dollar amount buys at a price per 1,000, rounded down like the server. */
export function emailsFor(amountUsd: number, pricePer1000: number): number {
  return Math.floor((amountUsd * 1000) / pricePer1000 + 1e-9);
}

export function formatKes(cents: number, currency = "KES"): string {
  if (currency === "USD") return `US$${(cents / 100).toLocaleString("en-US", { minimumFractionDigits: cents % 100 ? 2 : 0, maximumFractionDigits: 2 })}`;
  return `${currency} ${(cents / 100).toLocaleString("en-KE", { maximumFractionDigits: cents % 100 ? 2 : 0 })}`;
}

export function formatUsd(cents: number): string {
  return `$${(cents / 100).toLocaleString("en-US", { maximumFractionDigits: cents % 100 ? 2 : 0 })}`;
}

export const CHANNEL_LABEL: Record<string, string> = { card: "Card", mobile_money: "M-Pesa / Airtel Money" };
