import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent, type ReactNode } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import {
  adminApi, COUNTRIES, countryName, describeActivity, MANUAL_CHANNEL, methodLabel,
  type AdminAccountDetail, type AdminMailbox, type AdminMember,
} from "@/api/admin";
import { formatKes, paymentLabel } from "@/api/billing";
import { errorMessage } from "@/api/client";
import { Avatar } from "@/components/ui/Avatar";
import { Button } from "@/components/ui/Button";
import { Card, KeyValue } from "@/components/ui/Card";
import { CopyField } from "@/components/ui/CopyField";
import { Dialog } from "@/components/ui/Dialog";
import { Field, Select } from "@/components/ui/Field";
import { Icon } from "@/components/ui/Icon";
import { formatDate, timeAgo } from "@/lib/format";
import { PaymentChip, StatusChip } from "./AdminLayout";
import { formatStorage } from "./AdminPages";

type Action = "time" | "plan" | "suspend" | "restore" | "edit" | "close" | "reopen" | null;
const TABS = ["overview", "people", "domains", "mailboxes", "billing", "activity", "notes"] as const;
type Tab = (typeof TABS)[number];

export function AdminCustomerPage() {
  const { id = "" } = useParams();
  const qc = useQueryClient();
  const [params, setParams] = useSearchParams();
  const tab = (TABS as readonly string[]).includes(params.get("tab") ?? "") ? params.get("tab") as Tab : "overview";
  const q = useQuery({ queryKey: ["admin", "account", id], queryFn: () => adminApi.account(id) });
  const plans = useQuery({ queryKey: ["admin", "plans"], queryFn: adminApi.plans }).data?.plans ?? [];
  const [action, setAction] = useState<Action>(null);
  const done = (data: AdminAccountDetail) => {
    qc.setQueryData(["admin", "account", id], data);
    qc.invalidateQueries({ queryKey: ["admin", "accounts"] });
    qc.invalidateQueries({ queryKey: ["admin", "overview"] });
    qc.invalidateQueries({ queryKey: ["admin", "account-activity", id] });
    setAction(null);
  };

  const d = q.data;
  if (q.isLoading) return <p className="text-muted">Loading…</p>;
  if (!d) return <p className="text-danger">{errorMessage(q.error)}</p>;
  const a = d.account;
  const suspended = a.status === "suspended";
  const closed = a.status === "closed";
  const owner = d.members.find((m) => m.user_id === d.profile.owner_user_id);
  const daysLeft = a.paid_until ? Math.ceil((new Date(a.paid_until).getTime() - Date.now()) / 86_400_000) : null;
  const counts: Partial<Record<Tab, number>> = {
    people: d.members.length, domains: d.domains.length, mailboxes: d.mailboxes.filter((m) => !m.purge_after).length,
    notes: d.notes.length,
  };
  const go = (t: Tab) => setParams(t === "overview" ? {} : { tab: t });

  return (
    <>
      <div className="text-[14px]"><Link to="/admin/customers" className="font-semibold text-muted no-underline hover:text-text">← Customers</Link></div>

      <section className="card flex flex-col gap-5">
        <div className="flex flex-wrap items-start gap-4">
          <Avatar name={a.name} keyFor={a.id} size={60} />
          <div className="min-w-0 flex-1">
            <h1 className="flex flex-wrap items-center gap-2.5 text-[26px] font-extrabold tracking-[-0.02em]">
              {a.name} <StatusChip status={a.status} />
              <span className="rounded-full bg-bg px-2.5 py-0.5 text-[12.5px] font-bold text-muted">{a.plan_name ?? "No plan"}</span>
            </h1>
            <p className="mt-1 text-[14.5px] text-muted">
              {a.owner_name ? `${a.owner_name} · ` : ""}{a.owner_email}
              {a.country ? ` · ${countryName(a.country)}` : ""} · joined {formatDate(a.created_at)}
              {a.last_login_at ? ` · last sign-in ${timeAgo(a.last_login_at)}` : " · never signed in"}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button onClick={() => setAction("time")} disabled={closed}><Icon name="plus" size={18} /> Add paid time</Button>
            <Button variant="secondary" onClick={() => setAction("plan")}>Change plan</Button>
            <Button variant="secondary" onClick={() => setAction("edit")}>Edit details</Button>
            {!closed && (suspended
              ? <Button variant="secondary" onClick={() => setAction("restore")}>Lift suspension</Button>
              : <Button variant="danger-outline" onClick={() => setAction("suspend")}>Suspend</Button>)}
            {closed
              ? <Button variant="secondary" onClick={() => setAction("reopen")}>Reopen account</Button>
              : <Button variant="danger-outline" onClick={() => setAction("close")}>Close account</Button>}
          </div>
        </div>

        <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5">
          <Metric label="Paid until" value={formatDate(a.paid_until) || "None"}
            note={daysLeft === null ? "" : daysLeft < 0 ? `ended ${-daysLeft} days ago` : `${daysLeft} days left`}
            tone={daysLeft !== null && daysLeft < 0 ? "text-danger" : daysLeft !== null && daysLeft <= 3 ? "text-warn" : undefined} />
          <Metric label="Domains" value={`${a.domains}${d.limits ? ` / ${d.limits.max_domains}` : ""}`}
            bar={d.limits ? a.domains / d.limits.max_domains : undefined} />
          <Metric label="Mailboxes" value={`${a.mailboxes}${d.limits ? ` / ${d.limits.max_mailboxes}` : ""}`}
            bar={d.limits ? a.mailboxes / d.limits.max_mailboxes : undefined} />
          <Metric label="Storage used" value={formatStorage(d.totals.storage_used_mb)}
            note={d.totals.storage_quota_mb ? `of ${formatStorage(d.totals.storage_quota_mb)} given` : ""}
            bar={d.totals.storage_quota_mb ? d.totals.storage_used_mb / d.totals.storage_quota_mb : undefined} />
          <Metric label="Paid to date" value={formatKes(d.totals.lifetime_revenue_cents, "USD")}
            note={`${d.totals.payments_success} ${d.totals.payments_success === 1 ? "payment" : "payments"}`} />
        </div>
      </section>

      {suspended && <Banner tone="danger"><b>Suspended.</b> Their mailboxes cannot send and they cannot add domains or mailboxes. Paying does not lift this; only an admin can.</Banner>}
      {closed && <Banner tone="neutral"><b>Closed {formatDate(d.profile.closed_at)}.</b> Mailboxes are switched off and nothing can send. No mail or data was deleted; reopening turns them back on.</Banner>}

      <nav className="-mb-2 flex gap-1 overflow-x-auto border-b border-border" role="tablist">
        {TABS.map((t) => (
          <button key={t} type="button" role="tab" aria-selected={tab === t} onClick={() => go(t)}
            className={`-mb-px flex-none border-b-2 px-3.5 py-2.5 text-[14.5px] font-bold capitalize ${tab === t ? "border-primary text-text" : "border-transparent text-muted hover:text-text"}`}>
            {t}{counts[t] !== undefined && <span className="ml-1.5 rounded-full bg-bg px-1.5 text-[12px] text-muted">{counts[t]}</span>}
          </button>
        ))}
      </nav>

      {tab === "overview" && <OverviewTab d={d} owner={owner} onEdit={() => setAction("edit")} go={go} onDone={done} id={id} />}
      {tab === "people" && <PeopleTab d={d} id={id} onDone={done} />}
      {tab === "domains" && <DomainsTab d={d} id={id} onDone={done} />}
      {tab === "mailboxes" && <MailboxesTab d={d} id={id} onDone={done} />}
      {tab === "billing" && <BillingTab d={d} />}
      {tab === "activity" && <ActivityTab id={id} />}
      {tab === "notes" && <NotesTab d={d} id={id} onDone={done} />}

      <AddTimeDialog open={action === "time"} onClose={() => setAction(null)} id={id} current={a.plan_code ?? "starter"}
        plans={plans.map((p) => [p.code, p.name, p.price_usd_cents])} onDone={done} />
      <ChangePlanDialog open={action === "plan"} onClose={() => setAction(null)} id={id} current={a.plan_code ?? ""}
        plans={plans.map((p) => [p.code, p.name])} onDone={done} />
      <SuspendDialog open={action === "suspend"} onClose={() => setAction(null)} id={id} name={a.name} onDone={done} />
      <RestoreDialog open={action === "restore"} onClose={() => setAction(null)} id={id} name={a.name} onDone={done} />
      {action === "edit" && <EditDialog onClose={() => setAction(null)} id={id} d={d} owner={owner} onDone={done} />}
      <CloseDialog open={action === "close"} onClose={() => setAction(null)} id={id} name={a.name} onDone={done} />
      <ReopenDialog open={action === "reopen"} onClose={() => setAction(null)} id={id} name={a.name} onDone={done} />
    </>
  );
}

