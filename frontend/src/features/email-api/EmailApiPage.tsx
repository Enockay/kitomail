import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { errorMessage } from "@/api/client";
import { domainsApi } from "@/api/domains";
import { billingApi, emailsFor } from "@/api/billing";
import { API_BASE, emailApi, type ApiEmail, type ApiKey, type ApiKeyCreated } from "@/api/emailApi";
import { InlineAlert } from "@/components/feedback/InlineAlert";
import { StatusChip, type Tone } from "@/components/feedback/StatusChip";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { CopyButton, CopyField } from "@/components/ui/CopyField";
import { Dialog } from "@/components/ui/Dialog";
import { Field, Select } from "@/components/ui/Field";
import { PasswordField } from "@/components/ui/PasswordField";
import { useDebounce } from "@/hooks/useDebounce";
import { formatDate, timeAgo } from "@/lib/format";
import { useCurrentRole } from "@/routes/guards";
import { SuppressionsTab } from "./SuppressionsTab";
import { TemplatesTab } from "./TemplatesTab";
import { WebhooksTab } from "./WebhooksTab";

const SENDABLE = ["active", "degraded"];
const PAGE = 25;
/** One status for an email: where it is, then what happened to its recipients. */
export function outcome(m: Pick<ApiEmail, "status" | "scheduled_at" | "recipients" | "delivered" | "bounced" | "complained">): [Tone, string] {
  if (m.status === "scheduled") return ["info", m.scheduled_at ? `Scheduled · ${shortTime(m.scheduled_at)}` : "Scheduled"];
  if (m.status === "canceled") return ["neutral", "Canceled"];
  if (m.status === "queued") return ["warn", "Queued"];
  if (m.status === "failed") return ["danger", "Failed"];
  const n = m.recipients;
  const delivered = m.delivered ?? 0, bounced = m.bounced ?? 0;
  if (m.complained) return ["danger", "Spam report"];
  if (bounced >= n) return ["danger", "Bounced"];
  if (delivered >= n) return ["ok", "Delivered"];
  if (bounced) return ["warn", `${bounced} of ${n} bounced`];
  if (delivered) return ["ok", `${delivered} of ${n} delivered`];
  return ["info", "Sending"];
}

function shortTime(iso: string): string {
  return new Date(iso).toLocaleString(undefined, { weekday: "short", hour: "2-digit", minute: "2-digit" });
}

export function EmailStatus({ email }: { email: Parameters<typeof outcome>[0] }) {
  const [tone, label] = outcome(email);
  return <StatusChip tone={tone} label={label} />;
}

const TABS = [["overview", "Overview"], ["emails", "Sent emails"], ["templates", "Templates"], ["suppressions", "Suppressions"], ["webhooks", "Webhooks"]] as const;
type Tab = (typeof TABS)[number][0];

