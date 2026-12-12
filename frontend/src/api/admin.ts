import { api } from "./client";
import { formatKes } from "./billing";
import type { Schema } from "./schema";

export type AdminOverview = Schema<"AdminOverview">;
export type AdminAccountRow = Schema<"AdminAccountRow">;
export type AdminAccountDetail = Schema<"AdminAccountDetail">;
export type AdminPayment = Schema<"AdminPayment">;
export type AdminPlan = Schema<"AdminPlan">;
export type PlansOut = Schema<"PlansOut">;
export type PausedMailbox = Schema<"PausedMailbox">;
export type ApiPausedAccount = Schema<"ApiPausedAccount">;
export type AdminActivity = Schema<"AdminActivity">;
export type AddTimeIn = Schema<"AddTimeIn">;
export type PlanPatch = Schema<"PlanPatch">;
export type PublicPlans = Schema<"PublicPlans">;
export type CustomerIn = Schema<"CustomerIn">;
export type AccountPatch = Schema<"AccountPatch">;
export type AdminMember = Schema<"AdminMember">;
export type AdminMailbox = Schema<"AdminMailbox">;
export type AdminDomain = Schema<"AdminDomain">;
export type ApiOverview = Schema<"ApiOverview">;
export type AccountApi = Schema<"AccountApi">;
export type AdminEmail = Schema<"AdminEmail">;
export type AdminEmailDetail = Schema<"AdminEmailDetail">;
export type AdminKey = Schema<"AdminKey">;

const d = <T,>(p: Promise<{ data: T }>) => p.then((r) => r.data);