function Metric({ label, value, note, tone, bar }: { label: string; value: ReactNode; note?: string; tone?: string; bar?: number }) {
  return (
    <div className="rounded-[14px] bg-bg px-4 py-3">
      <div className="text-[12.5px] font-semibold text-muted">{label}</div>
      <div className={`mt-0.5 text-[19px] font-extrabold tabular-nums ${tone ?? "text-text"}`}>{value}</div>
      {bar !== undefined && (
        <div className="mt-1.5 h-1.5 rounded-full bg-border">
          <div className={`h-1.5 rounded-full ${bar >= 0.9 ? "bg-danger" : bar >= 0.75 ? "bg-warn" : "bg-primary"}`}
            style={{ width: `${Math.min(100, Math.max(bar > 0 ? 4 : 0, bar * 100))}%` }} />
        </div>
      )}
      {note && <div className={`mt-0.5 text-[12.5px] ${tone ?? "text-muted"}`}>{note}</div>}
    </div>
  );
}

function Banner({ tone, children }: { tone: "danger" | "neutral"; children: ReactNode }) {
  return (
    <div className={`rounded-[14px] border px-5 py-3 text-[14.5px] ${tone === "danger" ? "border-danger-border bg-danger-soft text-danger" : "border-border bg-neutral-soft text-text"}`}>
      {children}
    </div>
  );
}

type TabProps = { d: AdminAccountDetail; id: string; onDone: (d: AdminAccountDetail) => void };

/* ---------- Overview ---------- */