export function EmailApiPage() {
  const role = useCurrentRole();
  const canManage = role === "owner" || role === "admin";
  const [params, setParams] = useSearchParams();
  const tabs = TABS.filter(([t]) => t !== "webhooks" || canManage);
  const tab = (tabs.find(([t]) => t === params.get("tab"))?.[0] ?? "overview") as Tab;
  const domains = useQuery({ queryKey: ["domains"], queryFn: domainsApi.list });
  const sendable = domains.data?.filter((d) => SENDABLE.includes(d.status)) ?? [];
  const usage = useQuery({ queryKey: ["api-usage"], queryFn: emailApi.usage, refetchInterval: 30_000 });

  return (
    <>
      <PageHeader title="Email API"
        subtitle="Send receipts, sign-in codes and alerts from your own app, from any address on your domains." />
      {usage.data?.paused && (
        <InlineAlert title="Email API sending is paused">
          {usage.data.paused_reason} We stopped it to protect your domains' reputation. Your mailboxes are not
          affected. Contact KitoMail support to turn it back on.
        </InlineAlert>
      )}
      <nav className="-mb-2 flex gap-1 overflow-x-auto border-b border-border" role="tablist" aria-label="Email API">
        {tabs.map(([t, label]) => (
          <button key={t} type="button" role="tab" aria-selected={tab === t}
            onClick={() => setParams(t === "overview" ? {} : { tab: t })}
            className={`-mb-px flex-none border-b-2 px-3.5 py-2.5 text-[14.5px] font-bold ${tab === t ? "border-primary text-text" : "border-transparent text-muted hover:text-text"}`}>
            {label}
          </button>
        ))}
      </nav>
      {tab === "overview" && <>
        <UsageCard />
        {domains.data && sendable.length === 0 && (
          <InlineAlert tone="warn" title="No domain is ready to send yet">
            The API sends from domains whose DNS is set up. <Link to="/domains">Finish a domain</Link> first.
          </InlineAlert>
        )}
        <QuickStart domain={sendable[0]?.name} />
        {canManage && <KeysCard domains={sendable} />}
      </>}
      {tab === "emails" && <EmailsCard />}
      {tab === "templates" && <TemplatesTab canManage={canManage} />}
      {tab === "suppressions" && <SuppressionsTab canManage={canManage} />}
      {tab === "webhooks" && <WebhooksTab />}
    </>
  );
}

function UsageCard() {
  const role = useCurrentRole();
  const usage = useQuery({ queryKey: ["api-usage"], queryFn: emailApi.usage, refetchInterval: 30_000 });
  const u = usage.data;
  if (usage.isError) return <InlineAlert>{errorMessage(usage.error)}</InlineAlert>;
  if (!u) return null;
  const pct = Math.min(100, Math.round((u.sent_this_month / Math.max(1, u.monthly_allowance)) * 100));
  const resets = new Date(u.resets_at).toLocaleDateString(undefined, { day: "numeric", month: "long" });
  const out = u.included_left === 0 && u.bought_emails === 0;
  const canBuy = role === "owner" || role === "billing";
  return (
    <>
      {out && (
        <InlineAlert title="You have no emails left">
          Your app's emails are being refused until {resets} or until you buy more{canBuy ? " below" : ". Ask the account owner to buy more"}.
        </InlineAlert>
      )}
      <Card title="Emails this month" subtitle={`Your plan's emails start again on ${resets}. Each recipient counts once.`}>
        <div className="grid gap-6 sm:grid-cols-2">
          <div>
            <div className="flex items-baseline gap-2">
              <span className="text-[30px] font-extrabold tracking-[-0.02em]">{u.sent_this_month.toLocaleString()}</span>
              <span className="text-[15px] text-muted">of {u.monthly_allowance.toLocaleString()} included</span>
            </div>
            <div className="mt-2 h-2 overflow-hidden rounded-full bg-neutral-soft" role="progressbar"
              aria-valuenow={u.sent_this_month} aria-valuemin={0} aria-valuemax={u.monthly_allowance} aria-label="Included emails used this month">
              <div className={`h-full rounded-full ${pct >= 90 ? "bg-danger" : "bg-primary"}`} style={{ width: `${pct}%` }} />
            </div>
            <div className="mt-1.5 text-[13.5px] text-muted">{u.included_left.toLocaleString()} included emails left</div>
          </div>
          <div className="sm:border-l sm:border-border sm:pl-6">
            <div className="flex items-baseline gap-2">
              <span className="text-[30px] font-extrabold tracking-[-0.02em]">{u.bought_emails.toLocaleString()}</span>
              <span className="text-[15px] text-muted">bought emails</span>
            </div>
            <div className="mt-1.5 text-[13.5px] text-muted">Never expire. Used only after the month's included emails run out.</div>
          </div>
        </div>
      </Card>
      {canBuy && <BuyEmailsCard price={u.price_per_1000_usd} min={u.min_purchase_usd} max={u.max_purchase_usd} />}
    </>
  );
}

