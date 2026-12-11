import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { adminApi, methodLabel, type AdminPlan, type PlanPatch } from "@/api/admin";
import { formatKes } from "@/api/billing";
import { errorMessage } from "@/api/client";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { Select } from "@/components/ui/Field";
import { MobileItem, MobileList } from "@/components/ui/MobileList";
import { formatDate, timeAgo } from "@/lib/format";
import { PaymentChip, Stat, StatusChip } from "./AdminLayout";

/* ---------- Overview ---------- */

export function AdminOverviewPage() {
  const o = useQuery({ queryKey: ["admin", "overview"], queryFn: adminApi.overview }).data;
  const by = o?.accounts_by_status ?? {};
  return (
    <>
      <PageHeader title="Overview" subtitle="Everything across KitoMail right now" />
      {!o ? <p className="text-muted">Loading…</p> : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <Stat label="Revenue this month" value={formatKes(o.revenue_this_month_cents)} tone="text-ok"
              note={`Last month ${formatKes(o.revenue_last_month_cents)}`} to="/admin/payments" />
            <Stat label="Customers" value={o.accounts_total} note={`${o.signups_last_7_days} new in the last 7 days`} to="/admin/customers" />
            <Stat label="Active domains" value={o.domains_active} note={`${o.mailboxes_total} mailboxes`} />
            <Stat label="Paying customers" value={by.active ?? 0} note={`${by.trial ?? 0} on trial`} to="/admin/customers?status=active" />
          </div>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <Stat label="Trials ending in 3 days" value={o.trials_ending_soon} tone={o.trials_ending_soon ? "text-primary-ink" : "text-text"}
              to="/admin/customers?status=trial" />
            <Stat label="Plans ended, not renewed" value={by.past_due ?? 0} tone={by.past_due ? "text-warn" : "text-text"}
              to="/admin/customers?status=past_due" />
            <Stat label="Payments waiting" value={o.payments_pending} tone={o.payments_pending ? "text-warn" : "text-text"}
              to="/admin/payments?status=pending" />
            <Stat label="Mailboxes paused" value={o.mailboxes_paused} tone={o.mailboxes_paused ? "text-danger" : "text-text"}
              to="/admin/sending" />
          </div>
          {(by.suspended ?? 0) > 0 && (
            <p className="text-[14.5px] text-muted">{by.suspended} suspended {by.suspended === 1 ? "account" : "accounts"}.{" "}
              <Link to="/admin/customers?status=suspended" className="font-bold text-primary">See them</Link></p>
          )}
        </>
      )}
    </>
  );
}

/* ---------- Customers ---------- */

const STATUSES = [["", "All"], ["trial", "Trial"], ["active", "Active"], ["past_due", "Ended"], ["suspended", "Suspended"]];
const PAGE = 50;