function OverviewTab({ d, owner, onEdit, go, onDone, id }: TabProps & { owner?: AdminMember; onEdit: () => void; go: (t: Tab) => void }) {
  const a = d.account;
  const activity = useQuery({ queryKey: ["admin", "account-activity", id], queryFn: () => adminApi.accountActivity(id) });
  return (
    <div className="grid gap-[22px] xl:grid-cols-3">
      <Card title="Details" actions={<Button variant="ghost" onClick={onEdit}>Edit</Button>} className="xl:col-span-2">
        <div className="grid gap-x-8 md:grid-cols-2">
          <div>
            <KeyValue label="Account name">{a.name}</KeyValue>
            <KeyValue label="Owner">{a.owner_name ?? "Not given"}</KeyValue>
            <KeyValue label="Owner email">
              <span className="[overflow-wrap:anywhere]">{a.owner_email}</span>
              {owner && !owner.email_verified && <span className="ml-1.5 text-[12.5px] font-bold text-warn">not confirmed</span>}
            </KeyValue>
            <KeyValue label="Phone">{owner?.phone ?? "Not given"}</KeyValue>
            <KeyValue label="Billing email"><span className="[overflow-wrap:anywhere]">{d.profile.billing_email ?? "Same as owner"}</span></KeyValue>
          </div>
          <div>
            <KeyValue label="Country">{countryName(d.profile.country) || "Not given"}</KeyValue>
            <KeyValue label="Pays in">{d.profile.currency}</KeyValue>
            <KeyValue label="Joined">{formatDate(a.created_at)}</KeyValue>
            <KeyValue label="Trial ends">{formatDate(d.profile.trial_ends_at) || "None"}</KeyValue>
            <KeyValue label="Account ID"><span className="font-mono text-[12.5px]">{a.id}</span></KeyValue>
          </div>
        </div>
      </Card>
      <Card title="Plan limits" subtitle={a.plan_name ?? "No plan"}>
        {d.limits ? (<>
          <KeyValue label="Domains">{d.limits.max_domains}</KeyValue>
          <KeyValue label="Mailboxes">{d.limits.max_mailboxes}</KeyValue>
          <KeyValue label="Storage per mailbox">{formatStorage(d.limits.storage_mb_per_mailbox)}</KeyValue>
          <KeyValue label="Emails per mailbox a day">{d.limits.outbound_per_day_per_mailbox.toLocaleString()}</KeyValue>
        </>) : <p className="text-[14px] text-muted">No plan set.</p>}
      </Card>
      <Card title="Recent activity" actions={<Button variant="ghost" onClick={() => go("activity")}>See all</Button>} className="xl:col-span-2">
        <ActivityList items={(activity.data ?? []).slice(0, 6)} loading={activity.isLoading} />
      </Card>
      <Card title="Notes" actions={<Button variant="ghost" onClick={() => go("notes")}>All notes</Button>}>
        <NoteForm id={id} onDone={onDone} compact />
        <NoteList d={d} id={id} onDone={onDone} limit={3} />
      </Card>
    </div>
  );
}

/* ---------- People ---------- */

function PeopleTab({ d, id, onDone }: TabProps) {
  const [msg, setMsg] = useState<string | null>(null);
  const link = useMutation({ mutationFn: (u: AdminMember) => adminApi.loginLink(id, u.user_id),
    onSuccess: (_, u) => setMsg(`Sign-in link sent to ${u.email}. It works for 7 days.`) });
  const out = useMutation({ mutationFn: (u: AdminMember) => adminApi.signOut(id, u.user_id),
    onSuccess: (_, u) => setMsg(`${u.email} is signed out on every device.`) });
  const active = useMutation({ mutationFn: (u: AdminMember) => adminApi.memberActive(id, u.user_id, !u.is_active), onSuccess: onDone });
  const err = link.error ?? out.error ?? active.error;
  return (
    <Card title="People" subtitle="Everyone who can sign in to this account">
      {msg && <p className="mb-3 rounded-xl bg-ok-soft px-4 py-2.5 text-[14px] font-semibold text-ok">{msg}</p>}
      {err && <p className="mb-3 text-[14px] text-danger">{errorMessage(err)}</p>}
      <ul className="m-0 list-none divide-y divide-border p-0">
        {d.members.map((m) => (
          <li key={m.user_id} className="flex flex-wrap items-center gap-4 py-4">
            <Avatar name={m.full_name || m.email} keyFor={m.user_id} size={42} />
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2 text-[15px] font-bold">
                {m.full_name || m.email}
                <Badge tone="bg-bg text-muted">{m.role[0].toUpperCase() + m.role.slice(1)}</Badge>
                {!m.email_verified && <Badge tone="bg-warn-soft text-warn">Email not confirmed</Badge>}
                {m.two_step && <Badge tone="bg-ok-soft text-ok">Two-step on</Badge>}
                {!m.is_active && <Badge tone="bg-danger-soft text-danger">Sign-in off</Badge>}
                {m.is_platform_admin && <Badge tone="bg-[#FFF4D6] text-[#8A5A00]">KitoMail admin</Badge>}
              </div>
              <div className="text-[13.5px] text-muted">
                {m.email}{m.phone ? ` · ${m.phone}` : ""} · added {formatDate(m.created_at)} · last sign-in {m.last_login_at ? timeAgo(m.last_login_at) : "never"}
              </div>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button variant="secondary" disabled={!m.is_active} loading={link.isPending && link.variables?.user_id === m.user_id}
                onClick={() => link.mutate(m)}>Email sign-in link</Button>
              <Button variant="secondary" loading={out.isPending && out.variables?.user_id === m.user_id}
                onClick={() => out.mutate(m)}>Sign out everywhere</Button>
              <Button variant={m.is_active ? "danger-outline" : "secondary"} loading={active.isPending && active.variables?.user_id === m.user_id}
                onClick={() => active.mutate(m)}>{m.is_active ? "Turn off sign-in" : "Turn on sign-in"}</Button>
            </div>
          </li>
        ))}
      </ul>
    </Card>
  );
}