const QUICK_AMOUNTS = [1, 5, 10, 50];
const usd = (v: number) => `$${v.toLocaleString("en-US", { minimumFractionDigits: Number.isInteger(v) ? 0 : 2, maximumFractionDigits: 2 })}`;

function BuyEmailsCard({ price, min, max }: { price: number; min: number; max: number }) {
  const [amount, setAmount] = useState("");
  const dollars = Number(amount);
  const valid = amount !== "" && /^\d+(\.\d{1,2})?$/.test(amount.trim()) && dollars >= min && dollars <= max;
  const emails = valid ? emailsFor(dollars, price) : 0;
  const buy = useMutation({
    mutationFn: () => billingApi.buyEmails(dollars),
    onSuccess: (r) => { window.location.assign(r.checkout_url); },
  });
  const submit = (e: FormEvent) => { e.preventDefault(); if (valid) buy.mutate(); };
  return (
    <Card title="Buy more emails" subtitle={`${usd(price)} for every 1,000 emails, paid in US dollars by Visa or Mastercard.`}>
      <form onSubmit={submit} className="flex flex-col gap-4">
        <div className="flex flex-wrap gap-2" role="group" aria-label="Quick amounts">
          {QUICK_AMOUNTS.filter((a) => a >= min && a <= max).map((a) => (
            <button key={a} type="button" onClick={() => setAmount(String(a))} aria-pressed={valid && dollars === a}
              className={`rounded-full border px-3.5 py-1.5 text-[14px] font-semibold transition ${valid && dollars === a ? "border-primary bg-primary-soft text-primary-ink" : "border-border bg-surface hover:border-border-strong"}`}>
              {usd(a)} · {emailsFor(a, price).toLocaleString()} emails
            </button>
          ))}
        </div>
        <div className="grid items-end gap-4 sm:grid-cols-[minmax(0,260px)_1fr]">
          <label className="block">
            <span className="mb-1.5 block text-[13.5px] font-semibold text-muted">Amount in US dollars</span>
            <div className="relative">
              <span className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 font-semibold text-muted">$</span>
              <input className={`input pl-8 ${amount !== "" && !valid ? "!border-danger" : ""}`} name="amount_usd" inputMode="decimal"
                value={amount} onChange={(e) => setAmount(e.target.value)} placeholder={String(min)} aria-invalid={amount !== "" && !valid} />
            </div>
            {amount !== "" && !valid && (
              <span className="mt-1 block text-[13px] text-danger">Enter dollars and cents from {usd(min)} to {usd(max)}.</span>
            )}
          </label>
          <div className="pb-1" aria-live="polite">
            <div className="text-[13.5px] font-semibold text-muted">You get</div>
            <div className="text-[26px] font-extrabold tracking-[-0.02em]">{emails.toLocaleString()} emails</div>
          </div>
        </div>
        {buy.isError && <InlineAlert>{errorMessage(buy.error)}</InlineAlert>}
        <div><Button type="submit" disabled={!valid} loading={buy.isPending}>
          {valid ? `Pay ${usd(dollars)}` : "Pay"}
        </Button></div>
      </form>
    </Card>
  );
}