export const adminApi = {
  overview: () => d(api.get<AdminOverview>("/admin/overview")),
  backups: () => d(api.get<Schema<"BackupsOut">>("/admin/backups")),
  accounts: (params: { q?: string; status?: string; limit?: number; offset?: number }) =>
    d(api.get<Schema<"AdminAccountList">>("/admin/accounts", { params })),
  account: (id: string) => d(api.get<AdminAccountDetail>(`/admin/accounts/${id}`)),
  addTime: (id: string, body: AddTimeIn) => d(api.post<AdminAccountDetail>(`/admin/accounts/${id}/add-time`, body)),
  changePlan: (id: string, plan_code: string) =>
    d(api.post<AdminAccountDetail>(`/admin/accounts/${id}/plan`, { plan_code })),
  suspend: (id: string, reason: string) => d(api.post<AdminAccountDetail>(`/admin/accounts/${id}/suspend`, { reason })),
  restore: (id: string) => d(api.post<AdminAccountDetail>(`/admin/accounts/${id}/restore`)),
  createCustomer: (body: CustomerIn) => d(api.post<AdminAccountDetail>("/admin/accounts", body)),
  updateCustomer: (id: string, body: AccountPatch) => d(api.patch<AdminAccountDetail>(`/admin/accounts/${id}`, body)),
  close: (id: string, reason: string) => d(api.post<AdminAccountDetail>(`/admin/accounts/${id}/close`, { reason })),
  reopen: (id: string) => d(api.post<AdminAccountDetail>(`/admin/accounts/${id}/reopen`)),
  accountActivity: (id: string) => d(api.get<AdminActivity[]>(`/admin/accounts/${id}/activity`)),
  addNote: (id: string, body: string) => d(api.post<AdminAccountDetail>(`/admin/accounts/${id}/notes`, { body })),
  deleteNote: (id: string, noteId: string) => d(api.delete<AdminAccountDetail>(`/admin/accounts/${id}/notes/${noteId}`)),
  loginLink: (id: string, userId: string) => api.post(`/admin/accounts/${id}/members/${userId}/login-link`),
  signOut: (id: string, userId: string) => api.post(`/admin/accounts/${id}/members/${userId}/sign-out`),
  memberActive: (id: string, userId: string, active: boolean) =>
    d(api.put<AdminAccountDetail>(`/admin/accounts/${id}/members/${userId}/active`, { active })),
  mailboxSuspended: (id: string, mailboxId: string, suspended: boolean) =>
    d(api.put<AdminAccountDetail>(`/admin/accounts/${id}/mailboxes/${mailboxId}/suspended`, { suspended })),
  mailboxDelete: (id: string, mailboxId: string) => d(api.delete<AdminAccountDetail>(`/admin/accounts/${id}/mailboxes/${mailboxId}`)),
  mailboxRestore: (id: string, mailboxId: string) =>
    d(api.post<AdminAccountDetail>(`/admin/accounts/${id}/mailboxes/${mailboxId}/restore`)),
  mailboxPassword: (id: string, mailboxId: string) =>
    d(api.post<Schema<"AdminPasswordOut">>(`/admin/accounts/${id}/mailboxes/${mailboxId}/password`)),
  domainRetry: (id: string, domainId: string) => d(api.post<AdminAccountDetail>(`/admin/accounts/${id}/domains/${domainId}/retry`)),
  domainCheck: (id: string, domainId: string) => api.post(`/admin/accounts/${id}/domains/${domainId}/check`),
  plans: () => d(api.get<PlansOut>("/admin/plans")),
  updatePlan: (code: string, patch: PlanPatch) => d(api.patch<PlansOut>(`/admin/plans/${code}`, patch)),
  showPrices: (show_prices: boolean) => d(api.put<PlansOut>("/admin/settings/show-prices", { show_prices })),
  payments: (status?: string) => d(api.get<AdminPayment[]>("/admin/payments", { params: { status: status || undefined } })),
  recheck: (reference: string) => api.post(`/admin/payments/${reference}/check`),
  paused: () => d(api.get<PausedMailbox[]>("/admin/sending/paused")),
  resume: (mailboxId: string) => api.post(`/admin/sending/${mailboxId}/resume`),
  apiPaused: () => d(api.get<ApiPausedAccount[]>("/admin/sending/api-paused")),
  resumeApi: (accountId: string) => api.post(`/admin/sending/api/${accountId}/resume`),
  emailApi: {
    overview: () => d(api.get<ApiOverview>("/admin/email-api/overview")),
    accounts: (q?: string) => d(api.get<AccountApi[]>("/admin/email-api/accounts", { params: { q: q || undefined } })),
    messages: (params: { account_id?: string; status?: string; q?: string; limit?: number; offset?: number }) =>
      d(api.get<Schema<"AdminEmailList">>("/admin/email-api/messages", { params })),
    message: (id: string) => d(api.get<AdminEmailDetail>(`/admin/email-api/messages/${id}`)),
    keys: (params: { account_id?: string; include_revoked?: boolean }) =>
      d(api.get<AdminKey[]>("/admin/email-api/keys", { params })),
    revokeKey: (id: string) => api.post(`/admin/email-api/keys/${id}/revoke`),
    pause: (accountId: string, reason: string) => api.post(`/admin/email-api/accounts/${accountId}/pause`, { reason }),
    resume: (accountId: string) => api.post(`/admin/email-api/accounts/${accountId}/resume`),
    setLimit: (accountId: string, monthly_limit: number | null) =>
      api.put(`/admin/email-api/accounts/${accountId}/limit`, { monthly_limit }),
    addCredits: (accountId: string, emails: number, note: string) =>
      api.post(`/admin/email-api/accounts/${accountId}/credits`, { emails, note }),
    pricing: () => d(api.get<Schema<"PricingOut">>("/admin/email-api/pricing")),
    setPricing: (price_per_1000_usd: number) =>
      d(api.put<Schema<"PricingOut">>("/admin/email-api/pricing", { price_per_1000_usd })),
  },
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

export const COUNTRIES: Record<string, string> = {
  KE: "Kenya", UG: "Uganda", TZ: "Tanzania", RW: "Rwanda", ET: "Ethiopia", NG: "Nigeria", GH: "Ghana",
  ZA: "South Africa", US: "United States", GB: "United Kingdom",
};

export function countryName(code: string | null | undefined): string {
  return code ? COUNTRIES[code] ?? code : "";
}

/** Plain sentences for admin and customer audit actions. */
export function describeActivity(action: string, m: Record<string, unknown>): string {
  const money = (c: unknown) => formatKes(Number(c), String(m.currency ?? "KES"));   // older entries were in shillings
  switch (action) {
    case "admin.add_time": {
      const parts = [m.months ? `${m.months} month${m.months === 1 ? "" : "s"}` : "",
        m.days ? `${m.days} day${m.days === 1 ? "" : "s"}` : ""].filter(Boolean).join(" and ");
      const paid = m.amount_cents ? `, paid ${money(m.amount_cents)} by ${MANUAL_CHANNEL[String(m.channel)] ?? m.channel}` : "";
      return `Added ${parts} of ${m.plan}${paid}`;
    }
    case "admin.change_plan": return `Changed plan from ${m.from ?? "none"} to ${m.to}`;
    case "admin.suspend": return `Suspended: ${m.reason}`;
    case "admin.restore": return `Lifted suspension (now ${m.now})`;
    case "admin.close": return `Closed the account: ${m.reason}`;
    case "admin.reopen": return `Reopened the account (now ${m.now})`;
    case "admin.create_customer": return `Created this customer on ${m.plan}${m.invited ? " and emailed a sign-in link" : ""}`;
    case "admin.update_customer": return `Edited ${Object.keys((m.changes ?? {}) as object).map((k) => k.replace(/_/g, " ")).join(", ")}`;
    case "admin.send_login_link": return `Emailed a sign-in link to ${m.email}`;
    case "admin.sign_out": return `Signed ${m.email} out everywhere`;
    case "admin.disable_user": return `Turned off sign-in for ${m.email}`;
    case "admin.enable_user": return `Turned on sign-in for ${m.email}`;
    case "admin.mailbox_suspend": return "Suspended a mailbox";
    case "admin.mailbox_unsuspend": return "Turned a mailbox back on";
    case "admin.mailbox_delete": return `Deleted mailbox ${m.address}`;
    case "admin.mailbox_restore": return `Restored mailbox ${m.address}`;
    case "admin.mailbox_password": return "Set a new mailbox password";
    case "admin.domain_retry": return `Retried setting up ${m.domain}`;
    case "admin.domain_check": return `Checked DNS for ${m.domain}`;
    case "admin.update_plan": return `Edited the ${m.plan} plan`;
    case "admin.show_prices": return m.show_prices ? "Turned on prices on the website" : "Hid prices on the website";
    case "admin.recheck_payment": return `Asked Paystack about ${m.reference}`;
    case "admin.support_close": return `Closed support request ${m.number}: ${m.subject}`;
    case "admin.support_reopen": return `Reopened support request ${m.number}`;
    case "admin.api_pause": return `Paused Email API sending: ${m.reason}`;
    case "admin.api_resume": return "Resumed Email API sending";
    case "admin.api_limit": return m.to === null || m.to === undefined ? "Set the Email API emails back to the plan's"
      : `Set the Email API emails to ${Number(m.to).toLocaleString()} a month`;
    case "admin.api_credits": return Number(m.emails) >= 0
      ? `Gave ${Number(m.emails).toLocaleString()} Email API emails`
      : `Took back ${Math.abs(Number(m.emails)).toLocaleString()} Email API emails`;
    case "admin.api_price": return `Set the price of 1,000 Email API emails to US$${Number(m.to).toLocaleString("en-US")}`;
    case "admin.api_key_revoke": return `Revoked API key ${m.name} (${m.prefix}…)`;
    default: {
      const what = (m.address ?? m.name ?? m.domain ?? "") as string;
      const map: Record<string, string> = {
        "user.register": "Signed up", "user.login": "Signed in", "user.email_verified": "Confirmed their email",
        "user.password_reset": "Reset their password", "domain.create": `Added domain ${what}`,
        "dns.plan_approve": "Approved a DNS plan", "dns_connection.create": `Connected DNS (${m.provider ?? ""})`,
        "dns_connection.delete": "Removed a DNS connection", "mailbox.create": `Created mailbox ${what}`,
        "mailbox.password_reset": "Changed a mailbox password", "mailbox.update": "Changed mailbox settings",
        "mailbox.delete": `Deleted mailbox ${what}`, "mailbox.restore": "Restored a mailbox",
        "mailbox.read_email": `Read an email in ${what}`, "mailbox.download_attachment": `Downloaded an attachment from ${what}`,
        "setup_link.create": "Made a device setup link", "setup_link.revoke": "Revoked a setup link",
        "billing.checkout": "Started a payment", "billing.buy_emails": "Started buying Email API emails", "abuse.resume": "Resumed sending",
        "api_key.create": "Created an API key", "api_key.update": "Changed an API key", "api_key.revoke": "Revoked an API key",
        "api_webhook.create": "Added a webhook", "api_webhook.update": "Changed a webhook", "api_webhook.delete": "Removed a webhook",
        "api_suppression.add": "Suppressed an address", "api_suppression.remove": "Unsuppressed an address",
      };
      return map[action] ?? action.replace(/[._]/g, " ");
    }
  }
}
