import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { adminApi, type AccountApi, type AdminEmail, type AdminKey } from "@/api/admin";
import { formatKes } from "@/api/billing";
import { errorMessage } from "@/api/client";
import { InlineAlert } from "@/components/feedback/InlineAlert";
import { StatusChip, type Tone } from "@/components/feedback/StatusChip";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Dialog } from "@/components/ui/Dialog";
import { EmptyState } from "@/components/ui/EmptyState";
import { Field, Select } from "@/components/ui/Field";
import { Icon } from "@/components/ui/Icon";
import { MobileItem, MobileList } from "@/components/ui/MobileList";
import { useDebounce } from "@/hooks/useDebounce";
import { formatDate, timeAgo } from "@/lib/format";
import { EmailStatus, EVENT_LABEL } from "@/features/email-api/EmailApiPage";
import { BarChart, Kpi } from "./AdminCharts";

const TABS = [["overview", "Overview"], ["emails", "Emails"], ["accounts", "Accounts"], ["keys", "API keys"]] as const;
type Tab = (typeof TABS)[number][0];
const PAGE = 50;
const KEY = ["admin", "email-api"];

const pct = (r: number) => `${(r * 100).toFixed(r && r < 0.01 ? 2 : 1)}%`;
const n = (v: number | null | undefined) => (v ?? 0).toLocaleString();

export function AdminEmailApiPage() {
  const [params, setParams] = useSearchParams();
  const tab = (TABS.find(([t]) => t === params.get("tab"))?.[0] ?? "overview") as Tab;
  const account = params.get("account") ?? "";
  const accounts = useQuery({ queryKey: [...KEY, "accounts", ""], queryFn: () => adminApi.emailApi.accounts() });
  const accountName = accounts.data?.find((a) => a.account_id === account)?.account_name;
  const go = (t: Tab, acc?: string) => {
    const next: Record<string, string> = {};
    if (t !== "overview") next.tab = t;
    if (acc) next.account = acc;
    setParams(next);
  };
  return (
    <>
      <PageHeader title="Email API"
        subtitle="Every customer's API sending: traffic, delivery health, emails, keys and limits." />
      <nav className="-mb-2 flex gap-1 overflow-x-auto border-b border-border" role="tablist" aria-label="Email API">
        {TABS.map(([t, label]) => (
          <button key={t} type="button" role="tab" aria-selected={tab === t} onClick={() => go(t, t === "emails" || t === "keys" ? account : undefined)}
            className={`-mb-px flex-none border-b-2 px-3.5 py-2.5 text-[14.5px] font-bold ${tab === t ? "border-primary text-text" : "border-transparent text-muted hover:text-text"}`}>
            {label}
          </button>
        ))}
      </nav>
      {account && (tab === "emails" || tab === "keys") && (
        <div className="flex flex-wrap items-center gap-2 text-[14px]">
          <span className="rounded-full bg-primary-soft px-3 py-1 font-semibold text-primary-ink">
            Only {accountName ?? "one account"}
          </span>
          <button type="button" className="font-semibold text-primary hover:underline" onClick={() => go(tab)}>Show all accounts</button>
        </div>
      )}
      {tab === "overview" && <Overview onAccount={(id) => go("emails", id)} />}
      {tab === "emails" && <Emails accountId={account} />}
      {tab === "accounts" && <Accounts onOpen={(t, id) => go(t, id)} />}
      {tab === "keys" && <Keys accountId={account} />}
    </>
  );
}

/* ---------- Overview ---------- */