function QuickStart({ domain }: { domain?: string }) {
  const from = `you@${domain ?? "yourdomain.com"}`;
  const curl = [
    `curl ${API_BASE}/emails \\`,
    `  -H "Authorization: Bearer $KITOMAIL_API_KEY" \\`,
    `  -H "Content-Type: application/json" \\`,
    `  -d '{`,
    `    "from": "Your Shop <${from}>",`,
    `    "to": ["customer@example.com"],`,
    `    "subject": "Your order is confirmed",`,
    `    "html": "<p>Thanks for your order!</p>"`,
    `  }'`,
  ].join("\n");
  return (
    <Card title="Send your first email" subtitle="Create a key below, then call the API from your server. Never put the key in a website or phone app.">
      <ol className="mb-4 mt-0 flex list-decimal flex-col gap-1.5 pl-5 text-[14.5px]">
        <li>On the server that will send, run <code className="font-mono text-[13.5px]">curl {API_BASE}/ip</code> to see its IP address.</li>
        <li>Create a key below and allow that address. Requests from anywhere else are refused.</li>
        <li>Send your first email:</li>
      </ol>
      <div className="mb-3"><CopyField label="Endpoint" value={`POST ${API_BASE}/emails`} /></div>
      <div className="relative overflow-hidden rounded-xl bg-navy">
        <div className="absolute right-2 top-2"><CopyButton value={curl} label="example" /></div>
        <pre className="m-0 overflow-x-auto p-4 pr-20 font-mono text-[13px] leading-relaxed text-white"><code>{curl}</code></pre>
      </div>
      <p className="mt-3 text-[13.5px] text-muted">
        The answer is <code className="font-mono">202</code> with the message id. Send
        an <code className="font-mono">Idempotency-Key</code> header to make retries safe. Examples in Node.js, Python
        and PHP, webhooks and every endpoint are in the{" "}
        <a href="https://kitomailer.com/docs" target="_blank" rel="noreferrer" className="font-semibold text-primary underline">API docs</a>
        {" "}(or the <a href={`${API_BASE}/openapi.json`} target="_blank" rel="noreferrer" className="font-semibold text-primary underline">OpenAPI spec</a>).
      </p>
    </Card>
  );
}

function KeysCard({ domains }: { domains: { id: string; name: string }[] }) {
  const qc = useQueryClient();
  const [creating, setCreating] = useState(false);
  const [revoking, setRevoking] = useState<ApiKey | null>(null);
  const [editing, setEditing] = useState<ApiKey | null>(null);
  const keys = useQuery({ queryKey: ["api-keys"], queryFn: emailApi.keys });
  const revoke = useMutation({
    mutationFn: (id: string) => emailApi.revokeKey(id),
    onSuccess: () => { setRevoking(null); qc.invalidateQueries({ queryKey: ["api-keys"] }); },
  });
  const active = keys.data?.filter((k) => !k.revoked_at) ?? [];
  const domainName = (id: string | null) => (id ? domains.find((d) => d.id === id)?.name ?? "One domain" : "All domains");

  return (
    <Card title="API keys" subtitle="Each key works only from the IP addresses you allow. Creating or changing one needs your password, and the account owner gets an email."
      actions={<Button onClick={() => setCreating(true)}>Create key</Button>}>
      {keys.isError && <InlineAlert>{errorMessage(keys.error)}</InlineAlert>}
      {keys.data && active.length === 0 && <p className="py-4 text-center text-muted">No keys yet.</p>}
      {active.length > 0 && (
        <ul className="m-0 list-none p-0">
          {active.map((k) => (
            <li key={k.id} className="flex flex-wrap items-center gap-3 border-t border-border py-3 first:border-t-0">
              <div className="min-w-0 flex-1 basis-full sm:basis-0">
                <div className="text-[14.5px] font-bold">{k.name}</div>
                <div className="break-all font-mono text-[12.5px] text-muted">{k.prefix}… · {domainName(k.domain_id)}</div>
                <div className="mt-1 break-words text-[13px] text-muted">
                  Allowed: {k.allowed_ips.length
                    ? <span className="font-mono text-[12.5px] text-text">{k.allowed_ips.map(shortIp).join(", ")}</span>
                    : <span className="font-semibold text-danger">no addresses yet, so it cannot send</span>}
                </div>
                <div className="text-[13px] text-muted sm:hidden">Last used: {lastUsed(k)}</div>
              </div>
              <div className="hidden text-right text-[13px] text-muted sm:block">
                <div>Created {formatDate(k.created_at)}</div>
                <div>Last used: {lastUsed(k)}</div>
              </div>
              <div className="flex gap-2">
                <Button variant="secondary" onClick={() => setEditing(k)}>Allowed IPs</Button>
                <Button variant="danger-outline" onClick={() => setRevoking(k)}>Revoke</Button>
              </div>
            </li>
          ))}
        </ul>
      )}
      <CreateKeyDialog open={creating} onClose={() => setCreating(false)} domains={domains} />
      {editing && <EditIpsDialog apiKey={editing} onClose={() => setEditing(null)} />}
      <Dialog open={!!revoking} onClose={() => setRevoking(null)} title={`Revoke "${revoking?.name}"?`}>
        <p className="mt-0 text-[14.5px] text-muted">
          Apps using this key stop sending straight away. This cannot be undone; you can create a new key.
        </p>
        {revoke.isError && <InlineAlert>{errorMessage(revoke.error)}</InlineAlert>}
        <div className="mt-4 flex justify-end gap-2.5">
          <Button variant="secondary" onClick={() => setRevoking(null)}>Cancel</Button>
          <Button variant="danger" loading={revoke.isPending} onClick={() => revoking && revoke.mutate(revoking.id)}>
            Revoke key
          </Button>
        </div>
      </Dialog>
    </Card>
  );
}

