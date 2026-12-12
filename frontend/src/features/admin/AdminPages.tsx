import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { adminApi, COUNTRIES, countryName, describeActivity, methodLabel, type AdminAccountRow, type AdminPlan, type PlanPatch } from "@/api/admin";
import { formatKes, paymentLabel } from "@/api/billing";
import { errorMessage } from "@/api/client";
import { PageHeader } from "@/components/layout/PageHeader";
import { Avatar } from "@/components/ui/Avatar";
import { Button, ButtonLink } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { Dialog } from "@/components/ui/Dialog";
import { Field, Select } from "@/components/ui/Field";
import { MobileItem, MobileList } from "@/components/ui/MobileList";
import { formatDate, timeAgo } from "@/lib/format";
import { BarChart, BarList, Kpi } from "./AdminCharts";
import { PaymentChip, Stat, StatusChip } from "./AdminLayout";

/* ---------- Overview ---------- */

const ATTENTION: Record<string, { label: string; tone: string }> = {
  trial_ending: { label: "Trial ending", tone: "bg-primary-soft text-primary-ink" },
  past_due: { label: "Not renewed", tone: "bg-warn-soft text-warn" },
  payment_failed: { label: "Payment failed", tone: "bg-danger-soft text-danger" },
  domain_error: { label: "Domain problem", tone: "bg-danger-soft text-danger" },
  sending_paused: { label: "Sending paused", tone: "bg-danger-soft text-danger" },
};

const STATUS_ORDER = ["active", "trial", "past_due", "suspended", "restricted", "closed"];
const STATUS_BAR: Record<string, string> = {
  active: "bg-ok", trial: "bg-primary", past_due: "bg-warn", suspended: "bg-danger", restricted: "bg-danger", closed: "bg-neutral",
};
const short = (cents: number) => {
  const v = cents / 100;
  return v >= 1_000_000 ? `${(v / 1_000_000).toFixed(1)}M` : v >= 1000 ? `${Math.round(v / 100) / 10}K` : `${Math.round(v)}`;
};
const pct = (now: number, before: number) => (before > 0 ? Math.round(((now - before) / before) * 100) : null);
const monthName = (ym: string, long = false) =>
  new Date(`${ym}-01T00:00:00`).toLocaleDateString("en-GB", long ? { month: "long", year: "numeric" } : { month: "short" });
const dayName = (d: string, long = false) =>
  new Date(`${d}T00:00:00`).toLocaleDateString("en-GB", long ? { weekday: "short", day: "numeric", month: "short" } : { day: "numeric", month: "short" });