export function AdminCustomersPage() {
  const [params, setParams] = useSearchParams();
  const status = params.get("status") ?? "";
  const [q, setQ] = useState(params.get("q") ?? "");
  const [term, setTerm] = useState(q);
  const [page, setPage] = useState(0);
  useEffect(() => { const t = setTimeout(() => { setTerm(q); setPage(0); }, 300); return () => clearTimeout(t); }, [q]);
  const list = useQuery({
    queryKey: ["admin", "accounts", term, status, page],
    queryFn: () => adminApi.accounts({ q: term || undefined, status: status || undefined, limit: PAGE, offset: page * PAGE }),
  });
  const items = list.data?.items ?? [];
  const total = list.data?.total ?? 0;
  return (
    <>
      <PageHeader title="Customers" subtitle={list.data ? `${total} ${total === 1 ? "account" : "accounts"}` : " "} />
      <Card>
        <div className="mb-4 flex flex-wrap items-center gap-3">
          <input type="search" value={q} onChange={(e) => setQ(e.target.value)} className="input max-w-[360px]"
            placeholder="Search name, owner email or domain" aria-label="Search customers" />
          <div className="flex flex-wrap gap-1.5" role="tablist">
            {STATUSES.map(([v, l]) => (
              <button key={v} type="button" role="tab" aria-selected={status === v}
                onClick={() => { setParams(v ? { status: v } : {}); setPage(0); }}
                className={`rounded-full px-3 py-1.5 text-[13.5px] font-bold ${status === v ? "bg-navy text-white" : "bg-bg text-muted hover:text-text"}`}>{l}</button>
            ))}
          </div>
        </div>
        {list.isLoading ? <p className="text-muted">Loading…</p> : items.length === 0 ? (
          <EmptyState title="No customers found" body="Try another search or status." />
        ) : (
          <>
            <div className="hidden overflow-x-auto sm:block">
              <table className="data-table">
                <thead><tr><th>Customer</th><th>Status</th><th>Plan</th><th>Paid until</th><th>Domains</th><th>Mailboxes</th><th>Joined</th></tr></thead>
                <tbody>
                  {items.map((a) => (
                    <tr key={a.id}>
                      <td className="py-3 pr-3">
                        <Link to={`/admin/customers/${a.id}`} className="font-bold text-text no-underline hover:text-primary">{a.name}</Link>
                        <div className="text-[13px] text-muted">{a.owner_email}</div>
                      </td>
                      <td><StatusChip status={a.status} /></td>
                      <td>{a.plan_name ?? "None"}</td>
                      <td>{formatDate(a.paid_until) || "None"}</td>
                      <td>{a.domains}</td>
                      <td>{a.mailboxes}</td>
                      <td className="text-muted">{formatDate(a.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <MobileList>
              {items.map((a) => (
                <MobileItem key={a.id}>
                  <div className="flex items-center justify-between gap-2">
                    <Link to={`/admin/customers/${a.id}`} className="font-bold text-text no-underline">{a.name}</Link>
                    <StatusChip status={a.status} />
                  </div>
                  <div className="text-[13.5px] text-muted">{a.owner_email} · {a.plan_name} · until {formatDate(a.paid_until)}</div>
                </MobileItem>
              ))}
            </MobileList>
            {total > PAGE && (
              <div className="mt-4 flex items-center justify-between text-[14px] text-muted">
                <span>{page * PAGE + 1}–{Math.min(total, (page + 1) * PAGE)} of {total}</span>
                <div className="flex gap-2">
                  <Button variant="secondary" disabled={page === 0} onClick={() => setPage(page - 1)}>Previous</Button>
                  <Button variant="secondary" disabled={(page + 1) * PAGE >= total} onClick={() => setPage(page + 1)}>Next</Button>
                </div>
              </div>
            )}
          </>
        )}
      </Card>
    </>
  );
}

/* ---------- Plans and prices ---------- */

function PlanRow({ plan }: { plan: AdminPlan }) {
  const qc = useQueryClient();
  const init = () => ({
    name: plan.name, price: String(plan.price_kes_cents / 100), usd: String(plan.price_usd_cents / 100), domains: String(plan.max_domains),
    mailboxes: String(plan.max_mailboxes), storage: String(plan.storage_mb_per_mailbox / 1024),
    daily: String(plan.outbound_per_day_per_mailbox),
  });
  const [f, setF] = useState(init);
  useEffect(() => setF(init()), [plan]); // eslint-disable-line react-hooks/exhaustive-deps
  const save = useMutation({
    mutationFn: (patch: PlanPatch) => adminApi.updatePlan(plan.code, patch),
    onSuccess: (data) => qc.setQueryData(["admin", "plans"], data),
  });
  const toggle = useMutation({
    mutationFn: () => adminApi.updatePlan(plan.code, { is_active: !plan.is_active }),
    onSuccess: (data) => qc.setQueryData(["admin", "plans"], data),
  });
  const isTrial = plan.code === "trial";
  const dirty = JSON.stringify(f) !== JSON.stringify(init());
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement>) => setF({ ...f, [k]: e.target.value });
  const input = (k: keyof typeof f, label: string, opts: { suffix?: string; disabled?: boolean } = {}) => (
    <label className="block">
      <span className="mb-1 block text-[12.5px] font-semibold text-muted">{label}</span>
      <div className="relative">
        <input className={`input ${opts.suffix ? "pr-12" : ""}`} value={f[k]} onChange={set(k)} disabled={opts.disabled}
          inputMode={k === "name" ? "text" : "decimal"} />
        {opts.suffix && <span className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-[13px] text-muted">{opts.suffix}</span>}
      </div>
    </label>
  );
  return (
    <Card title={<span className="flex items-center gap-2">{plan.name}
      {!plan.is_active && <span className="rounded-full bg-neutral-soft px-2 py-0.5 text-[12px] font-bold text-neutral">Hidden</span>}</span>}
      subtitle={`${plan.accounts} ${plan.accounts === 1 ? "customer" : "customers"} on this plan`}
      actions={!isTrial && (
        <Button variant="secondary" loading={toggle.isPending} onClick={() => toggle.mutate()}>
          {plan.is_active ? "Stop selling" : "Sell again"}
        </Button>
      )}>
      <div className="grid gap-3 sm:grid-cols-4 xl:grid-cols-7">
        {input("name", "Name")}
        {input("usd", "Price a month", { suffix: "USD", disabled: isTrial })}
        {input("price", "Charged in", { suffix: "KES", disabled: isTrial })}
        {input("domains", "Domains")}
        {input("mailboxes", "Mailboxes")}
        {input("storage", "Storage each", { suffix: "GB" })}
        {input("daily", "Emails a day each")}
      </div>
      <div className="mt-4 flex flex-wrap items-center gap-3">
        <Button disabled={!dirty} loading={save.isPending} onClick={() => save.mutate({
          name: f.name.trim(), price_kes: isTrial ? undefined : Number(f.price), price_usd: isTrial ? undefined : Number(f.usd), max_domains: Number(f.domains),
          max_mailboxes: Number(f.mailboxes), storage_mb_per_mailbox: Math.round(Number(f.storage) * 1024),
          outbound_per_day_per_mailbox: Number(f.daily),
        })}>Save {plan.name}</Button>
        {dirty && <Button variant="ghost" onClick={() => setF(init())}>Undo</Button>}
        {save.isError && <span className="text-[14px] text-danger">{errorMessage(save.error)}</span>}
        {save.isSuccess && !dirty && <span className="text-[14px] text-ok">Saved</span>}
      </div>
      <p className="mt-3 text-[13px] text-muted">The USD price is what the website shows. Paystack charges the KES amount, because M-Pesa and Airtel Money only take shillings. New limits apply to every customer on this plan straight away; a new price applies from the next payment.</p>
    </Card>
  );
}

export function AdminPlansPage() {
  const qc = useQueryClient();
  const data = useQuery({ queryKey: ["admin", "plans"], queryFn: adminApi.plans }).data;
  const show = useMutation({
    mutationFn: (v: boolean) => adminApi.showPrices(v),
    onSuccess: (d) => qc.setQueryData(["admin", "plans"], d),
  });
  return (
    <>
      <PageHeader title="Plans and prices" subtitle="Prices are per month" />
      {data && (
        <Card>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="text-[15.5px] font-extrabold">Show prices on the website</div>
              <div className="text-[14px] text-muted">
                {data.show_prices ? "Visitors see each plan's price on kitomailer.com." : "The website shows plans without prices. Customers still see prices on their Billing page."}
              </div>
            </div>
            <button type="button" role="switch" aria-checked={data.show_prices} aria-label="Show prices on the website"
              onClick={() => show.mutate(!data.show_prices)} disabled={show.isPending}
              className={`relative h-8 w-14 flex-none rounded-full transition ${data.show_prices ? "bg-ok" : "bg-border-strong"}`}>
              <span className={`absolute top-1 h-6 w-6 rounded-full bg-white shadow transition-all ${data.show_prices ? "left-7" : "left-1"}`} />
            </button>
          </div>
        </Card>
      )}
      {data?.plans.map((p) => <PlanRow key={p.code} plan={p} />)}
    </>
  );
}

/* ---------- Payments ---------- */

export function AdminPaymentsPage() {
  const [params, setParams] = useSearchParams();
  const status = params.get("status") ?? "";
  const qc = useQueryClient();
  const list = useQuery({ queryKey: ["admin", "payments", status], queryFn: () => adminApi.payments(status) });
  const [checked, setChecked] = useState<string[]>([]);
  const recheck = useMutation({
    mutationFn: adminApi.recheck,
    onSuccess: (_d, ref) => {
      setChecked((c) => [...c, ref]);
      setTimeout(() => qc.invalidateQueries({ queryKey: ["admin", "payments"] }), 4000);
    },
  });
  const items = list.data ?? [];
  const received = items.filter((p) => p.status === "success").reduce((n, p) => n + p.amount_cents, 0);
  return (
    <>
      <PageHeader title="Payments" subtitle={status === "" ? `${formatKes(received)} received in the last ${items.length} payments` : " "}
        actions={
          <Select label="Status" hideLabel value={status} onChange={(e) => setParams(e.target.value ? { status: e.target.value } : {})}>
            <option value="">All payments</option><option value="success">Paid</option><option value="pending">Waiting</option>
            <option value="failed">Failed</option><option value="abandoned">Abandoned</option>
          </Select>
        } />
      <Card>
        {list.isLoading ? <p className="text-muted">Loading…</p> : items.length === 0 ? <EmptyState title="No payments yet" /> : (
          <>
            <div className="hidden overflow-x-auto sm:block">
              <table className="data-table">
                <thead><tr><th>Date</th><th>Customer</th><th>Plan</th><th>Amount</th><th>Method</th><th>Status</th><th>Reference</th><th /></tr></thead>
                <tbody>
                  {items.map((p) => (
                    <tr key={p.id}>
                      <td className="py-3 pr-3">{formatDate(p.paid_at ?? p.created_at)}</td>
                      <td><Link to={`/admin/customers/${p.account_id}`} className="font-semibold text-text no-underline hover:text-primary">{p.account_name}</Link></td>
                      <td>{p.plan_name}, {p.months} mo</td>
                      <td className="font-semibold">{formatKes(p.amount_cents, p.currency)}</td>
                      <td className="text-muted">{methodLabel(p)}</td>
                      <td><PaymentChip status={p.status} />{p.error && <div className="max-w-[220px] truncate text-[12px] text-danger" title={p.error}>{p.error}</div>}</td>
                      <td className="font-mono text-[12.5px] text-muted">{p.reference}</td>
                      <td className="text-right">
                        {p.provider === "paystack" && p.status !== "success" && (
                          checked.includes(p.reference) ? <span className="text-[13px] text-muted">Checking…</span>
                            : <Button variant="ghost" onClick={() => recheck.mutate(p.reference)}>Check again</Button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <MobileList>
              {items.map((p) => (
                <MobileItem key={p.id}>
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold">{p.account_name}</span><PaymentChip status={p.status} />
                  </div>
                  <div className="text-[13.5px] text-muted">{formatKes(p.amount_cents)} · {p.plan_name} · {formatDate(p.paid_at ?? p.created_at)}</div>
                </MobileItem>
              ))}
            </MobileList>
          </>
        )}
      </Card>
    </>
  );
}

/* ---------- Sending ---------- */

export function AdminSendingPage() {
  const qc = useQueryClient();
  const list = useQuery({ queryKey: ["admin", "paused"], queryFn: adminApi.paused });
  const resume = useMutation({
    mutationFn: adminApi.resume,
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["admin", "paused"] }); qc.invalidateQueries({ queryKey: ["admin", "overview"] }); },
  });
  const items = list.data ?? [];
  return (
    <>
      <PageHeader title="Sending" subtitle="Mailboxes whose sending was paused after a sudden burst of mail" />
      <Card>
        {list.isLoading ? <p className="text-muted">Loading…</p> : items.length === 0 ? (
          <EmptyState title="No paused mailboxes" body="When a mailbox sends far more than usual in an hour, it is paused and shows up here." />
        ) : (
          <ul className="m-0 list-none divide-y divide-border p-0">
            {items.map((m) => (
              <li key={m.id} className="flex flex-wrap items-center justify-between gap-3 py-3.5">
                <div className="min-w-0">
                  <div className="font-mono text-[14.5px] font-semibold [overflow-wrap:anywhere]">{m.address}</div>
                  <div className="text-[13.5px] text-muted">
                    <Link to={`/admin/customers/${m.account_id}`} className="text-muted">{m.account_name}</Link> · paused {timeAgo(m.paused_at)}
                    {m.reason ? ` · ${m.reason}` : ""}
                  </div>
                </div>
                <Button variant="secondary" loading={resume.isPending && resume.variables === m.id} onClick={() => resume.mutate(m.id)}>Resume sending</Button>
              </li>
            ))}
          </ul>
        )}
        {resume.isError && <p className="mt-2 text-[14px] text-danger">{errorMessage(resume.error)}</p>}
      </Card>
    </>
  );
}

/* ---------- Activity ---------- */

function describeAdmin(action: string, m: Record<string, unknown>): string {
  switch (action) {
    case "admin.add_time": {
      const parts = [m.months ? `${m.months} month${m.months === 1 ? "" : "s"}` : "", m.days ? `${m.days} day${m.days === 1 ? "" : "s"}` : ""].filter(Boolean).join(" and ");
      const paid = m.amount_cents ? `, paid ${formatKes(Number(m.amount_cents))} by ${m.channel}` : "";
      return `Added ${parts} of ${m.plan}${paid}`;
    }
    case "admin.change_plan": return `Changed plan from ${m.from ?? "none"} to ${m.to}`;
    case "admin.suspend": return `Suspended: ${m.reason}`;
    case "admin.restore": return `Lifted suspension (now ${m.now})`;
    case "admin.update_plan": return `Edited the ${m.plan} plan`;
    case "admin.show_prices": return m.show_prices ? "Turned on prices on the website" : "Hid prices on the website";
    case "admin.recheck_payment": return `Asked Paystack about ${m.reference}`;
    default: return action;
  }
}

export function AdminActivityPage() {
  const list = useQuery({ queryKey: ["admin", "activity"], queryFn: adminApi.activity });
  const items = list.data ?? [];
  return (
    <>
      <PageHeader title="Activity log" subtitle="Every change made from this admin area" />
      <Card>
        {list.isLoading ? <p className="text-muted">Loading…</p> : items.length === 0 ? <EmptyState title="Nothing yet" /> : (
          <ul className="m-0 list-none divide-y divide-border p-0">
            {items.map((a) => (
              <li key={a.id} className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 py-3">
                <div className="min-w-0">
                  <div className="text-[14.5px] font-semibold">{describeAdmin(a.action, a.meta)}</div>
                  <div className="text-[13px] text-muted">
                    {a.actor_email}
                    {a.account_name && <> · <Link to={`/admin/customers/${a.account_id}`} className="text-muted">{a.account_name}</Link></>}
                    {typeof a.meta.note === "string" && a.meta.note ? ` · “${a.meta.note}”` : ""}
                  </div>
                </div>
                <span className="text-[13px] text-muted" title={new Date(a.created_at).toLocaleString()}>{timeAgo(a.created_at)}</span>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </>
  );
}