/** 203.0.113.7/32 reads as 203.0.113.7. */
const shortIp = (net: string) => net.replace(/\/(32|128)$/, "");
const lastUsed = (k: ApiKey) => (k.last_used_at ? `${timeAgo(k.last_used_at)} from ${k.last_used_ip ?? "?"}` : "Never");
const parseIps = (text: string) => text.split(/[\s,;]+/).map((s) => s.trim()).filter(Boolean);

function IpsField({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  return (
    <label className="block">
      <span className="mb-1.5 block text-[13.5px] font-semibold text-muted">Allowed IP addresses</span>
      <textarea className="input min-h-[84px] font-mono text-[14px]" placeholder={"203.0.113.7\n198.51.100.0/24"}
        value={value} onChange={(e) => onChange(e.target.value)} required />
      <span className="mt-1 block text-[13px] text-muted">
        One per line: your server's public address, or a range like 198.51.100.0/24. Find it by running{" "}
        <code className="font-mono">curl {API_BASE}/ip</code> on the server.
      </span>
    </label>
  );
}

function EditIpsDialog({ apiKey, onClose }: { apiKey: ApiKey; onClose: () => void }) {
  const qc = useQueryClient();
  const [ips, setIps] = useState(apiKey.allowed_ips.map(shortIp).join("\n"));
  const [password, setPassword] = useState("");
  const save = useMutation({
    mutationFn: () => emailApi.updateKey(apiKey.id, { allowed_ips: parseIps(ips), password }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["api-keys"] }); onClose(); },
  });
  const submit = (e: FormEvent) => { e.preventDefault(); save.mutate(); };
  return (
    <Dialog open onClose={onClose} title={`Allowed IPs for "${apiKey.name}"`}>
      <form onSubmit={submit} className="flex flex-col gap-3.5">
        <IpsField value={ips} onChange={setIps} />
        <PasswordField label="Your KitoMail password" name="confirm-password" autoComplete="current-password" required
          value={password} onChange={(e) => setPassword(e.target.value)} hint="To confirm it is you. The account owner is told about the change." />
        {save.isError && <InlineAlert>{errorMessage(save.error)}</InlineAlert>}
        <div className="mt-1 flex justify-end gap-2.5">
          <Button type="button" variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" loading={save.isPending} disabled={!parseIps(ips).length || !password}>Save</Button>
        </div>
      </form>
    </Dialog>
  );
}

