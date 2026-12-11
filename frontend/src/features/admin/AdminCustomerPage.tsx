import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { adminApi, MANUAL_CHANNEL, methodLabel, type AdminAccountDetail } from "@/api/admin";
import { formatKes } from "@/api/billing";
import { errorMessage } from "@/api/client";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/Button";
import { Card, KeyValue } from "@/components/ui/Card";
import { Dialog } from "@/components/ui/Dialog";
import { Field, Select } from "@/components/ui/Field";
import { formatDate, timeAgo } from "@/lib/format";
import { PaymentChip, StatusChip } from "./AdminLayout";

type Action = "time" | "plan" | "suspend" | "restore" | null;

export function AdminCustomerPage() {
  const { id = "" } = useParams();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["admin", "account", id], queryFn: () => adminApi.account(id) });
  const plans = useQuery({ queryKey: ["admin", "plans"], queryFn: adminApi.plans }).data?.plans ?? [];
  const [action, setAction] = useState<Action>(null);
  const resume = useMutation({
    mutationFn: adminApi.resume,
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["admin", "account", id] }); qc.invalidateQueries({ queryKey: ["admin", "paused"] }); },
  });
  const done = (data: AdminAccountDetail) => {
    qc.setQueryData(["admin", "account", id], data);
    qc.invalidateQueries({ queryKey: ["admin", "accounts"] });
    qc.invalidateQueries({ queryKey: ["admin", "overview"] });
    setAction(null);
  };

  const d = q.data;
  if (q.isLoading) return <p className="text-muted">Loading…</p>;
  if (!d) return <p className="text-danger">{errorMessage(q.error)}</p>;
  const a = d.account;
  const suspended = a.status === "suspended";

  return (
    <>
      <div className="text-[14px]"><Link to="/admin/customers" className="font-semibold text-muted no-underline hover:text-text">← Customers</Link></div>
      <PageHeader title={<span className="flex flex-wrap items-center gap-3">{a.name} <StatusChip status={a.status} /></span>}
        subtitle={`${a.owner_name ? `${a.owner_name}, ` : ""}${a.owner_email} · joined ${formatDate(a.created_at)}`}
        actions={<>
          <Button onClick={() => setAction("time")}>Add paid time</Button>
          <Button variant="secondary" onClick={() => setAction("plan")}>Change plan</Button>
          {suspended
            ? <Button variant="secondary" onClick={() => setAction("restore")}>Lift suspension</Button>
            : <Button variant="danger-outline" onClick={() => setAction("suspend")}>Suspend</Button>}
        </>} />

      {suspended && (
        <div className="rounded-[14px] border border-danger-border bg-danger-soft px-5 py-3 text-[14.5px] text-danger">
          <b>Suspended.</b> Their mailboxes cannot send and they cannot add domains or mailboxes. Paying does not lift this; only an admin can.
        </div>
      )}

      <div className="grid gap-[22px] lg:grid-cols-3">
        <Card title="Plan">
          <KeyValue label="Plan">{a.plan_name ?? "None"}</KeyValue>
          <KeyValue label="Paid until">{formatDate(a.paid_until) || "None"}</KeyValue>
          <KeyValue label="Domains">{a.domains}</KeyValue>
          <KeyValue label="Mailboxes">{a.mailboxes}</KeyValue>
        </Card>
        <Card title="People" className="lg:col-span-2">
          <ul className="m-0 list-none divide-y divide-border p-0">
            {d.members.map((m) => (
              <li key={m.user_id} className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-[14.5px]">
                <span><b>{m.full_name || m.email}</b>{m.full_name && <span className="text-muted"> · {m.email}</span>}</span>
                <span className="text-[13px] text-muted"><span className="capitalize">{m.role}</span> · last sign-in {timeAgo(m.last_login_at)}</span>
              </li>
            ))}
          </ul>
        </Card>
      </div>

      <div className="grid gap-[22px] lg:grid-cols-2">
        <Card title="Domains" subtitle={d.domains.length ? undefined : "No domains yet"}>
          <ul className="m-0 list-none divide-y divide-border p-0">
            {d.domains.map((dm) => (
              <li key={dm.id} className="flex items-center justify-between gap-2 py-2.5 text-[14.5px]">
                <span className="font-mono font-semibold">{dm.name}</span>
                <span className="text-[13px] text-muted">{dm.status} · {dm.health}</span>
              </li>
            ))}
          </ul>
        </Card>
        <Card title="Mailboxes" subtitle={d.mailboxes.length ? undefined : "No mailboxes yet"}>
          <ul className="m-0 max-h-[320px] list-none divide-y divide-border overflow-y-auto p-0">
            {d.mailboxes.map((m) => (
              <li key={m.id} className="flex flex-wrap items-center justify-between gap-x-3 gap-y-0.5 py-2.5 text-[14px]">
                <span className="min-w-0 font-mono [overflow-wrap:anywhere]">{m.address}</span>
                <span className="text-[13px] text-muted">
                  {m.sending_paused_at ? <>
                    <span className="font-bold text-danger" title={m.sending_paused_reason ?? ""}>Sending paused</span>{" "}
                    <button type="button" className="font-bold text-primary hover:underline" disabled={resume.isPending}
                      onClick={() => resume.mutate(m.id)}>Resume</button>
                  </> : m.status} · {m.used_mb} / {m.quota_mb} MB
                </span>
              </li>
            ))}
          </ul>
        </Card>
      </div>

      <Card title="Payments">
        {d.payments.length === 0 ? <p className="text-[14.5px] text-muted">No payments yet.</p> : (
          <div className="overflow-x-auto">
            <table className="data-table min-w-[560px]">
              <thead><tr><th>Date</th><th>Plan</th><th>Amount</th><th>Method</th><th>Status</th><th>Covers until</th></tr></thead>
              <tbody>
                {d.payments.map((p) => (
                  <tr key={p.id}>
                    <td className="py-2.5">{formatDate(p.paid_at ?? p.created_at)}</td>
                    <td>{p.plan_name}, {p.months} mo</td>
                    <td className="font-semibold">{formatKes(p.amount_cents, p.currency)}</td>
                    <td className="text-muted">{methodLabel(p)}</td>
                    <td><PaymentChip status={p.status} /></td>
                    <td>{formatDate(p.period_end)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Card title="Plan history">
        <ul className="m-0 list-none divide-y divide-border p-0">
          {d.subscriptions.map((s, i) => (
            <li key={i} className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-[14.5px]">
              <span><b>{s.plan_name}</b> <span className="text-muted">· {s.status === "trialing" ? "trial" : s.status} · {s.provider === "manual" ? "added by hand" : s.provider}</span></span>
              <span className="text-[13.5px] text-muted">{formatDate(s.period_start)} to {formatDate(s.period_end)}</span>
            </li>
          ))}
        </ul>
      </Card>

      <AddTimeDialog open={action === "time"} onClose={() => setAction(null)} id={id} current={a.plan_code ?? "starter"}
        plans={plans.map((p) => [p.code, p.name, p.price_kes_cents])} onDone={done} />
      <ChangePlanDialog open={action === "plan"} onClose={() => setAction(null)} id={id} current={a.plan_code ?? ""}
        plans={plans.map((p) => [p.code, p.name])} onDone={done} />
      <SuspendDialog open={action === "suspend"} onClose={() => setAction(null)} id={id} name={a.name} onDone={done} />
      <RestoreDialog open={action === "restore"} onClose={() => setAction(null)} id={id} name={a.name} onDone={done} />
    </>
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
      amount_kes: channel === "complimentary" ? 0 : Number(amount || suggested), note: note.trim() || null,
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
          <Field label="Amount received (KES)" name="amount" inputMode="decimal" value={amount} placeholder={String(suggested)}
            onChange={(e) => setAmount(e.target.value)} hint={`Plan price for ${m} ${m === 1 ? "month" : "months"}: ${formatKes(price * m)}`} />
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
