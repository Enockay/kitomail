import type { DnsRecord, Plan } from "@/api/domains";
import { Icon } from "@/components/ui/Icon";
import { timeAgo } from "@/lib/format";

/** How long after a plan is applied a wrong record still counts as "DNS is updating" rather than broken. */
export const SETTLE_MINUTES = 15;

export function minutesSince(iso: string | null | undefined): number {
  return iso ? (Date.now() - new Date(iso).getTime()) / 60_000 : Infinity;
}

/** A change was just written (or is being written) at the DNS provider and the records may still be catching up. */
export function isSettling(plan: Plan | null | undefined, domainStatus: string): boolean {
  if (!plan) return false;
  if (plan.status === "approved" || plan.status === "applying") return true;
  if (plan.status !== "applied") return false;
  return domainStatus === "awaiting_dns" || domainStatus === "verifying" || minutesSince(plan.applied_at) < SETTLE_MINUTES;
}

type StepState = "done" | "now" | "todo" | "failed";

function Step({ state, title, children }: { state: StepState; title: string; children?: React.ReactNode }) {
  return (
    <li className="flex gap-3">
      <span className={`mt-0.5 grid h-6 w-6 flex-none place-items-center rounded-full text-[12px] font-bold ${
        state === "done" ? "bg-ok text-white" : state === "now" ? "bg-primary text-white" : state === "failed" ? "bg-danger text-white" : "border border-border bg-surface text-muted"}`}>
        {state === "done" ? <Icon name="check" size={14} strokeWidth={3} /> : state === "failed" ? "!" : state === "now"
          ? <span className="h-2 w-2 animate-pulse rounded-full bg-white" /> : ""}
      </span>
      <div className="min-w-0 flex-1 pb-1">
        <div className={`text-[14.5px] ${state === "todo" ? "text-muted" : "font-bold"}`}>{title}</div>
        {children && <div className="text-[13.5px] text-muted">{children}</div>}
      </div>
    </li>
  );
}

/** Live progress while DNS changes are written and the provider's servers catch up, including the automatic repair. */
export function DnsProgress({ plan, records, domainStatus, provider, lastCheck, activatedAt }:
  { plan: Plan; records: DnsRecord[]; domainStatus: string; provider: string; lastCheck: string | null; activatedAt: string | null }) {
  const total = records.length;
  const ok = records.filter((r) => r.observed_status === "ok").length;
  const writing = plan.status === "approved" || plan.status === "applying";
  const failed = plan.status === "failed";
  const ready = domainStatus === "active" && ok === total;
  const mins = minutesSince(plan.applied_at);
  const result = (plan.result ?? {}) as { upserted?: number; deleted?: number; error?: string; not_removed?: string[] };
  // A repair is a plan made after the domain first went live; the first setup plan finishing is not one.
  const repair = !!activatedAt && new Date(plan.created_at).getTime() > new Date(activatedAt).getTime();

  const written = writing ? "now" : failed ? "failed" : "done";
  const catching: StepState = writing || failed ? "todo" : ok === total ? "done" : "now";
  const fixing: StepState = writing || failed || ok === total ? (ok === total && !writing ? "done" : "todo") : mins > 1.5 ? "now" : "todo";
  const done: StepState = ready || (repair && ok === total) ? "done" : "todo";
  const pct = total ? Math.round((ok / total) * 100) : 0;

  return (
    <section className="card" aria-live="polite">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <h2 className="h2 m-0">{repair ? "Repairing your DNS" : "Setting up your DNS"}</h2>
        {!writing && !failed && <span className="text-[13px] text-muted">{lastCheck ? `Checked ${timeAgo(lastCheck).toLowerCase()}` : "Checking…"}</span>}
      </div>
      <ol className="m-0 flex list-none flex-col gap-3 p-0">
        <Step state={written} title={writing ? `Writing the records at ${provider}` : failed ? `Could not write the records at ${provider}` : `Records written at ${provider}`}>
          {failed ? result.error ?? "The provider refused the change. Try again or rebuild the plan."
            : writing ? "This takes a few seconds."
            : <>{result.upserted ?? 0} {result.upserted === 1 ? "record" : "records"} written{result.deleted ? `, ${result.deleted} old ${result.deleted === 1 ? "record" : "records"} removed` : ""} · {timeAgo(plan.applied_at).toLowerCase()}</>}
        </Step>
        <Step state={catching} title={ok === total && !writing ? "DNS servers updated" : "Waiting for DNS servers to update"}>
          {catching === "todo" ? "Usually within a few minutes." : (
            <>
              <span>{ok} of {total} records correct.{catching === "now" && (mins < 10
                ? " Your provider's servers usually agree within a few minutes; we check every 30 seconds."
                : " This is taking longer than usual. Some providers need up to an hour; we keep checking every 5 minutes.")}</span>
              <span className="mt-2 block h-1.5 w-full max-w-[420px] overflow-hidden rounded-full bg-border" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
                <span className={`block h-full rounded-full ${ok === total ? "bg-ok" : "bg-primary"} transition-[width] duration-500`} style={{ width: `${pct}%` }} />
              </span>
            </>
          )}
        </Step>
        <Step state={fixing} title="Fixing anything that did not take">
          {fixing === "done" ? "Nothing needed fixing." : "Automatic: a record still wrong after about 90 seconds is written again. You do not need to do anything."}
          {result.not_removed?.length ? <span className="mt-1 block text-warn">{provider} kept {result.not_removed.length === 1 ? "a record" : "records"} it was asked to remove: {result.not_removed.join(", ")}</span> : null}
        </Step>
        <Step state={done} title={repair ? "Back to full health" : "Mail ready"}>
          {done === "done" ? (repair ? "Every record is correct again." : "This domain can send and receive mail.") : undefined}
        </Step>
      </ol>
    </section>
  );
}