function CreateKeyDialog({ open, onClose, domains }:
  { open: boolean; onClose: () => void; domains: { id: string; name: string }[] }) {
  const qc = useQueryClient();
  const [name, setName] = useState("");
  const [domainId, setDomainId] = useState("");
  const [ips, setIps] = useState("");
  const [password, setPassword] = useState("");
  const [created, setCreated] = useState<ApiKeyCreated | null>(null);
  const create = useMutation({
    mutationFn: () => emailApi.createKey({ name: name.trim(), domain_id: domainId || null, allowed_ips: parseIps(ips),
      password }),
    onSuccess: (k) => { setCreated(k); qc.invalidateQueries({ queryKey: ["api-keys"] }); },
  });
  const close = () => {
    setName(""); setDomainId(""); setIps(""); setPassword(""); setCreated(null); create.reset(); onClose();
  };
  const ready = name.trim() && parseIps(ips).length > 0 && password;
  const submit = (e: FormEvent) => { e.preventDefault(); if (ready) create.mutate(); };

  if (created) {
    return (
      <Dialog open={open} onClose={close} title="Your new API key">
        <InlineAlert tone="warn">Copy it now. For your safety we only show it once.</InlineAlert>
        <div className="mt-3"><CopyField label={created.name} value={created.key} /></div>
        <p className="text-[13.5px] text-muted">
          Store it in your app's settings or secrets, for example as <code className="font-mono">KITOMAIL_API_KEY</code>.
        </p>
        <div className="mt-4 flex justify-end"><Button onClick={close}>Done</Button></div>
      </Dialog>
    );
  }
  return (
    <Dialog open={open} onClose={close} title="Create an API key">
      <form onSubmit={submit} className="flex flex-col gap-3.5">
        <Field label="Name" name="key-name" placeholder="Shop website" maxLength={80} autoFocus required
          value={name} onChange={(e) => setName(e.target.value)} hint="So you know which app uses it." />
        <Select label="Can send from" value={domainId} onChange={(e) => setDomainId(e.target.value)}>
          <option value="">All my domains</option>
          {domains.map((d) => <option key={d.id} value={d.id}>Only {d.name}</option>)}
        </Select>
        <IpsField value={ips} onChange={setIps} />
        <PasswordField label="Your KitoMail password" name="confirm-password" autoComplete="current-password" required
          value={password} onChange={(e) => setPassword(e.target.value)}
          hint="To confirm it is you. The account owner gets an email about every new key." />
        {create.isError && <InlineAlert>{errorMessage(create.error)}</InlineAlert>}
        <div className="mt-1 flex justify-end gap-2.5">
          <Button type="button" variant="secondary" onClick={close}>Cancel</Button>
          <Button type="submit" loading={create.isPending} disabled={!ready}>Create key</Button>
        </div>
      </form>
    </Dialog>
  );
}