export function AdminOverviewPage() {
  const q = useQuery({ queryKey: ["admin", "overview"], queryFn: adminApi.overview, refetchInterval: 60_000 });
  const o = q.data;
  const by = o?.accounts_by_status ?? {};
  if (!o) return (<><PageHeader title="Overview" subtitle="Everything across KitoMail right now" />
    <p className="text-muted">{q.isError ? errorMessage(q.error) : "Loading…"}</p></>);

  const paying = by.active ?? 0;
  const live = o.accounts_total - (by.closed ?? 0);
  const signups30 = o.signups_daily.reduce((n, d) => n + d.count, 0);
  const domainsTotal = Object.values(o.domains_by_status).reduce((a, b) => a + b, 0);
  const revenue6 = o.revenue_monthly.reduce((n, m) => n + m.amount_cents, 0);

  return (
    <>
      <PageHeader title="Overview"
        subtitle={<span>Everything across KitoMail right now · updated {timeAgo(new Date(q.dataUpdatedAt).toISOString())}</span>}
        actions={<>
          <Button variant="secondary" loading={q.isFetching} onClick={() => q.refetch()}>Refresh</Button>
          <ButtonLink to="/admin/customers?new=1">New customer</ButtonLink>
        </>} />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Kpi label="Total customers" value={o.accounts_total.toLocaleString()} to="/admin/customers"
          icon={<Icon name="team" size={18} />}
          note={<>{o.signups_last_7_days} new this week · {live} not closed</>} />
        <Kpi label="Paying customers" value={paying.toLocaleString()} to="/admin/customers?status=active"
          icon={<Icon name="check" size={18} />}
          note={<>{live ? Math.round((paying / live) * 100) : 0}% of customers · {by.trial ?? 0} on trial</>} />
        <Kpi label="Monthly recurring revenue" value={formatKes(o.mrr_kes_cents)} icon={<Icon name="pulse" size={18} />}
          note="What paying customers' plans bring in each month" />
        <Kpi label="Revenue this month" value={formatKes(o.revenue_this_month_cents)} to="/admin/payments"
          icon={<Icon name="card" size={18} />}
          trend={pct(o.revenue_this_month_cents, o.revenue_last_month_cents)}
          note={<>last month {formatKes(o.revenue_last_month_cents)}</>} />
      </div>

      <div className="grid gap-[22px] xl:grid-cols-3">
        <Card title="New customers" subtitle={`${signups30} in the last 30 days`} className="xl:col-span-2">
          <BarChart label="New customers per day, last 30 days" format={(v) => String(Math.round(v))}
            data={o.signups_daily.map((d) => ({ key: d.day, axis: dayName(d.day), value: d.count, tip: dayName(d.day, true) }))} />
        </Card>
        <Card title="Customers by status" subtitle={`${o.accounts_total} in total`}>
          <BarList rows={STATUS_ORDER.filter((k) => by[k]).map((k) => ({
            key: k, label: <StatusChip status={k} />, value: by[k] ?? 0, tone: STATUS_BAR[k],
            display: `${by[k]} · ${Math.round(((by[k] ?? 0) / Math.max(1, o.accounts_total)) * 100)}%`,
            to: `/admin/customers?status=${k}`,
          }))} empty="No customers yet" />
        </Card>
      </div>

      <div className="grid gap-[22px] xl:grid-cols-3">
        <Card title="Revenue" subtitle={`${formatKes(revenue6)} in the last 6 months · ${formatKes(o.revenue_total_cents)} all time`}
          className="xl:col-span-2">
          <BarChart label="Revenue per month, last 6 months" format={(v) => `KES ${short(v)}`}
            data={o.revenue_monthly.map((m) => ({
              key: m.month, axis: monthName(m.month), value: m.amount_cents,
              tip: `${monthName(m.month, true)} · ${m.payments} ${m.payments === 1 ? "payment" : "payments"}`,
            }))} />
        </Card>
        <Card title="Customers by plan" actions={<Link to="/admin/plans" className="text-[13.5px] font-bold text-primary">Plans</Link>}>
          <BarList rows={o.plans.map((p) => ({
            key: p.code, label: p.name, value: p.accounts,
            display: p.price_kes_cents ? `${p.accounts} · ${formatKes(p.price_kes_cents)}/mo` : String(p.accounts),
          }))} />
        </Card>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Stat label="Domains working" value={`${o.domains_active} of ${domainsTotal}`}
          note={Object.entries(o.domains_by_status).filter(([k]) => k !== "active").map(([k, v]) => `${v} ${k.replace(/_/g, " ")}`).join(" · ") || "All working"} />
        <Stat label="Mailboxes" value={o.mailboxes_total.toLocaleString()} note={`${formatStorage(o.storage_used_mb)} of mail stored`} />
        <Stat label="Payments waiting" value={o.payments_pending} tone={o.payments_pending ? "text-warn" : "text-text"}
          note="Started in the last 2 days" to="/admin/payments?status=pending" />
        <Stat label="Mailboxes paused" value={o.mailboxes_paused} tone={o.mailboxes_paused ? "text-danger" : "text-text"}
          note="Sending stopped for possible spam" to="/admin/sending" />
      </div>

      <div className="grid gap-[22px] xl:grid-cols-2">
        <Card title="Needs attention" subtitle={o.attention.length ? `${o.attention.length} ${o.attention.length === 1 ? "item" : "items"}` : undefined}>
          {o.attention.length === 0 ? (
            <div className="flex items-center gap-3 rounded-xl bg-ok-soft px-4 py-3.5 text-[14.5px] font-semibold text-ok">
              <Icon name="check" size={18} /> Nothing needs you right now.
            </div>
          ) : (
            <ul className="m-0 list-none divide-y divide-border p-0">
              {o.attention.map((a, i) => (
                <li key={i}>
                  <Link to={`/admin/customers/${a.account_id}`} className="flex items-center gap-3 py-2.5 text-text no-underline hover:bg-bg">
                    <span className={`flex-none rounded-full px-2.5 py-0.5 text-[12px] font-bold ${ATTENTION[a.kind]?.tone ?? "bg-bg text-muted"}`}>
                      {ATTENTION[a.kind]?.label ?? a.kind}
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-[14.5px] font-bold">{a.account_name}</span>
                      <span className="block truncate text-[13px] text-muted">{a.detail}</span>
                    </span>
                    <span className="flex-none text-[12.5px] text-muted">
                      {a.kind === "trial_ending" ? `ends ${formatDate(a.at)}` : timeAgo(a.at)}
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card title="Newest customers" actions={<Link to="/admin/customers" className="text-[13.5px] font-bold text-primary">See all</Link>}>
          {o.recent_signups.length === 0 ? <p className="text-[14px] text-muted">No customers yet.</p> : (
            <ul className="m-0 list-none divide-y divide-border p-0">
              {o.recent_signups.map((a) => (
                <li key={a.id}>
                  <Link to={`/admin/customers/${a.id}`} className="flex items-center gap-3 py-2.5 text-text no-underline hover:bg-bg">
                    <Avatar name={a.name} keyFor={a.id} size={36} />
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-[14.5px] font-bold">{a.name}</span>
                      <span className="block truncate text-[13px] text-muted">{a.owner_email}</span>
                    </span>
                    <span className="flex flex-none flex-col items-end gap-1">
                      <StatusChip status={a.status} />
                      <span className="text-[12.5px] text-muted">{timeAgo(a.created_at)}</span>
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      <Card title="Latest payments" actions={<Link to="/admin/payments" className="text-[13.5px] font-bold text-primary">See all</Link>}>
        {o.recent_payments.length === 0 ? <p className="text-[14px] text-muted">No payments yet.</p> : (
          <div className="overflow-x-auto">
            <table className="data-table min-w-[620px]">
              <thead><tr><th>Customer</th><th>Plan</th><th>Amount</th><th>Method</th><th>Status</th><th>When</th></tr></thead>
              <tbody>
                {o.recent_payments.map((p) => (
                  <tr key={p.id}>
                    <td className="py-2.5"><Link to={`/admin/customers/${p.account_id}`} className="font-bold text-text no-underline hover:text-primary">{p.account_name}</Link></td>
                    <td>{paymentLabel(p)}</td>
                    <td className="font-semibold">{formatKes(p.amount_cents, p.currency)}</td>
                    <td className="text-muted">{methodLabel(p)}</td>
                    <td><PaymentChip status={p.status} /></td>
                    <td className="text-muted">{timeAgo(p.paid_at ?? p.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </>
  );
}

export function formatStorage(mb: number): string {
  return mb >= 1024 ? `${(mb / 1024).toLocaleString("en-KE", { maximumFractionDigits: 1 })} GB` : `${mb} MB`;
}

/* ---------- Customers ---------- */

const STATUSES = [["", "All"], ["trial", "Trial"], ["active", "Paying"], ["past_due", "Ended"], ["suspended", "Suspended"], ["closed", "Closed"]];
const PAGE = 50;

export function AdminCustomersPage() {
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const status = params.get("status") ?? "";
  const [q, setQ] = useState(params.get("q") ?? "");
  const [term, setTerm] = useState(q);
  const [page, setPage] = useState(0);
  const creating = params.get("new") === "1";
  useEffect(() => { const t = setTimeout(() => { setTerm(q); setPage(0); }, 300); return () => clearTimeout(t); }, [q]);
  const list = useQuery({
    queryKey: ["admin", "accounts", term, status, page],
    queryFn: () => adminApi.accounts({ q: term || undefined, status: status || undefined, limit: PAGE, offset: page * PAGE }),
    placeholderData: (prev) => prev,
  });
  const items = list.data?.items ?? [];
  const total = list.data?.total ?? 0;
  const counts = list.data?.counts ?? {};
  const all = Object.values(counts).reduce((a, b) => a + b, 0);
  const setStatus = (v: string) => { setParams(v ? { status: v } : {}); setPage(0); };
  const open = (id: string) => navigate(`/admin/customers/${id}`);

  return (
    <>
      <PageHeader title="Customers"
        subtitle={list.data ? `${all} ${all === 1 ? "customer" : "customers"} in total${term || status ? ` · ${total} shown` : ""}` : " "}
        actions={<>
          <Button variant="secondary" disabled={!items.length} onClick={() => downloadCsv(items)}>
            <Icon name="download" size={18} /> Export
          </Button>
          <Button onClick={() => setParams({ ...Object.fromEntries(params), new: "1" })}><Icon name="plus" size={18} /> New customer</Button>
        </>} />

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-6">
        {STATUSES.map(([v, l]) => {
          const n = v ? counts[v] ?? 0 : all;
          return (
            <button key={v} type="button" onClick={() => setStatus(v)} aria-pressed={status === v}
              className={`rounded-[14px] border px-4 py-3 text-left transition ${status === v ? "border-navy bg-navy text-white" : "border-border bg-surface text-text hover:border-border-strong"}`}>
              <div className={`text-[12.5px] font-semibold ${status === v ? "text-white/70" : "text-muted"}`}>{l}</div>
              <div className="text-[22px] font-extrabold tabular-nums">{n}</div>
            </button>
          );
        })}
      </div>

      <Card>
        <div className="mb-4 flex flex-wrap items-center gap-3">
          <div className="relative w-full max-w-[420px]">
            <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted"><Icon name="search" size={18} /></span>
            <input type="search" value={q} onChange={(e) => setQ(e.target.value)} className="input w-full pl-10"
              placeholder="Search name, owner email or domain" aria-label="Search customers" />
          </div>
          {list.isFetching && <span className="text-[13px] text-muted">Loading…</span>}
        </div>
        {list.isLoading ? <p className="text-muted">Loading…</p> : items.length === 0 ? (
          <EmptyState title="No customers found" body={term || status ? "Try another search or status." : "Customers appear here when they sign up."} />
        ) : (
          <>
            <div className="hidden overflow-x-auto sm:block">
              <table className="data-table">
                <thead><tr><th>Customer</th><th>Status</th><th>Plan</th><th>Paid until</th><th className="text-right">Domains</th>
                  <th className="text-right">Mailboxes</th><th className="pl-6">Last sign-in</th><th>Joined</th></tr></thead>
                <tbody>
                  {items.map((a) => (
                    <tr key={a.id} className="cursor-pointer hover:bg-bg" onClick={() => open(a.id)}>
                      <td className="py-3 pr-3">
                        <div className="flex items-center gap-3">
                          <Avatar name={a.name} keyFor={a.id} size={36} />
                          <div className="min-w-0">
                            <Link to={`/admin/customers/${a.id}`} onClick={(e) => e.stopPropagation()}
                              className="font-bold text-text no-underline hover:text-primary">{a.name}</Link>
                            <div className="truncate text-[13px] text-muted">
                              {a.owner_name ? `${a.owner_name} · ` : ""}{a.owner_email}{a.country ? ` · ${countryName(a.country)}` : ""}
                            </div>
                          </div>
                        </div>
                      </td>
                      <td><StatusChip status={a.status} /></td>
                      <td>{a.plan_name ?? "None"}</td>
                      <td><PaidUntil iso={a.paid_until} /></td>
                      <td className="text-right tabular-nums">{a.domains}</td>
                      <td className="text-right tabular-nums">{a.mailboxes}</td>
                      <td className="pl-6 text-muted">{a.last_login_at ? timeAgo(a.last_login_at) : "Never"}</td>
                      <td className="text-muted">{formatDate(a.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <MobileList>
              {items.map((a) => (
                <MobileItem key={a.id}>
                  <Link to={`/admin/customers/${a.id}`} className="block text-text no-underline">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-bold">{a.name}</span>
                      <StatusChip status={a.status} />
                    </div>
                    <div className="text-[13.5px] text-muted">{a.owner_email} · {a.plan_name} · until {formatDate(a.paid_until)}</div>
                    <div className="text-[13px] text-muted">{a.domains} domains · {a.mailboxes} mailboxes</div>
                  </Link>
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
      <NewCustomerDialog open={creating} onClose={() => { params.delete("new"); setParams(params); }} />
    </>
  );
}

function PaidUntil({ iso }: { iso: string | null }) {
  if (!iso) return <span className="text-muted">None</span>;
  const days = Math.ceil((new Date(iso).getTime() - Date.now()) / 86_400_000);
  return (
    <span>
      {formatDate(iso)}
      <span className={`block text-[12.5px] ${days < 0 ? "text-danger" : days <= 3 ? "text-warn" : "text-muted"}`}>
        {days < 0 ? `ended ${-days} ${-days === 1 ? "day" : "days"} ago` : days === 0 ? "ends today" : `${days} ${days === 1 ? "day" : "days"} left`}
      </span>
    </span>
  );
}

function downloadCsv(rows: AdminAccountRow[]) {
  const head = ["Customer", "Owner", "Email", "Country", "Status", "Plan", "Paid until", "Domains", "Mailboxes", "Last sign-in", "Joined"];
  const cell = (v: unknown) => `"${String(v ?? "").replace(/"/g, '""')}"`;
  const lines = rows.map((a) => [a.name, a.owner_name, a.owner_email, a.country, a.status, a.plan_name, a.paid_until?.slice(0, 10),
    a.domains, a.mailboxes, a.last_login_at?.slice(0, 10), a.created_at.slice(0, 10)].map(cell).join(","));
  const url = URL.createObjectURL(new Blob([[head.join(","), ...lines].join("\n")], { type: "text/csv" }));
  const link = Object.assign(document.createElement("a"), { href: url, download: `kitomail-customers-${new Date().toISOString().slice(0, 10)}.csv` });
  link.click();
  URL.revokeObjectURL(url);
}

function NewCustomerDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const navigate = useNavigate();
  const qc = useQueryClient();
  const plans = useQuery({ queryKey: ["admin", "plans"], queryFn: adminApi.plans, enabled: open }).data?.plans ?? [];
  const blank = { email: "", full_name: "", account_name: "", country: "KE", phone: "", plan_code: "trial", send_invite: true };
  const [v, setV] = useState(blank);
  const set = (k: keyof typeof blank) => (e: { target: { value: string } }) => setV((x) => ({ ...x, [k]: e.target.value }));
  const save = useMutation({
    mutationFn: () => adminApi.createCustomer({ ...v, phone: v.phone.trim() || null, country: v.country || null }),
    onSuccess: (d) => {
      qc.invalidateQueries({ queryKey: ["admin"] });
      setV(blank);
      onClose();
      navigate(`/admin/customers/${d.account.id}`);
    },
  });
  return (
    <Dialog open={open} onClose={onClose} title="New customer">
      <form className="flex flex-col gap-3.5" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
        <p className="-mt-2 text-[14px] text-muted">
          Sets up the account with a one-month trial. They get an email to choose their password, valid for 7 days.
        </p>
        <Field label="Business or account name" value={v.account_name} onChange={set("account_name")} placeholder="Acme Ltd" required />
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Owner's full name" value={v.full_name} onChange={set("full_name")} placeholder="Jane Wanjiru" required />
          <Field label="Owner's email" type="email" value={v.email} onChange={set("email")} placeholder="jane@acme.co.ke" required />
        </div>
        <div className="grid gap-3 sm:grid-cols-3">
          <Field label="Phone (optional)" value={v.phone} onChange={set("phone")} placeholder="+254 7…" />
          <Select label="Country" value={v.country} onChange={set("country")}>
            {Object.entries(COUNTRIES).map(([c, n]) => <option key={c} value={c}>{n}</option>)}
          </Select>
          <Select label="Plan limits" value={v.plan_code} onChange={set("plan_code")}>
            {plans.filter((p) => p.is_active).map((p) => <option key={p.code} value={p.code}>{p.name}</option>)}
          </Select>
        </div>
        <label className="flex items-center gap-2.5 text-[14.5px] font-semibold">
          <input type="checkbox" className="h-5 w-5 accent-[var(--primary)]" checked={v.send_invite}
            onChange={(e) => setV((x) => ({ ...x, send_invite: e.target.checked }))} />
          Email them a link to choose a password
        </label>
        {save.isError && <p className="text-[14px] text-danger">{errorMessage(save.error)}</p>}
        <div className="flex justify-end gap-2.5">
          <Button type="button" variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" loading={save.isPending}>Create customer</Button>
        </div>
      </form>
    </Dialog>
  );
}

/* ---------- Plans and prices ---------- */

function PlanRow({ plan }: { plan: AdminPlan }) {
  const qc = useQueryClient();
  const init = () => ({
    name: plan.name, price: String(plan.price_kes_cents / 100), usd: String(plan.price_usd_cents / 100), domains: String(plan.max_domains),
    mailboxes: String(plan.max_mailboxes), storage: String(plan.storage_mb_per_mailbox / 1024),
    daily: String(plan.outbound_per_day_per_mailbox), api: String(plan.api_emails_per_month),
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
      <div className="grid gap-3 sm:grid-cols-4 xl:grid-cols-8">
        {input("name", "Name")}
        {input("usd", "Price a month", { suffix: "USD", disabled: isTrial })}
        {input("price", "Charged in", { suffix: "KES", disabled: isTrial })}
        {input("domains", "Domains")}
        {input("mailboxes", "Mailboxes")}
        {input("storage", "Storage each", { suffix: "GB" })}
        {input("daily", "Emails a day each")}
        {input("api", "API emails a month")}
      </div>
      <div className="mt-4 flex flex-wrap items-center gap-3">
        <Button disabled={!dirty} loading={save.isPending} onClick={() => save.mutate({
          name: f.name.trim(), price_kes: isTrial ? undefined : Number(f.price), price_usd: isTrial ? undefined : Number(f.usd), max_domains: Number(f.domains),
          max_mailboxes: Number(f.mailboxes), storage_mb_per_mailbox: Math.round(Number(f.storage) * 1024),
          outbound_per_day_per_mailbox: Number(f.daily), api_emails_per_month: Number(f.api),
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
  const received = items.filter((p) => p.status === "success" && p.currency === "KES").reduce((n, p) => n + p.amount_cents, 0);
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
                      <td>{paymentLabel(p)}</td>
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
                  <div className="text-[13.5px] text-muted">{formatKes(p.amount_cents, p.currency)} · {paymentLabel(p)} · {formatDate(p.paid_at ?? p.created_at)}</div>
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
      <ApiPausedCard />
    </>
  );
}

function ApiPausedCard() {
  const qc = useQueryClient();
  const list = useQuery({ queryKey: ["admin", "api-paused"], queryFn: adminApi.apiPaused });
  const resume = useMutation({
    mutationFn: adminApi.resumeApi,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin", "api-paused"] }),
  });
  const items = list.data ?? [];
  const pct = (n: number, of: number) => (of ? `${Math.round((n / of) * 100)}%` : "0%");
  return (
    <Card title="Email API" subtitle="Accounts whose API sending stopped for too many bounces or spam reports. Talk to the customer before resuming."
      actions={<Link to="/admin/email-api?tab=accounts" className="text-[14px] font-semibold">All Email API accounts</Link>}>
      {list.isLoading ? <p className="text-muted">Loading…</p> : items.length === 0 ? (
        <EmptyState title="No paused accounts" body="Over 10% bounces, or 0.5% spam reports, in 7 days pauses an account's API sending." />
      ) : (
        <ul className="m-0 list-none divide-y divide-border p-0">
          {items.map((a) => (
            <li key={a.account_id} className="flex flex-wrap items-center justify-between gap-3 py-3.5">
              <div className="min-w-0">
                <Link to={`/admin/customers/${a.account_id}`} className="text-[14.5px] font-semibold">{a.account_name}</Link>
                <div className="text-[13.5px] text-muted">paused {timeAgo(a.paused_at)}{a.reason ? ` · ${a.reason}` : ""}</div>
                <div className="text-[13px] text-muted">
                  Last 7 days: {a.sent_7d} sent · {a.bounced_7d} bounced ({pct(a.bounced_7d, a.sent_7d)}) · {a.complained_7d} spam reports
                </div>
              </div>
              <Button variant="secondary" loading={resume.isPending && resume.variables === a.account_id}
                onClick={() => resume.mutate(a.account_id)}>Resume API sending</Button>
            </li>
          ))}
        </ul>
      )}
      {resume.isError && <p className="mt-2 text-[14px] text-danger">{errorMessage(resume.error)}</p>}
    </Card>
  );
}

/* ---------- Activity ---------- */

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
                  <div className="text-[14.5px] font-semibold">{describeActivity(a.action, a.meta)}</div>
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