function Overview({ onAccount }: { onAccount: (id: string) => void }) {
  const q = useQuery({ queryKey: [...KEY, "overview"], queryFn: adminApi.emailApi.overview, refetchInterval: 30_000 });
  const o = q.data;
  if (q.isError) return <InlineAlert>{errorMessage(q.error)}</InlineAlert>;
  if (!o) return <p className="text-muted">Loading…</p>;
  const bounceTone = o.bounce_rate >= o.max_bounce_rate ? "text-danger" : o.bounce_rate >= o.max_bounce_rate / 2 ? "text-warn" : "";
  const complaintTone = o.complaint_rate >= o.max_complaint_rate ? "text-danger" : o.complaint_rate >= o.max_complaint_rate / 2 ? "text-warn" : "";
  return (
    <>
      {o.stuck > 0 && (
        <InlineAlert title={`${n(o.stuck)} ${o.stuck === 1 ? "email has" : "emails have"} been queued for over 15 minutes`}>
          The send worker or the mail server may be down. Check the worker logs and Postfix on the mail server.
        </InlineAlert>
      )}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Kpi label="Recipients today" value={n(o.recipients_today)} note={`${n(o.emails_today)} emails`} />
        <Kpi label="Waiting" value={n(o.queued + o.scheduled)}
          note={<>{n(o.queued)} queued · {n(o.scheduled)} scheduled{o.failed_24h ? <> · <span className="text-danger">{n(o.failed_24h)} failed today</span></> : null}</>} />
        <Kpi label="Bounce rate, 7 days" value={<span className={bounceTone}>{pct(o.bounce_rate)}</span>}
          note={`Pauses at ${pct(o.max_bounce_rate)} per account`} />
        <Kpi label="Spam reports, 7 days" value={<span className={complaintTone}>{pct(o.complaint_rate)}</span>}
          note={`Pauses at ${pct(o.max_complaint_rate)} per account`} />
      </div>
      <Card title="Recipients a day" subtitle={`Last 14 days · ${n(o.recipients_7d)} in the last 7, ${n(o.delivered_7d)} delivered, ${n(o.bounced_7d)} bounced`}>
        <BarChart label="Email API recipients a day, last 14 days" format={n}
          data={o.daily.map((d) => {
            const day = new Date(`${d.day}T00:00:00Z`);
            return {
              key: d.day, value: d.recipients,
              axis: day.toLocaleDateString(undefined, { day: "numeric", month: "short", timeZone: "UTC" }),
              tip: `${day.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" })} · ${n(d.delivered)} delivered, ${n(d.bounced)} bounced`,
            };
          })} />
      </Card>
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-3">
        <Kpi label="Active API keys" value={n(o.active_keys)} />
        <Kpi label="Accounts sending, 7 days" value={n(o.sending_accounts_7d)} />
        <Kpi label="Paused accounts" value={<span className={o.paused_accounts ? "text-danger" : ""}>{n(o.paused_accounts)}</span>}
          note={o.paused_accounts ? "See the Accounts tab" : "None"} />
      </div>
      <PricingCard />
      <Card title="Busiest accounts" subtitle="Last 7 days. Click one to see its emails.">
        {o.top.length === 0 ? <EmptyState title="No API sending yet" body="Accounts appear here once they create a key or send." /> : (
          <AccountTable rows={o.top} onRow={(a) => onAccount(a.account_id)} />
        )}
      </Card>
    </>
  );
}

function PricingCard() {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: [...KEY, "pricing"], queryFn: adminApi.emailApi.pricing });
  const [price, setPrice] = useState("");
  const save = useMutation({
    mutationFn: () => adminApi.emailApi.setPricing(Number(price)),
    onSuccess: (data) => { qc.setQueryData([...KEY, "pricing"], data); setPrice(""); },
  });
  const p = q.data;
  if (!p) return null;
  const next = Number(price);
  const valid = price !== "" && next > 0 && next <= 1000 && next !== p.price_per_1000_usd;
  return (
    <Card title="Price of extra emails" subtitle="What customers pay, in US dollars by card, for emails beyond their plan's monthly ones. They type an amount and get emails at this price; bought emails never expire.">
      <div className="grid gap-6 sm:grid-cols-[1fr_1fr_minmax(0,320px)]">
        <div>
          <div className="text-[13px] font-semibold text-muted">Now</div>
          <div className="text-[26px] font-extrabold tracking-[-0.02em]">{formatKes(Math.round(p.price_per_1000_usd * 100), "USD")}</div>
          <div className="text-[13px] text-muted">per 1,000 emails · buys from {formatKes(p.min_purchase_usd * 100, "USD")}</div>
        </div>
        <div>
          <div className="text-[13px] font-semibold text-muted">Sold, last 30 days</div>
          <div className="text-[26px] font-extrabold tracking-[-0.02em]">{n(p.emails_sold_30d)}</div>
          <div className="text-[13px] text-muted">emails · {formatKes(p.revenue_30d_usd_cents, "USD")}</div>
        </div>
        <form className="flex items-end gap-2" onSubmit={(e) => { e.preventDefault(); if (valid) save.mutate(); }}>
          <div className="flex-1">
            <Field label="New price per 1,000 (US$)" name="price" type="number" min={0.01} step="0.01" inputMode="decimal"
              value={price} onChange={(e) => setPrice(e.target.value)} placeholder={String(p.price_per_1000_usd)} />
          </div>
          <Button type="submit" disabled={!valid} loading={save.isPending}>Save</Button>
        </form>
      </div>
      {save.isError && <InlineAlert>{errorMessage(save.error)}</InlineAlert>}
      <p className="mb-0 mt-3 text-[13px] text-muted">A new price applies to payments started after you save. Payments already open keep the emails they were promised.</p>
    </Card>
  );
}