function EmailsCard() {
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(0);
  const [open, setOpen] = useState<ApiEmail | null>(null);
  const q = useDebounce(search, 300);
  const list = useQuery({
    queryKey: ["api-emails", q, status, page],
    queryFn: () => emailApi.emails({ q: q || undefined, status: status || undefined, limit: PAGE, offset: page * PAGE }),
    refetchInterval: (query) => (query.state.data?.items.some((m) => outcome(m)[1] === "Queued" || outcome(m)[1] === "Sending") ? 5000 : 30_000),
  });
  const total = list.data?.total ?? 0;
  const rows = list.data?.items ?? [];

  return (
    <Card title="Sent with the API" subtitle="Every message your apps sent, newest first. Click one to see what happened to each recipient.">
      <div className="mb-3 flex flex-wrap gap-2.5">
        <div className="w-full sm:w-auto sm:flex-[0_1_280px]">
          <label className="sr-only" htmlFor="api-search">Search by recipient or subject</label>
          <input id="api-search" type="search" className="input" placeholder="Search recipient or subject"
            value={search} onChange={(e) => { setSearch(e.target.value); setPage(0); }} />
        </div>
        <div className="min-w-0 flex-1 sm:flex-[0_1_180px]">
          <Select label="Filter by status" hideLabel value={status} onChange={(e) => { setStatus(e.target.value); setPage(0); }}>
            <option value="">Any status</option>
            <option value="scheduled">Scheduled</option>
            <option value="queued">Queued</option>
            <option value="sent">Sent (see delivery)</option>
            <option value="failed">Failed</option>
            <option value="canceled">Canceled</option>
          </Select>
        </div>
      </div>
      {list.isError && <InlineAlert>{errorMessage(list.error)}</InlineAlert>}
      <ul className="m-0 list-none p-0 sm:hidden">
        {rows.map((m) => (
          <li key={m.id} className="border-t border-border first:border-t-0">
            <button type="button" onClick={() => setOpen(m)}
              className="flex w-full items-start gap-3 bg-transparent px-0 py-3 text-left text-text">
              <span className="min-w-0 flex-1">
                <span className="block truncate text-[14.5px] font-bold">{m.subject}</span>
                <span className="block break-all font-mono text-[12.5px] text-muted">
                  {m.to[0]}{m.recipients > 1 && ` +${m.recipients - 1}`}
                </span>
                <span className="block text-[12.5px] text-muted">{timeAgo(m.created_at)}</span>
              </span>
              <EmailStatus email={m} />
            </button>
          </li>
        ))}
        {list.data && rows.length === 0 && (
          <li className="py-6 text-center text-muted">{q || status ? "No messages match." : "Nothing sent through the API yet."}</li>
        )}
      </ul>
      <div className="hidden overflow-x-auto sm:block">
        <table className="data-table min-w-[640px]">
          <thead><tr><th>To</th><th>Subject</th><th>Status</th><th className="!text-right">When</th></tr></thead>
          <tbody>
            {rows.map((m) => (
              <tr key={m.id} className="cursor-pointer hover:bg-neutral-soft/40" onClick={() => setOpen(m)}>
                <td className="py-3">
                  <span className="block break-all font-mono text-[13px]">{m.to[0]}</span>
                  {m.recipients > 1 && <span className="text-[12.5px] text-muted">+{m.recipients - 1} more</span>}
                </td>
                <td className="max-w-[280px] truncate">
                  <button type="button" className="max-w-full truncate bg-transparent p-0 text-left font-semibold text-text"
                    onClick={(e) => { e.stopPropagation(); setOpen(m); }}>{m.subject}</button>
                </td>
                <td><EmailStatus email={m} /></td>
                <td className="text-right text-muted">{timeAgo(m.created_at)}</td>
              </tr>
            ))}
            {list.data && rows.length === 0 && (
              <tr><td colSpan={4} className="py-6 text-center text-muted">
                {q || status ? "No messages match." : "Nothing sent through the API yet."}
              </td></tr>
            )}
          </tbody>
        </table>
      </div>
      {total > PAGE && (
        <div className="mt-3 flex items-center justify-between text-[13.5px] text-muted">
          <span>{page * PAGE + 1}–{Math.min(total, (page + 1) * PAGE)} of {total.toLocaleString()}</span>
          <div className="flex gap-2">
            <Button variant="secondary" disabled={page === 0} onClick={() => setPage(page - 1)}>Newer</Button>
            <Button variant="secondary" disabled={(page + 1) * PAGE >= total} onClick={() => setPage(page + 1)}>Older</Button>
          </div>
        </div>
      )}
      <EmailDialog email={open} onClose={() => setOpen(null)} />
    </Card>
  );
}

export const EVENT_LABEL: Record<string, [Tone, string]> = {
  delivered: ["ok", "Delivered"], bounced: ["danger", "Bounced"], deferred: ["warn", "Delayed, still trying"],
  complained: ["danger", "Spam report"], suppressed: ["neutral", "Skipped: suppressed"],
};