function Badge({ tone, children }: { tone: string; children: ReactNode }) {
  return <span className={`rounded-full px-2 py-0.5 text-[11.5px] font-bold ${tone}`}>{children}</span>;
}

/* ---------- Domains ---------- */

const DOMAIN_TONE: Record<string, string> = {
  active: "bg-ok-soft text-ok", degraded: "bg-warn-soft text-warn", error: "bg-danger-soft text-danger",
  suspended: "bg-danger-soft text-danger", awaiting_dns: "bg-primary-soft text-primary-ink", verifying: "bg-primary-soft text-primary-ink",
};

function DomainsTab({ d, id, onDone }: TabProps) {
  const [msg, setMsg] = useState<string | null>(null);
  const check = useMutation({ mutationFn: (domainId: string) => adminApi.domainCheck(id, domainId),
    onSuccess: () => setMsg("DNS check started. Refresh in a minute to see the result.") });
  const retry = useMutation({ mutationFn: (domainId: string) => adminApi.domainRetry(id, domainId), onSuccess: onDone });
  if (d.domains.length === 0) return <Card title="Domains"><p className="text-[14.5px] text-muted">No domains yet.</p></Card>;
  return (
    <Card title="Domains">
      {msg && <p className="mb-3 rounded-xl bg-ok-soft px-4 py-2.5 text-[14px] font-semibold text-ok">{msg}</p>}
      {(check.error || retry.error) && <p className="mb-3 text-[14px] text-danger">{errorMessage(check.error ?? retry.error)}</p>}
      <div className="overflow-x-auto">
        <table className="data-table min-w-[760px]">
          <thead><tr><th>Domain</th><th>Status</th><th>Health</th><th>DNS</th><th>Working since</th><th>Last checked</th><th /></tr></thead>
          <tbody>
            {d.domains.map((dm) => (
              <tr key={dm.id}>
                <td className="py-3">
                  <div className="font-mono font-semibold">{dm.name}</div>
                  {dm.error && <div className="max-w-[340px] text-[12.5px] text-danger">{dm.error}</div>}
                </td>
                <td><Badge tone={DOMAIN_TONE[dm.status] ?? "bg-bg text-muted"}>{(dm.status[0].toUpperCase() + dm.status.slice(1)).replace(/_/g, " ")}</Badge></td>
                <td className="capitalize">{dm.health}</td>
                <td>{dm.dns_mode === "auto" ? "Connected" : "By hand"}</td>
                <td>{formatDate(dm.activated_at) || "Not yet"}</td>
                <td className="text-muted">{dm.last_dns_check_at ? timeAgo(dm.last_dns_check_at) : "Never"}</td>
                <td className="text-right">
                  <div className="flex justify-end gap-2">
                    {dm.status === "error"
                      ? <Button variant="secondary" loading={retry.isPending && retry.variables === dm.id} onClick={() => retry.mutate(dm.id)}>Retry setup</Button>
                      : <Button variant="secondary" loading={check.isPending && check.variables === dm.id} onClick={() => check.mutate(dm.id)}>Check DNS</Button>}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}

/* ---------- Mailboxes ---------- */

function MailboxesTab({ d, id, onDone }: TabProps) {
  const qc = useQueryClient();
  const [pw, setPw] = useState<{ address: string; password: string } | null>(null);
  const [deleting, setDeleting] = useState<AdminMailbox | null>(null);
  const suspend = useMutation({ mutationFn: (m: AdminMailbox) => adminApi.mailboxSuspended(id, m.id, m.desired_state !== "suspended"), onSuccess: onDone });
  const restore = useMutation({ mutationFn: (m: AdminMailbox) => adminApi.mailboxRestore(id, m.id), onSuccess: onDone });
  const password = useMutation({ mutationFn: (m: AdminMailbox) => adminApi.mailboxPassword(id, m.id),
    onSuccess: (r, m) => r.password && setPw({ address: m.address, password: r.password }) });
  const resume = useMutation({ mutationFn: (m: AdminMailbox) => adminApi.resume(m.id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["admin", "account", id] }); qc.invalidateQueries({ queryKey: ["admin", "paused"] }); } });
  const err = suspend.error ?? restore.error ?? password.error ?? resume.error;
  const busy = (mut: { isPending: boolean; variables?: AdminMailbox }, m: AdminMailbox) => mut.isPending && mut.variables?.id === m.id;
  if (d.mailboxes.length === 0) return <Card title="Mailboxes"><p className="text-[14.5px] text-muted">No mailboxes yet.</p></Card>;
  return (
    <Card title="Mailboxes" subtitle={`${formatStorage(d.totals.storage_used_mb)} used in total`}>
      {err && <p className="mb-3 text-[14px] text-danger">{errorMessage(err)}</p>}
      <ul className="m-0 list-none divide-y divide-border p-0">
        {d.mailboxes.map((m) => {
          const deleted = !!m.purge_after;
          const off = m.desired_state === "suspended";
          const use = m.quota_mb ? m.used_mb / m.quota_mb : 0;
          return (
            <li key={m.id} className={`flex flex-wrap items-center gap-4 py-3.5 ${deleted ? "opacity-70" : ""}`}>
              <div className="min-w-[240px] flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-[14.5px] font-semibold [overflow-wrap:anywhere]">{m.address}</span>
                  {deleted ? <Badge tone="bg-danger-soft text-danger">Deleted · restorable until {formatDate(m.purge_after)}</Badge>
                    : off ? <Badge tone="bg-neutral-soft text-neutral">Turned off</Badge>
                    : m.status !== "active" ? <Badge tone="bg-warn-soft text-warn">{m.status[0].toUpperCase() + m.status.slice(1)}</Badge>
                    : <Badge tone="bg-ok-soft text-ok">Active</Badge>}
                  {m.sending_paused_at && <Badge tone="bg-danger-soft text-danger">Sending paused</Badge>}
                </div>
                <div className="text-[13px] text-muted">
                  {m.display_name ? `${m.display_name} · ` : ""}created {formatDate(m.created_at)}
                  {m.sending_paused_reason ? ` · ${m.sending_paused_reason}` : ""}
                </div>
              </div>
              <div className="w-[180px]">
                <div className="text-[12.5px] text-muted">{formatStorage(m.used_mb)} of {formatStorage(m.quota_mb)}</div>
                <div className="mt-1 h-1.5 rounded-full bg-bg">
                  <div className={`h-1.5 rounded-full ${use >= 0.9 ? "bg-danger" : use >= 0.75 ? "bg-warn" : "bg-primary"}`}
                    style={{ width: `${Math.min(100, Math.max(use > 0 ? 3 : 0, use * 100))}%` }} />
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                {deleted ? (
                  <Button variant="secondary" loading={busy(restore, m)} onClick={() => restore.mutate(m)}>Restore</Button>
                ) : (<>
                  {m.sending_paused_at && <Button variant="secondary" loading={busy(resume, m)} onClick={() => resume.mutate(m)}>Resume sending</Button>}
                  <Button variant="secondary" loading={busy(password, m)} onClick={() => password.mutate(m)}>New password</Button>
                  <Button variant="secondary" loading={busy(suspend, m)} onClick={() => suspend.mutate(m)}>{off ? "Turn on" : "Turn off"}</Button>
                  <Button variant="danger-outline" onClick={() => setDeleting(m)}>Delete</Button>
                </>)}
              </div>
            </li>
          );
        })}
      </ul>
      <Dialog open={!!pw} onClose={() => setPw(null)} title="New mailbox password">
        <p className="mb-3 text-[14px] text-muted">Give this to the customer. It is shown only once. Phones and apps using the old password will ask for this one.</p>
        {pw && <><div className="mb-2 font-mono text-[14px]">{pw.address}</div><CopyField value={pw.password} /></>}
        <div className="mt-5 flex justify-end"><Button onClick={() => setPw(null)}>Done</Button></div>
      </Dialog>
      {deleting && <DeleteMailboxDialog m={deleting} id={id} onClose={() => setDeleting(null)} onDone={(x) => { setDeleting(null); onDone(x); }} />}
    </Card>
  );
}

function DeleteMailboxDialog({ m, id, onClose, onDone }: { m: AdminMailbox; id: string; onClose: () => void; onDone: (d: AdminAccountDetail) => void }) {
  const [typed, setTyped] = useState("");
  const del = useMutation({ mutationFn: () => adminApi.mailboxDelete(id, m.id), onSuccess: onDone });
  return (
    <Dialog open onClose={onClose} title={`Delete ${m.address}?`}>
      <p className="mb-4 text-[14px] text-muted">Sign-in stops at once. The mail is kept for 30 days so it can be restored, then it is erased for good.</p>
      <Field label="Type the address to confirm" value={typed} onChange={(e) => setTyped(e.target.value)} placeholder={m.address} mono />
      {del.isError && <p className="mt-3 text-[14px] text-danger">{errorMessage(del.error)}</p>}
      <div className="mt-5 flex justify-end gap-2.5">
        <Button variant="secondary" onClick={onClose}>Cancel</Button>
        <Button variant="danger" disabled={typed.trim().toLowerCase() !== m.address.toLowerCase()} loading={del.isPending} onClick={() => del.mutate()}>Delete mailbox</Button>
      </div>
    </Dialog>
  );
}

/* ---------- Billing ---------- */

function BillingTab({ d }: { d: AdminAccountDetail }) {
  return (
    <div className="flex flex-col gap-[22px]">
      <Card title="Payments" subtitle={`${formatKes(d.totals.lifetime_revenue_cents, "USD")} paid to date`}>
        {d.payments.length === 0 ? <p className="text-[14.5px] text-muted">No payments yet.</p> : (
          <div className="overflow-x-auto">
            <table className="data-table min-w-[720px]">
              <thead><tr><th>Date</th><th>Plan</th><th>Amount</th><th>Method</th><th>Status</th><th>Covers until</th><th>Reference</th></tr></thead>
              <tbody>
                {d.payments.map((p) => (
                  <tr key={p.id}>
                    <td className="py-2.5">{formatDate(p.paid_at ?? p.created_at)}</td>
                    <td>{paymentLabel(p)}</td>
                    <td className="font-semibold">{formatKes(p.amount_cents, p.currency)}</td>
                    <td className="text-muted">{methodLabel(p)}</td>
                    <td><PaymentChip status={p.status} />{p.error && <div className="text-[12px] text-danger">{p.error}</div>}</td>
                    <td>{formatDate(p.period_end)}</td>
                    <td className="font-mono text-[12px] text-muted">{p.reference}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
      <Card title="Plan history">
        {d.subscriptions.length === 0 ? <p className="text-[14.5px] text-muted">No plan periods yet.</p> : (
          <ul className="m-0 list-none divide-y divide-border p-0">
            {d.subscriptions.map((s, i) => (
              <li key={i} className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-[14.5px]">
                <span><b>{s.plan_name}</b> <span className="text-muted">· {s.status === "trialing" ? "trial" : s.status} · {s.provider === "manual" ? "added by hand" : s.provider}</span></span>
                <span className="text-[13.5px] text-muted">{formatDate(s.period_start)} to {formatDate(s.period_end)}</span>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}

/* ---------- Activity ---------- */

function ActivityTab({ id }: { id: string }) {
  const q = useQuery({ queryKey: ["admin", "account-activity", id], queryFn: () => adminApi.accountActivity(id) });
  return <Card title="Activity" subtitle="Everything done in this account, by the customer and by admins"><ActivityList items={q.data ?? []} loading={q.isLoading} /></Card>;
}

function ActivityList({ items, loading }: { items: { id: number; action: string; meta: Record<string, unknown>; actor_email: string | null; created_at: string }[]; loading: boolean }) {
  if (loading) return <p className="text-muted">Loading…</p>;
  if (items.length === 0) return <p className="text-[14.5px] text-muted">Nothing yet.</p>;
  return (
    <ul className="m-0 list-none divide-y divide-border p-0">
      {items.map((a) => (
        <li key={a.id} className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-0.5 py-2.5">
          <div className="min-w-0">
            <div className="flex items-center gap-2 text-[14.5px] font-semibold">
              {a.action.startsWith("admin.") && <Badge tone="bg-[#FFF4D6] text-[#8A5A00]">Admin</Badge>}
              {describeActivity(a.action, a.meta)}
            </div>
            <div className="text-[13px] text-muted">{a.actor_email ?? "System"}{typeof a.meta.note === "string" && a.meta.note ? ` · “${a.meta.note}”` : ""}</div>
          </div>
          <span className="text-[13px] text-muted" title={new Date(a.created_at).toLocaleString()}>{timeAgo(a.created_at)}</span>
        </li>
      ))}
    </ul>
  );
}

/* ---------- Notes ---------- */

function NotesTab({ d, id, onDone }: TabProps) {
  return (
    <Card title="Notes" subtitle="Only KitoMail admins see these">
      <NoteForm id={id} onDone={onDone} />
      <NoteList d={d} id={id} onDone={onDone} />
    </Card>
  );
}

function NoteForm({ id, onDone, compact }: { id: string; onDone: (d: AdminAccountDetail) => void; compact?: boolean }) {
  const [body, setBody] = useState("");
  const save = useMutation({ mutationFn: () => adminApi.addNote(id, body.trim()), onSuccess: (d) => { setBody(""); onDone(d); } });
  return (
    <form className="mb-4 flex flex-col gap-2" onSubmit={(e) => { e.preventDefault(); if (body.trim()) save.mutate(); }}>
      <textarea className="input min-h-[80px] py-2.5" rows={compact ? 2 : 3} maxLength={2000} value={body}
        onChange={(e) => setBody(e.target.value)} placeholder="For example: called on Monday, will pay by bank transfer" aria-label="New note" />
      {save.isError && <p className="text-[14px] text-danger">{errorMessage(save.error)}</p>}
      <div><Button type="submit" variant="secondary" disabled={!body.trim()} loading={save.isPending}>Add note</Button></div>
    </form>
  );
}

function NoteList({ d, id, onDone, limit }: TabProps & { limit?: number }) {
  const del = useMutation({ mutationFn: (noteId: string) => adminApi.deleteNote(id, noteId), onSuccess: onDone });
  const notes = limit ? d.notes.slice(0, limit) : d.notes;
  if (notes.length === 0) return <p className="text-[14px] text-muted">No notes yet.</p>;
  return (
    <ul className="m-0 list-none divide-y divide-border p-0">
      {notes.map((n) => (
        <li key={n.id} className="py-3">
          <p className="m-0 whitespace-pre-wrap text-[14.5px]">{n.body}</p>
          <div className="mt-1 flex items-center justify-between gap-2 text-[12.5px] text-muted">
            <span>{n.author_email ?? "Admin"} · {timeAgo(n.created_at)}</span>
            <button type="button" className="font-bold text-danger hover:underline" disabled={del.isPending} onClick={() => del.mutate(n.id)}>Delete</button>
          </div>
        </li>
      ))}
    </ul>
  );
}

/* ---------- Dialogs: edit, close, reopen ---------- */

function EditDialog({ onClose, id, d, owner, onDone }: { onClose: () => void; id: string; d: AdminAccountDetail; owner?: AdminMember; onDone: (d: AdminAccountDetail) => void }) {
  const a = d.account;
  const [v, setV] = useState({
    name: a.name, owner_full_name: a.owner_name ?? "", owner_email: a.owner_email, owner_phone: owner?.phone ?? "",
    billing_email: d.profile.billing_email ?? "", country: d.profile.country ?? "",
  });
  const set = (k: keyof typeof v) => (e: { target: { value: string } }) => setV((x) => ({ ...x, [k]: e.target.value }));
  const save = useMutation({
    mutationFn: () => adminApi.updateCustomer(id, {
      name: v.name.trim(), owner_full_name: v.owner_full_name.trim() || null, owner_email: v.owner_email.trim(),
      owner_phone: v.owner_phone.trim(), billing_email: v.billing_email.trim() || null, country: v.country,
    }),
    onSuccess: onDone,
  });
  const emailChanged = v.owner_email.trim().toLowerCase() !== a.owner_email.toLowerCase();
  return (
    <Dialog open onClose={onClose} title="Edit customer details">
      <form className="flex flex-col gap-3.5" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
        <Field label="Account name" value={v.name} onChange={set("name")} required />
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Owner's full name" value={v.owner_full_name} onChange={set("owner_full_name")} />
          <Field label="Owner's phone" value={v.owner_phone} onChange={set("owner_phone")} placeholder="+254 7…" />
        </div>
        <Field label="Owner's sign-in email" type="email" value={v.owner_email} onChange={set("owner_email")} required
          hint={emailChanged ? "They will sign in with this address and get an email to confirm it." : undefined} />
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Billing email" type="email" value={v.billing_email} onChange={set("billing_email")} placeholder="Same as owner" />
          <Select label="Country" value={v.country} onChange={set("country")}>
            <option value="">Not given</option>
            {Object.entries(COUNTRIES).map(([c, n]) => <option key={c} value={c}>{n}</option>)}
            {v.country && !COUNTRIES[v.country] && <option value={v.country}>{v.country}</option>}
          </Select>
        </div>
        {save.isError && <p className="text-[14px] text-danger">{errorMessage(save.error)}</p>}
        <div className="flex justify-end gap-2.5">
          <Button type="button" variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" loading={save.isPending}>Save changes</Button>
        </div>
      </form>
    </Dialog>
  );
}

function CloseDialog({ open, onClose, id, name, onDone }: DialogProps & { name: string }) {
  const [reason, setReason] = useState("");
  const [typed, setTyped] = useState("");
  const save = useMutation({ mutationFn: () => adminApi.close(id, reason.trim()), onSuccess: (d) => { setReason(""); setTyped(""); onDone(d); } });
  return (
    <Dialog open={open} onClose={onClose} title={`Close ${name}?`}>
      <p className="mb-4 text-[14px] text-muted">
        Every mailbox is switched off and nothing can send. Nothing is deleted: domains, mail and payments stay, and you can reopen the account later.
      </p>
      <div className="flex flex-col gap-3.5">
        <Field label="Reason (kept in the activity log)" value={reason} maxLength={200} onChange={(e) => setReason(e.target.value)}
          placeholder="For example: customer asked to cancel" />
        <Field label="Type the account name to confirm" value={typed} onChange={(e) => setTyped(e.target.value)} placeholder={name} />
      </div>
      {save.isError && <p className="mt-3 text-[14px] text-danger">{errorMessage(save.error)}</p>}
      <div className="mt-5 flex justify-end gap-2.5">
        <Button variant="secondary" onClick={onClose}>Cancel</Button>
        <Button variant="danger" disabled={reason.trim().length < 3 || typed.trim() !== name} loading={save.isPending} onClick={() => save.mutate()}>Close account</Button>
      </div>
    </Dialog>
  );
}

function ReopenDialog({ open, onClose, id, name, onDone }: DialogProps & { name: string }) {
  const save = useMutation({ mutationFn: () => adminApi.reopen(id), onSuccess: onDone });
  return (
    <Dialog open={open} onClose={onClose} title={`Reopen ${name}?`}>
      <p className="text-[14px] text-muted">The mailboxes switched off when it was closed come back on. They return to what they have paid for: active if their time has not run out, otherwise ended until they renew.</p>
      {save.isError && <p className="mt-3 text-[14px] text-danger">{errorMessage(save.error)}</p>}
      <div className="mt-5 flex justify-end gap-2.5">
        <Button variant="secondary" onClick={onClose}>Cancel</Button>
        <Button loading={save.isPending} onClick={() => save.mutate()}>Reopen account</Button>
      </div>
    </Dialog>
  );
}

type DialogProps = { open: boolean; onClose: () => void; id: string; onDone: (d: AdminAccountDetail) => void };

function AddTimeDialog({ open, onClose, id, current, plans, onDone }:
  DialogProps & { current: string; plans: [string, string, number][] }) {
  const [plan, setPlan] = useState(current === "trial" ? "starter" : current);
  const [months, setMonths] = useState("1");
  const [days, setDays] = useState("0");
  const [channel, setChannel] = useState("bank");
  const [amount, setAmount] = useState("");
  const [note, setNote] = useState("");
  const price = plans.find((p) => p[0] === plan)?.[2] ?? 0;
  const m = Math.max(0, Math.floor(Number(months) || 0));
  const suggested = (price / 100) * m;
  const save = useMutation({
    mutationFn: () => adminApi.addTime(id, {
      plan_code: plan, months: m, days: Math.max(0, Math.floor(Number(days) || 0)), channel,
      amount_usd: channel === "complimentary" ? 0 : Number(amount || suggested), note: note.trim() || null,
    }),
    onSuccess: onDone,
  });
  function submit(e: FormEvent) { e.preventDefault(); save.mutate(); }
  return (
    <Dialog open={open} onClose={onClose} title="Add paid time">
      <form onSubmit={submit} className="flex flex-col gap-4">
        <p className="-mt-2 text-[14px] text-muted">For bank transfers, cash or free time. The time starts after what they have already paid for.</p>
        <Select label="Plan" value={plan} onChange={(e) => setPlan(e.target.value)}>
          {plans.map(([c, n]) => <option key={c} value={c}>{n}</option>)}
        </Select>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Months" name="months" type="number" min={0} max={24} value={months} onChange={(e) => setMonths(e.target.value)} />
          <Field label="Extra days" name="days" type="number" min={0} max={90} value={days} onChange={(e) => setDays(e.target.value)} />
        </div>
        <Select label="How they paid" value={channel} onChange={(e) => setChannel(e.target.value)}>
          {Object.entries(MANUAL_CHANNEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </Select>
        {channel !== "complimentary" && m > 0 && (
          <Field label="Amount received (US$)" name="amount" inputMode="decimal" value={amount} placeholder={String(suggested)}
            onChange={(e) => setAmount(e.target.value)} hint={`Plan price for ${m} ${m === 1 ? "month" : "months"}: ${formatKes(price * m, "USD")}`} />
        )}
        <Field label="Note (optional)" name="note" maxLength={200} value={note} onChange={(e) => setNote(e.target.value)}
          placeholder="For example: Equity bank ref 8823" />
        {save.isError && <p className="text-[14px] text-danger">{errorMessage(save.error)}</p>}
        <div className="flex justify-end gap-2.5">
          <Button type="button" variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" loading={save.isPending}>Add time</Button>
        </div>
      </form>
    </Dialog>
  );
}

function ChangePlanDialog({ open, onClose, id, current, plans, onDone }: DialogProps & { current: string; plans: [string, string][] }) {
  const [plan, setPlan] = useState(current);
  const save = useMutation({ mutationFn: () => adminApi.changePlan(id, plan), onSuccess: onDone });
  return (
    <Dialog open={open} onClose={onClose} title="Change plan">
      <p className="mb-4 text-[14px] text-muted">Changes their limits now. The paid-until date stays the same.</p>
      <Select label="Plan" value={plan} onChange={(e) => setPlan(e.target.value)}>
        {plans.map(([c, n]) => <option key={c} value={c}>{n}</option>)}
      </Select>
      {save.isError && <p className="mt-3 text-[14px] text-danger">{errorMessage(save.error)}</p>}
      <div className="mt-5 flex justify-end gap-2.5">
        <Button variant="secondary" onClick={onClose}>Cancel</Button>
        <Button disabled={plan === current} loading={save.isPending} onClick={() => save.mutate()}>Change plan</Button>
      </div>
    </Dialog>
  );
}

function SuspendDialog({ open, onClose, id, name, onDone }: DialogProps & { name: string }) {
  const [reason, setReason] = useState("");
  const save = useMutation({ mutationFn: () => adminApi.suspend(id, reason.trim()), onSuccess: onDone });
  return (
    <Dialog open={open} onClose={onClose} title={`Suspend ${name}?`}>
      <p className="mb-4 text-[14px] text-muted">
        Their mailboxes stop sending and they cannot add domains or mailboxes. Incoming mail is still delivered, so nothing is lost.
        Paying does not lift a suspension.
      </p>
      <Field label="Reason (kept in the activity log)" name="reason" value={reason} maxLength={200}
        onChange={(e) => setReason(e.target.value)} placeholder="For example: spam complaints from Gmail" />
      {save.isError && <p className="mt-3 text-[14px] text-danger">{errorMessage(save.error)}</p>}
      <div className="mt-5 flex justify-end gap-2.5">
        <Button variant="secondary" onClick={onClose}>Cancel</Button>
        <Button variant="danger" disabled={reason.trim().length < 3} loading={save.isPending} onClick={() => save.mutate()}>Suspend</Button>
      </div>
    </Dialog>
  );
}

function RestoreDialog({ open, onClose, id, name, onDone }: DialogProps & { name: string }) {
  const save = useMutation({ mutationFn: () => adminApi.restore(id), onSuccess: onDone });
  return (
    <Dialog open={open} onClose={onClose} title={`Lift the suspension on ${name}?`}>
      <p className="text-[14px] text-muted">They go back to what they have paid for: active if their time has not run out, otherwise ended until they renew.</p>
      {save.isError && <p className="mt-3 text-[14px] text-danger">{errorMessage(save.error)}</p>}
      <div className="mt-5 flex justify-end gap-2.5">
        <Button variant="secondary" onClick={onClose}>Cancel</Button>
        <Button loading={save.isPending} onClick={() => save.mutate()}>Lift suspension</Button>
      </div>
    </Dialog>
  );
}