function Health({ a }: { a: AccountApi }) {
  if (a.paused_at) return <StatusChip tone="danger" label="Paused" />;
  if (a.bounce_rate >= 0.05 || a.complaint_rate >= 0.0025) return <StatusChip tone="warn" label="Watch" />;
  return <StatusChip tone="ok" label="Healthy" />;
}

function Month({ a }: { a: AccountApi }) {
  const full = a.monthly_allowance > 0 && a.sent_this_month / a.monthly_allowance >= 0.9;
  return (
    <span className="tabular-nums">
      <span className={full ? "font-bold text-danger" : ""}>{n(a.sent_this_month)}</span>
      <span className="text-muted"> / {n(a.monthly_allowance)}</span>
      {a.custom_limit !== null && <span className="ml-1 rounded bg-info-soft px-1.5 py-0.5 text-[11.5px] font-bold text-info" title="Set by staff">custom</span>}
    </span>
  );
}

function AccountTable({ rows, onRow, actions }:
  { rows: AccountApi[]; onRow?: (a: AccountApi) => void; actions?: (a: AccountApi) => React.ReactNode }) {
  return (
    <>
      <div className="hidden overflow-x-auto sm:block">
        <table className="data-table">
          <thead><tr><th>Account</th><th>Health</th><th>This month</th><th className="pl-4 text-right">Bought left</th><th className="pl-4 text-right">7 days</th>
            <th className="pl-4 text-right">Bounced</th><th className="pl-4 text-right">Spam</th><th className="pl-4 text-right">Keys</th><th className="pl-6">Last sent</th>
            {actions && <th />}</tr></thead>
          <tbody>
            {rows.map((a) => (
              <tr key={a.account_id} className={onRow ? "cursor-pointer hover:bg-bg" : ""} onClick={() => onRow?.(a)}>
                <td className="py-3 pr-3">
                  <Link to={`/admin/customers/${a.account_id}`} onClick={(e) => e.stopPropagation()}
                    className="font-bold text-text no-underline hover:text-primary">{a.account_name}</Link>
                  <div className="text-[13px] text-muted">{a.plan_name ?? "No plan"}</div>
                </td>
                <td><Health a={a} /></td>
                <td className="whitespace-nowrap"><Month a={a} /></td>
                <td className="pl-4 text-right tabular-nums">{n(a.bought_emails)}</td>
                <td className="pl-4 text-right tabular-nums">{n(a.recipients_7d)}</td>
                <td className={`pl-4 text-right tabular-nums ${a.bounce_rate >= 0.05 ? "font-bold text-danger" : ""}`}>{pct(a.bounce_rate)}</td>
                <td className={`pl-4 text-right tabular-nums ${a.complaint_rate >= 0.0025 ? "font-bold text-danger" : ""}`}>{pct(a.complaint_rate)}</td>
                <td className="pl-4 text-right tabular-nums">{a.keys}</td>
                <td className="whitespace-nowrap pl-6 text-muted">{a.last_sent_at ? timeAgo(a.last_sent_at) : "Never"}</td>
                {actions && <td className="whitespace-nowrap text-right" onClick={(e) => e.stopPropagation()}>{actions(a)}</td>}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <MobileList>
        {rows.map((a) => (
          <MobileItem key={a.account_id}>
            <button type="button" className="block w-full text-left" onClick={() => onRow?.(a)}>
              <div className="flex items-center justify-between gap-2">
                <span className="font-bold">{a.account_name}</span>
                <Health a={a} />
              </div>
              <div className="text-[13.5px] text-muted">This month <Month a={a} /> · {n(a.bought_emails)} bought left</div>
              <div className="text-[13px] text-muted">Bounced {pct(a.bounce_rate)} · spam {pct(a.complaint_rate)} · {a.keys} keys</div>
            </button>
            {actions && <div className="mt-2 flex flex-wrap gap-2">{actions(a)}</div>}
          </MobileItem>
        ))}
      </MobileList>
    </>
  );
}

/* ---------- Accounts ---------- */

function Accounts({ onOpen }: { onOpen: (tab: Tab, id: string) => void }) {
  const qc = useQueryClient();
  const [q, setQ] = useState("");
  const term = useDebounce(q, 300);
  const list = useQuery({ queryKey: [...KEY, "accounts", term], queryFn: () => adminApi.emailApi.accounts(term), placeholderData: (p) => p });
  const [limitFor, setLimitFor] = useState<AccountApi | null>(null);
  const [pauseFor, setPauseFor] = useState<AccountApi | null>(null);
  const [creditsFor, setCreditsFor] = useState<AccountApi | null>(null);
  const [manage, setManage] = useState<AccountApi | null>(null);
  const then = (f: (a: AccountApi) => void) => () => { const a = manage!; setManage(null); f(a); };
  const resume = useMutation({
    mutationFn: adminApi.emailApi.resume,
    onSuccess: () => { void qc.invalidateQueries({ queryKey: KEY }); void qc.invalidateQueries({ queryKey: ["admin", "api-paused"] }); },
  });
  const rows = list.data ?? [];
  return (
    <Card>
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <div className="relative w-full max-w-[420px]">
          <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted"><Icon name="search" size={18} /></span>
          <input type="search" value={q} onChange={(e) => setQ(e.target.value)} className="input w-full pl-10"
            placeholder="Search accounts" aria-label="Search accounts" />
        </div>
        <span className="text-[13.5px] text-muted">Accounts with an API key, an email sent, a pause or a custom limit.</span>
      </div>
      {resume.isError && <InlineAlert>{errorMessage(resume.error)}</InlineAlert>}
      {list.isLoading ? <p className="text-muted">Loading…</p> : rows.length === 0 ? (
        <EmptyState title="No accounts found" body={term ? "Try another search." : "No customer has used the Email API yet."} />
      ) : (
        <AccountTable rows={rows} onRow={(a) => onOpen("emails", a.account_id)} actions={(a) => (
          <Button variant="secondary" onClick={() => setManage(a)}>Manage</Button>
        )} />
      )}
      {rows.some((a) => a.paused_at) && (
        <ul className="m-0 mt-4 list-none p-0 text-[13.5px] text-muted">
          {rows.filter((a) => a.paused_at).map((a) => (
            <li key={a.account_id}><b className="text-text">{a.account_name}</b> paused {timeAgo(a.paused_at!)}: {a.paused_reason}</li>
          ))}
        </ul>
      )}
      <LimitDialog account={limitFor} onClose={() => setLimitFor(null)} />
      <PauseDialog account={pauseFor} onClose={() => setPauseFor(null)} />
      <CreditsDialog account={creditsFor} onClose={() => setCreditsFor(null)} />
      {manage && (
        <Dialog open onClose={() => setManage(null)} title={manage.account_name}>
          <dl className="m-0 mb-4 grid grid-cols-2 gap-x-4 gap-y-2 text-[14px]">
            <dt className="text-muted">This month</dt><dd className="m-0"><Month a={manage} /></dd>
            <dt className="text-muted">Bought emails left</dt><dd className="m-0 tabular-nums">{n(manage.bought_emails)}</dd>
            <dt className="text-muted">Last 7 days</dt><dd className="m-0">{n(manage.recipients_7d)} · {pct(manage.bounce_rate)} bounced · {pct(manage.complaint_rate)} spam</dd>
            {manage.paused_at && <><dt className="text-muted">Paused</dt><dd className="m-0 text-danger">{manage.paused_reason}</dd></>}
          </dl>
          <div className="flex flex-col gap-2">
            <Button variant="secondary" onClick={then(setCreditsFor)}>Add or take back bought emails</Button>
            <Button variant="secondary" onClick={then(setLimitFor)}>Change included emails a month</Button>
            <Button variant="secondary" onClick={then((a) => onOpen("emails", a.account_id))}>See their emails</Button>
            <Button variant="secondary" onClick={then((a) => onOpen("keys", a.account_id))}>See their API keys</Button>
            {manage.paused_at
              ? <Button variant="soft" loading={resume.isPending} onClick={then((a) => resume.mutate(a.account_id))}>Resume API sending</Button>
              : <Button variant="danger-outline" onClick={then(setPauseFor)}>Pause API sending</Button>}
          </div>
        </Dialog>
      )}
    </Card>
  );
}

function LimitDialog({ account, onClose }: { account: AccountApi | null; onClose: () => void }) {
  const qc = useQueryClient();
  const [value, setValue] = useState("");
  const [shownFor, setShownFor] = useState<string | null>(null);
  if (account && shownFor !== account.account_id) {
    setShownFor(account.account_id);
    setValue(account.custom_limit === null ? "" : String(account.custom_limit));
  }
  const save = useMutation({
    mutationFn: (limit: number | null) => adminApi.emailApi.setLimit(account!.account_id, limit),
    onSuccess: () => { void qc.invalidateQueries({ queryKey: KEY }); onClose(); },
  });
  if (!account) return null;
  const planLimit = account.custom_limit === null ? account.monthly_allowance : null;
  const submit = (e: FormEvent) => {
    e.preventDefault();
    save.mutate(value.trim() === "" ? null : Number(value));
  };
  return (
    <Dialog open onClose={onClose} title={`Monthly emails for ${account.account_name}`}>
      <form onSubmit={submit} className="flex flex-col gap-4">
        <p className="m-0 text-[14.5px] text-muted">
          Emails this account gets free each calendar month, before its bought emails are used. Leave it empty to use
          the plan's{planLimit !== null ? ` (${n(planLimit)} now)` : ""}.
        </p>
        <Field label="Included emails a month" name="monthly_limit" type="number" min={0} max={10000000} inputMode="numeric"
          value={value} onChange={(e) => setValue(e.target.value)} placeholder="Plan's number" />
        {save.isError && <InlineAlert>{errorMessage(save.error)}</InlineAlert>}
        <div className="flex flex-wrap justify-end gap-2">
          {account.custom_limit !== null && (
            <Button type="button" variant="secondary" loading={save.isPending && save.variables === null}
              onClick={() => save.mutate(null)}>Use the plan's</Button>
          )}
          <Button type="button" variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" loading={save.isPending && save.variables !== null}>Save</Button>
        </div>
      </form>
    </Dialog>
  );
}

function CreditsDialog({ account, onClose }: { account: AccountApi | null; onClose: () => void }) {
  const qc = useQueryClient();
  const [emails, setEmails] = useState("");
  const [note, setNote] = useState("");
  const [take, setTake] = useState(false);
  const save = useMutation({
    mutationFn: () => adminApi.emailApi.addCredits(account!.account_id, (take ? -1 : 1) * Number(emails), note.trim()),
    onSuccess: () => { void qc.invalidateQueries({ queryKey: KEY }); setEmails(""); setNote(""); setTake(false); onClose(); },
  });
  if (!account) return null;
  const count = Number(emails);
  const valid = Number.isInteger(count) && count > 0 && note.trim().length >= 3 && (!take || count <= account.bought_emails);
  return (
    <Dialog open onClose={onClose} title={`Bought emails for ${account.account_name}`}>
      <form onSubmit={(e) => { e.preventDefault(); if (valid) save.mutate(); }} className="flex flex-col gap-4">
        <p className="m-0 text-[14.5px] text-muted">
          They have <b className="text-text">{n(account.bought_emails)}</b> bought emails. Add some as a gift or for a
          payment taken outside Paystack, or take some back.
        </p>
        <div className="flex gap-2" role="radiogroup" aria-label="Add or take back">
          {[[false, "Add emails"], [true, "Take back"]].map(([t, label]) => (
            <button key={String(t)} type="button" role="radio" aria-checked={take === t} onClick={() => setTake(t as boolean)}
              className={`rounded-full border px-3.5 py-1.5 text-[14px] font-semibold ${take === t ? "border-primary bg-primary-soft text-primary-ink" : "border-border"}`}>
              {label as string}
            </button>
          ))}
        </div>
        <Field label="Emails" name="emails" type="number" min={1} inputMode="numeric" value={emails}
          onChange={(e) => setEmails(e.target.value)}
          error={take && count > account.bought_emails ? `They only have ${n(account.bought_emails)}.` : undefined} />
        <Field label="Note (for the activity log)" name="note" value={note} onChange={(e) => setNote(e.target.value)}
          placeholder="e.g. Paid $10 by bank transfer" maxLength={300} />
        {save.isError && <InlineAlert>{errorMessage(save.error)}</InlineAlert>}
        <div className="flex justify-end gap-2">
          <Button type="button" variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" variant={take ? "danger" : "primary"} disabled={!valid} loading={save.isPending}>
            {take ? "Take back" : "Add"} {valid ? n(count) : ""} emails
          </Button>
        </div>
      </form>
    </Dialog>
  );
}

function PauseDialog({ account, onClose }: { account: AccountApi | null; onClose: () => void }) {
  const qc = useQueryClient();
  const [reason, setReason] = useState("");
  const pause = useMutation({
    mutationFn: () => adminApi.emailApi.pause(account!.account_id, reason.trim()),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: KEY });
      void qc.invalidateQueries({ queryKey: ["admin", "api-paused"] });
      setReason(""); onClose();
    },
  });
  if (!account) return null;
  return (
    <Dialog open onClose={onClose} title={`Pause API sending for ${account.account_name}?`}>
      <form onSubmit={(e) => { e.preventDefault(); pause.mutate(); }} className="flex flex-col gap-4">
        <p className="m-0 text-[14.5px] text-muted">
          New API requests are refused and scheduled emails won't go out. Mailboxes keep working. The owner gets an
          email with the reason below.
        </p>
        <Field label="Reason (the customer sees this)" name="reason" required minLength={3} maxLength={300}
          value={reason} onChange={(e) => setReason(e.target.value)} placeholder="e.g. Sending to a bought list" />
        {pause.isError && <InlineAlert>{errorMessage(pause.error)}</InlineAlert>}
        <div className="flex justify-end gap-2">
          <Button type="button" variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" variant="danger" loading={pause.isPending} disabled={reason.trim().length < 3}>Pause sending</Button>
        </div>
      </form>
    </Dialog>
  );
}