function EmailDialog({ email, onClose }: { email: ApiEmail | null; onClose: () => void }) {
  const qc = useQueryClient();
  const role = useCurrentRole();
  const cancel = useMutation({
    mutationFn: () => emailApi.cancelEmail(email!.id),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["api-email", email?.id] });
      void qc.invalidateQueries({ queryKey: ["api-emails"] });
      void qc.invalidateQueries({ queryKey: ["api-usage"] });
    },
  });
  const detail = useQuery({
    queryKey: ["api-email", email?.id], queryFn: () => emailApi.email(email!.id), enabled: !!email,
    refetchInterval: (q) => (q.state.data && ["Queued", "Sending"].includes(outcome(q.state.data)[1]) ? 5000 : false),
  });
  if (!email) return null;
  const m = detail.data ?? email;
  const events = detail.data?.events ?? [];
  const latest = new Map<string, (typeof events)[number]>();
  for (const e of events) latest.set(e.recipient, e);
  const people = [...new Set([...m.to, ...m.cc, ...m.bcc, ...(m.suppressed ?? [])])];
  const rows: [string, string][] = [
    ["From", m.from_name ? `${m.from_name} <${m.from_email}>` : m.from_email],
    ...(m.reply_to ? [["Reply-To", m.reply_to] as [string, string]] : []),
    ["Accepted", new Date(m.created_at).toLocaleString()],
    ...(m.scheduled_at ? [[m.status === "scheduled" ? "Will send" : "Scheduled for", new Date(m.scheduled_at).toLocaleString()] as [string, string]] : []),
    ...(m.template ? [["Template", m.template] as [string, string]] : []),
    ...(m.sent_at ? [["Handed to mail server", new Date(m.sent_at).toLocaleString()] as [string, string]] : []),
    ...(m.tags.length ? [["Tags", m.tags.join(", ")] as [string, string]] : []),
    ["Message id", m.id],
  ];
  return (
    <Dialog open onClose={onClose} title={m.subject}>
      <div className="mb-3"><EmailStatus email={m} /></div>
      {m.error && <InlineAlert title="Why it failed">{m.error}</InlineAlert>}
      <h3 className="mb-1 mt-0 text-[13.5px] font-semibold text-muted">Recipients</h3>
      <ul className="m-0 mb-3 list-none rounded-xl border border-border p-0">
        {people.map((r) => {
          const e = latest.get(r.toLowerCase());
          const [tone, label] = e ? EVENT_LABEL[e.type] ?? ["neutral", e.type]
            : m.status === "sent" ? ["info", "Waiting for the receiving server"] as [Tone, string]
            : ["neutral", m.status === "failed" || m.status === "canceled" ? "Not sent"
              : m.status === "scheduled" ? "Scheduled" : "Queued"] as [Tone, string];
          return (
            <li key={r} className="border-t border-border px-3 py-2 first:border-t-0">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="break-all font-mono text-[13px]">{r}</span>
                <StatusChip tone={tone} label={label} dot={false} />
              </div>
              {e?.detail && e.type !== "delivered" && (
                <div className="mt-1 text-[12.5px] text-muted">{e.status_code ? `${e.status_code} · ` : ""}{e.detail}</div>
              )}
            </li>
          );
        })}
      </ul>
      <dl className="m-0 text-[14px]">
        {rows.map(([k, v]) => (
          <div key={k} className="flex gap-3 border-t border-border py-2">
            <dt className="w-[110px] flex-none text-muted">{k}</dt>
            <dd className="m-0 min-w-0 break-all">{v}</dd>
          </div>
        ))}
      </dl>
      {cancel.error && <InlineAlert title="Could not cancel">{errorMessage(cancel.error)}</InlineAlert>}
      <div className="mt-4 flex flex-wrap justify-end gap-2">
        {m.status === "scheduled" && (role === "owner" || role === "admin") && (
          <Button variant="danger-outline" loading={cancel.isPending} onClick={() => cancel.mutate()}>Cancel this email</Button>
        )}
        <Button variant="secondary" onClick={onClose}>Close</Button>
      </div>
    </Dialog>
  );
}
