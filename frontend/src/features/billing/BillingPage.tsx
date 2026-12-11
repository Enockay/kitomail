import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { type BillingPlan, billingApi, CHANNEL_LABEL, formatKes, formatUsd } from "@/api/billing";
import { formatMb } from "@/api/account";
import { errorMessage } from "@/api/client";
import { InlineAlert } from "@/components/feedback/InlineAlert";
import { StatusChip } from "@/components/feedback/StatusChip";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/Button";
import { formatDate } from "@/lib/format";

const PERIODS = [1, 3, 12] as const;
const METHODS = ["M-Pesa", "Airtel Money", "Visa", "Mastercard"];

function daysLeft(iso: string | null | undefined): number | null {
  if (!iso) return null;
  return Math.ceil((new Date(iso).getTime() - Date.now()) / 86_400_000);
}

export function BillingPage() {
  const billing = useQuery({ queryKey: ["billing"], queryFn: billingApi.get });
  const [months, setMonths] = useState<(typeof PERIODS)[number]>(1);
  const [chosen, setChosen] = useState<string | null>(null);
  const pay = useMutation({
    mutationFn: (plan: string) => billingApi.checkout(plan, months),
    onSuccess: (r) => { window.location.href = r.checkout_url; },
  });

  if (billing.isError) return <InlineAlert>{errorMessage(billing.error)}</InlineAlert>;
  const b = billing.data;
  if (!b) return <p className="text-muted">Loading…</p>;

  const left = daysLeft(b.paid_until);
  const ended = b.account_status === "past_due";
  const status = ended ? <StatusChip tone="danger" label="Ended" /> : <StatusChip status={b.account_status} />;

  return (
    <>
      <PageHeader title="Billing" subtitle="Your plan, payments and receipts." />

      {ended && (
        <InlineAlert title="Your plan has ended">
          Your mailboxes still receive mail, but they cannot send until you renew. Pick a plan below; sending starts
          again within a minute of paying.
        </InlineAlert>
      )}

      <section className="card flex flex-wrap items-center gap-x-10 gap-y-4">
        <div>
          <div className="text-[13.5px] font-semibold text-muted">Current plan</div>
          <div className="flex items-center gap-2.5 text-[22px] font-extrabold">{b.plan.name} {status}</div>
        </div>
        <div>
          <div className="text-[13.5px] font-semibold text-muted">
            {b.account_status === "trial" ? "Trial ends" : ended ? "Ended on" : "Paid until"}
          </div>
          <div className="text-[17px] font-bold">
            {formatDate(b.paid_until)}
            {left !== null && left > 0 && <span className="ml-2 text-sm font-semibold text-muted">{left} {left === 1 ? "day" : "days"} left</span>}
          </div>
        </div>
        <div className="text-sm text-muted">
          {b.plan.max_domains} {b.plan.max_domains === 1 ? "domain" : "domains"} · {b.plan.max_mailboxes} mailboxes ·{" "}
          {formatMb(b.plan.storage_mb_per_mailbox)} each · {b.plan.outbound_per_day_per_mailbox} emails a day per mailbox
        </div>
      </section>

      <section className="flex flex-col gap-4">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 className="m-0 text-lg font-extrabold">{b.account_status === "trial" ? "Choose a plan" : "Renew or change plan"}</h2>
            <div className="text-[14.5px] text-muted">
              {ended ? "Your new plan starts the moment you pay."
                : "Paying early adds the months after your current end date, so you keep every day you have left."}
            </div>
          </div>
          <div role="radiogroup" aria-label="How many months" className="inline-flex gap-1 rounded-xl bg-bg p-1">
            {PERIODS.map((m) => (
              <button key={m} type="button" role="radio" aria-checked={months === m} onClick={() => setMonths(m)}
                className={`min-h-[40px] rounded-[9px] px-4 text-[14px] font-bold ${months === m ? "bg-surface text-primary-ink shadow-sm" : "text-neutral"}`}>
                {m === 1 ? "1 month" : `${m} months`}
              </button>
            ))}
          </div>
        </div>

        {!b.payments_enabled && (
          <InlineAlert tone="info" title="Payments are being set up">
            Online payment opens shortly. Your account keeps working in the meantime.
          </InlineAlert>
        )}
        {pay.isError && <InlineAlert>{errorMessage(pay.error)}</InlineAlert>}

        <div className="grid gap-4 [grid-template-columns:repeat(auto-fit,minmax(240px,1fr))]">
          {b.plans.map((p) => (
            <PlanTile key={p.code} plan={p} months={months} current={p.code === b.plan.code && b.account_status !== "trial"}
              disabled={!b.payments_enabled || pay.isPending}
              loading={pay.isPending && chosen === p.code}
              onPay={() => { setChosen(p.code); pay.mutate(p.code); }} />
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2 text-[13.5px] text-muted">
          Pay with {METHODS.map((m) => <span key={m} className="rounded-md border border-border bg-surface px-2 py-0.5 font-semibold text-text">{m}</span>)}
          <span>· Secure checkout by Paystack. We never see your card or PIN.</span>
        </div>
      </section>

      <section className="card">
        <h2 className="h2 mb-2">Payments</h2>
        {b.payments.length === 0 ? (
          <p className="m-0 text-[14.5px] text-muted">No payments yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[560px] border-collapse text-left text-[14.5px]">
              <thead className="text-[13px] text-muted">
                <tr><th className="py-2 font-semibold">Date</th><th className="font-semibold">Plan</th><th className="font-semibold">Amount</th>
                  <th className="font-semibold">Method</th><th className="font-semibold">Status</th><th className="font-semibold">Reference</th></tr>
              </thead>
              <tbody>
                {b.payments.map((p) => (
                  <tr key={p.id} className="border-t border-border">
                    <td className="py-2.5">{formatDate(p.paid_at ?? p.created_at)}</td>
                    <td>{p.plan_name}, {p.months === 1 ? "1 month" : `${p.months} months`}</td>
                    <td className="font-semibold">{formatKes(p.amount_cents, p.currency)}</td>
                    <td>{p.channel ? CHANNEL_LABEL[p.channel] ?? p.channel : "—"}</td>
                    <td>
                      <StatusChip tone={p.status === "success" ? "ok" : p.status === "pending" ? "warn" : "neutral"}
                        label={p.status === "success" ? "Paid" : p.status === "pending" ? "Not finished" : p.status === "abandoned" ? "Cancelled" : "Failed"} />
                    </td>
                    <td className="font-mono text-[12.5px] text-muted">{p.reference}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}

function PlanTile({ plan, months, current, disabled, loading, onPay }:
  { plan: BillingPlan; months: number; current: boolean; disabled: boolean; loading: boolean; onPay: () => void }) {
  const total = plan.price_kes_cents * months;
  return (
    <div className={`card flex flex-col gap-3 ${current ? "ring-2 ring-primary" : ""}`}>
      <div className="flex items-center justify-between gap-2">
        <div className="text-lg font-extrabold">{plan.name}</div>
        {current && <StatusChip tone="info" label="Your plan" dot={false} />}
      </div>
      <div>
        <span className="text-[28px] font-extrabold tracking-[-0.02em]">{formatKes(plan.price_kes_cents)}</span>
        <span className="text-[14px] text-muted"> / month</span>
        {plan.price_usd_cents > 0 && <div className="text-[13px] text-muted">{formatUsd(plan.price_usd_cents)} a month</div>}
      </div>
      <ul className="m-0 flex list-none flex-col gap-1.5 p-0 text-[14px]">
        <li>{plan.max_domains} {plan.max_domains === 1 ? "domain" : "domains"}</li>
        <li>Up to {plan.max_mailboxes} mailboxes</li>
        <li>{formatMb(plan.storage_mb_per_mailbox)} per mailbox</li>
        <li>{plan.outbound_per_day_per_mailbox} emails a day per mailbox</li>
        <li>{plan.max_aliases} aliases</li>
      </ul>
      <Button className="mt-auto" disabled={disabled} loading={loading} onClick={onPay}>
        Pay {formatKes(total)}{months > 1 ? ` for ${months} months` : ""}
      </Button>
    </div>
  );
}