/* ---------- Emails ---------- */

const STATUS_FILTERS = [["", "All statuses"], ["queued", "Queued"], ["scheduled", "Scheduled"], ["sent", "Sent"],
  ["failed", "Failed"], ["canceled", "Canceled"]];

function Emails({ accountId }: { accountId: string }) {
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(0);
  const [open, setOpen] = useState<AdminEmail | null>(null);
  const term = useDebounce(q, 300);
  const list = useQuery({
    queryKey: [...KEY, "messages", accountId, status, term, page],
    queryFn: () => adminApi.emailApi.messages({ account_id: accountId || undefined, status: status || undefined,
      q: term || undefined, limit: PAGE, offset: page * PAGE }),
    placeholderData: (p) => p, refetchInterval: 30_000,
  });
  const items = list.data?.items ?? [];
  const total = list.data?.total ?? 0;
  return (
    <Card>
      <div className="mb-4 flex flex-wrap items-end gap-3">
        <div className="relative w-full max-w-[420px]">
          <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted"><Icon name="search" size={18} /></span>
          <input type="search" value={q} onChange={(e) => { setQ(e.target.value); setPage(0); }} className="input w-full pl-10"
            placeholder="Subject, sender, recipient or email id" aria-label="Search emails" />
        </div>
        <div className="w-[180px]">
          <Select label="Status" hideLabel value={status} onChange={(e) => { setStatus(e.target.value); setPage(0); }}>
            {STATUS_FILTERS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </Select>
        </div>
        {list.isFetching && <span className="pb-2.5 text-[13px] text-muted">Loading…</span>}
      </div>
      {list.isLoading ? <p className="text-muted">Loading…</p> : items.length === 0 ? (
        <EmptyState title="No emails found" body={term || status || accountId ? "Try another search or filter." : "Emails sent through the API appear here."} />
      ) : (
        <>
          <div className="hidden overflow-x-auto sm:block">
            <table className="data-table">
              <thead><tr><th>Email</th><th>Account</th><th>Status</th><th className="text-right">To</th><th>Sent</th></tr></thead>
              <tbody>
                {items.map((m) => (
                  <tr key={m.id} className="cursor-pointer hover:bg-bg" onClick={() => setOpen(m)}>
                    <td className="max-w-[360px] py-3 pr-3">
                      <div className="truncate font-semibold">{m.subject}</div>
                      <div className="truncate text-[13px] text-muted">{m.from_email} → {m.to.join(", ")}</div>
                    </td>
                    <td className="text-[14px]">{m.account_name}</td>
                    <td><EmailStatus email={m} /></td>
                    <td className="text-right tabular-nums">{m.recipients}</td>
                    <td className="whitespace-nowrap text-muted" title={new Date(m.created_at).toLocaleString()}>{timeAgo(m.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <MobileList>
            {items.map((m) => (
              <MobileItem key={m.id}>
                <button type="button" className="block w-full text-left" onClick={() => setOpen(m)}>
                  <div className="flex items-center justify-between gap-2">
                    <span className="min-w-0 truncate font-bold">{m.subject}</span>
                    <EmailStatus email={m} />
                  </div>
                  <div className="truncate text-[13.5px] text-muted">{m.account_name} · {m.from_email}</div>
                  <div className="text-[13px] text-muted">{m.recipients} recipients · {timeAgo(m.created_at)}</div>
                </button>
              </MobileItem>
            ))}
          </MobileList>
          {total > PAGE && (
            <div className="mt-4 flex items-center justify-between text-[14px] text-muted">
              <span>{page * PAGE + 1}–{Math.min(total, (page + 1) * PAGE)} of {n(total)}</span>
              <div className="flex gap-2">
                <Button variant="secondary" disabled={page === 0} onClick={() => setPage(page - 1)}>Previous</Button>
                <Button variant="secondary" disabled={(page + 1) * PAGE >= total} onClick={() => setPage(page + 1)}>Next</Button>
              </div>
            </div>
          )}
        </>
      )}
      <EmailDialog email={open} onClose={() => setOpen(null)} />
    </Card>
  );
}

function EmailDialog({ email, onClose }: { email: AdminEmail | null; onClose: () => void }) {
  const detail = useQuery({ queryKey: [...KEY, "message", email?.id], queryFn: () => adminApi.emailApi.message(email!.id), enabled: !!email });
  if (!email) return null;
  const m = detail.data ?? email;
  const events = detail.data?.events ?? [];
  const rows: [string, string][] = [
    ["Account", m.account_name],
    ["From", m.from_name ? `${m.from_name} <${m.from_email}>` : m.from_email],
    ["To", [...m.to, ...m.cc.map((c) => `cc ${c}`), ...m.bcc.map((b) => `bcc ${b}`)].join(", ")],
    ...(m.suppressed?.length ? [["Skipped (suppressed)", m.suppressed.join(", ")] as [string, string]] : []),
    ["Accepted", new Date(m.created_at).toLocaleString()],
    ...(m.scheduled_at ? [["Scheduled for", new Date(m.scheduled_at).toLocaleString()] as [string, string]] : []),
    ...(m.sent_at ? [["Handed to mail server", new Date(m.sent_at).toLocaleString()] as [string, string]] : []),
    ...(m.template ? [["Template", m.template] as [string, string]] : []),
    ...(m.tags.length ? [["Tags", m.tags.join(", ")] as [string, string]] : []),
    ["Email id", m.id],
  ];
  return (
    <Dialog open onClose={onClose} title={m.subject}>
      <div className="mb-3"><EmailStatus email={m} /></div>
      {m.error && <InlineAlert title="Why it failed">{m.error}</InlineAlert>}
      <dl className="m-0 text-[14px]">
        {rows.map(([k, v]) => (
          <div key={k} className="flex gap-3 border-t border-border py-2 first:border-t-0">
            <dt className="w-[150px] flex-none text-muted">{k}</dt>
            <dd className="m-0 min-w-0 break-all">{v}</dd>
          </div>
        ))}
      </dl>
      <h3 className="mb-1 mt-4 text-[13.5px] font-semibold text-muted">Delivery events</h3>
      {detail.isLoading ? <p className="text-[14px] text-muted">Loading…</p> : events.length === 0 ? (
        <p className="m-0 text-[14px] text-muted">None yet.</p>
      ) : (
        <ul className="m-0 list-none rounded-xl border border-border p-0">
          {events.map((e, i) => {
            const [tone, label] = EVENT_LABEL[e.type] ?? (["neutral", e.type] as [Tone, string]);
            return (
              <li key={i} className="border-t border-border px-3 py-2 first:border-t-0">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="break-all font-mono text-[13px]">{e.recipient}</span>
                  <span className="flex items-center gap-2">
                    <span className="text-[12.5px] text-muted">{new Date(e.created_at).toLocaleTimeString()}</span>
                    <StatusChip tone={tone} label={label} dot={false} />
                  </span>
                </div>
                {e.detail && <div className="mt-1 text-[12.5px] text-muted">{e.status_code ? `${e.status_code} · ` : ""}{e.detail}</div>}
              </li>
            );
          })}
        </ul>
      )}
      <div className="mt-4 flex justify-end"><Button variant="secondary" onClick={onClose}>Close</Button></div>
    </Dialog>
  );
}

/* ---------- Keys ---------- */

function Keys({ accountId }: { accountId: string }) {
  const qc = useQueryClient();
  const [revoked, setRevoked] = useState(false);
  const [confirm, setConfirm] = useState<AdminKey | null>(null);
  const list = useQuery({
    queryKey: [...KEY, "keys", accountId, revoked],
    queryFn: () => adminApi.emailApi.keys({ account_id: accountId || undefined, include_revoked: revoked }),
  });
  const revoke = useMutation({
    mutationFn: adminApi.emailApi.revokeKey,
    onSuccess: () => { void qc.invalidateQueries({ queryKey: KEY }); setConfirm(null); },
  });
  const items = list.data ?? [];
  const status = (k: AdminKey) => k.revoked_at ? <StatusChip tone="neutral" label="Revoked" /> : <StatusChip tone="ok" label="Active" />;
  return (
    <Card>
      <label className="mb-4 flex w-fit items-center gap-2 text-[14px] font-semibold">
        <input type="checkbox" checked={revoked} onChange={(e) => setRevoked(e.target.checked)} /> Show revoked keys
      </label>
      {list.isLoading ? <p className="text-muted">Loading…</p> : items.length === 0 ? (
        <EmptyState title="No API keys" body={accountId ? "This account has no keys." : "No customer has created a key yet."} />
      ) : (
        <>
          <div className="hidden overflow-x-auto sm:block">
            <table className="data-table">
              <thead><tr><th>Key</th><th>Account</th><th>Status</th><th>Last used</th><th className="text-right">Sent, 7 days</th><th className="text-right">All time</th><th className="pl-6">Allowed IPs</th><th>Created</th><th /></tr></thead>
              <tbody>
                {items.map((k) => (
                  <tr key={k.id}>
                    <td className="py-3 pr-3">
                      <div className="font-semibold">{k.name}</div>
                      <div className="font-mono text-[12.5px] text-muted">{k.prefix}…</div>
                    </td>
                    <td><Link to={`/admin/customers/${k.account_id}`} className="text-text no-underline hover:text-primary">{k.account_name}</Link></td>
                    <td>{status(k)}</td>
                    <td className="text-muted">{k.last_used_at ? <>{timeAgo(k.last_used_at)}{k.last_used_ip && <div className="font-mono text-[12px]">from {k.last_used_ip}</div>}</> : "Never"}</td>
                    <td className="text-right tabular-nums">{n(k.emails_7d)}<div className="text-[12px] text-muted">{n(k.recipients_7d)} recipients</div></td>
                    <td className="text-right tabular-nums">{n(k.emails_total)}</td>
                    <td className="pl-6 font-mono text-[12.5px]">{k.allowed_ips.length ? k.allowed_ips.join(", ") : <span className="font-sans text-[13.5px] text-warn">Any</span>}</td>
                    <td className="text-muted">{formatDate(k.created_at)}{k.created_by_email && <div className="text-[12px]">by {k.created_by_email}</div>}</td>
                    <td className="text-right">{!k.revoked_at && <Button variant="danger-outline" onClick={() => setConfirm(k)}>Revoke</Button>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <MobileList>
            {items.map((k) => (
              <MobileItem key={k.id}>
                <div className="flex items-center justify-between gap-2">
                  <span className="font-bold">{k.name} <span className="font-mono text-[12.5px] font-normal text-muted">{k.prefix}…</span></span>
                  {status(k)}
                </div>
                <div className="text-[13.5px] text-muted">{k.account_name} · last used {k.last_used_at ? `${timeAgo(k.last_used_at)}${k.last_used_ip ? ` from ${k.last_used_ip}` : ""}` : "never"}</div>
                <div className="text-[13px] text-muted">{n(k.emails_7d)} emails in 7 days · {n(k.emails_total)} all time{k.created_by_email ? ` · made by ${k.created_by_email}` : ""}</div>
                {!k.revoked_at && <div className="mt-2"><Button variant="danger-outline" onClick={() => setConfirm(k)}>Revoke</Button></div>}
              </MobileItem>
            ))}
          </MobileList>
        </>
      )}
      {confirm && (
        <Dialog open onClose={() => setConfirm(null)} title={`Revoke “${confirm.name}”?`}>
          <p className="mt-0 text-[14.5px] text-muted">
            {confirm.account_name}'s app will get 401 errors on every request that uses {confirm.prefix}… straight away.
            This can't be undone; they would need to create a new key.
          </p>
          {revoke.isError && <InlineAlert>{errorMessage(revoke.error)}</InlineAlert>}
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setConfirm(null)}>Cancel</Button>
            <Button variant="danger" loading={revoke.isPending} onClick={() => revoke.mutate(confirm.id)}>Revoke key</Button>
          </div>
        </Dialog>
      )}
    </Card>
  );
}
