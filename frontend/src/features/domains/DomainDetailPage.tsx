import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { errorMessage } from "@/api/client";
import { connectionsApi, domainsApi, type Plan, providersApi } from "@/api/domains";
import { mailboxesApi } from "@/api/mailboxes";
import { InlineAlert } from "@/components/feedback/InlineAlert";
import { ProgressSteps } from "@/components/feedback/ProgressSteps";
import { StatusChip } from "@/components/feedback/StatusChip";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button, ButtonLink } from "@/components/ui/Button";
import { KeyValue } from "@/components/ui/Card";
import { Ring } from "@/components/ui/Ring";
import { formatDate, timeAgo } from "@/lib/format";
import { DOMAIN_STEPS } from "./AddDomainWizard";
import { ChangePlanReview } from "./ChangePlanReview";
import { DnsHealthTable, RECORD_LABELS } from "./DnsHealthTable";
import { DnsProgress, isSettling } from "./DnsProgress";

const TRANSIENT = ["pending", "awaiting_dns", "verifying"];
const STEP_OF: Record<string, number> = { pending: 1, awaiting_dns: 2, verifying: 3, active: 5, degraded: 5 };
const DKIM_ROTATION_DAYS = 90;

export function DomainDetailPage() {
  const { id = "" } = useParams();
  const qc = useQueryClient();
  const poll = (busy: boolean) => (busy ? 3000 : false);
  // Keep refreshing while a change is settling, also on a live domain being repaired.
  const settlingNow = () => isSettling(qc.getQueryData<Plan | null>(["domain", id, "plan"]),
    qc.getQueryData<{ status: string }>(["domain", id])?.status ?? "");

  const domain = useQuery({ queryKey: ["domain", id], queryFn: () => domainsApi.get(id),
    refetchInterval: (q) => poll(TRANSIENT.includes(q.state.data?.status ?? "") || settlingNow()) });
  const busy = TRANSIENT.includes(domain.data?.status ?? "");
  const records = useQuery({ queryKey: ["domain", id, "dns"], queryFn: () => domainsApi.records(id),
    enabled: !!domain.data, refetchInterval: () => poll(busy || settlingNow()) });
  const auto = domain.data?.dns_mode === "auto";
  const plan = useQuery({ queryKey: ["domain", id, "plan"], queryFn: () => domainsApi.latestPlan(id),
    enabled: auto, refetchInterval: () => poll(busy || settlingNow()) });
  const conns = useQuery({ queryKey: ["dns-connections"], queryFn: connectionsApi.list, enabled: auto });
  const boxes = useQuery({ queryKey: ["mailboxes", "domain", id], queryFn: () => mailboxesApi.list({ domain_id: id }) });
  // For records added by hand: name the company running the DNS, to show its quirks next to the records.
  const dnsHost = useQuery({ queryKey: ["dns-detect", domain.data?.name], queryFn: () => providersApi.detect(domain.data!.name),
    enabled: !!domain.data && !auto, staleTime: 10 * 60_000, retry: false });

  const refresh = () => qc.invalidateQueries({ queryKey: ["domain", id] });
  const check = useMutation({ mutationFn: () => domainsApi.checkNow(id), onSuccess: refresh });
  const rebuild = useMutation({ mutationFn: () => domainsApi.buildPlan(id), onSuccess: refresh });
  const retry = useMutation({ mutationFn: () => domainsApi.retry(id), onSuccess: refresh });

  if (domain.isError) return <InlineAlert>{errorMessage(domain.error)}</InlineAlert>;
  const d = domain.data;
  if (!d) return <p className="text-muted">Loading…</p>;

  const provider = conns.data?.find((c) => c.id === d.dns_connection_id)?.label ?? "your DNS provider";
  const live = d.status === "active" || d.status === "degraded";
  const recs = records.data ?? [];
  const okCount = recs.filter((r) => r.observed_status === "ok").length;
  const settling = auto && isSettling(plan.data, d.status);
  const broken = settling ? [] : recs.filter((r) => r.observed_status === "missing" || r.observed_status === "mismatch");
  const progressPlan = auto && plan.data && plan.data.status !== "draft" && plan.data.status !== "cancelled"
    && (busy || settling || plan.data.status === "failed") ? plan.data : null;
  const draftPlan = auto && plan.data?.status === "draft" ? plan.data : null;
  const nextRotation = d.dkim_rotated_at
    ? new Date(new Date(d.dkim_rotated_at).getTime() + DKIM_ROTATION_DAYS * 86400_000).toISOString() : null;

  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3.5">
        <div className="flex flex-wrap items-center gap-3.5">
          <PageHeader mono title={d.name} />
          <StatusChip status={live ? (d.status === "degraded" ? "degraded" : d.health) : d.status} />
        </div>
        <span className="text-sm text-muted">{d.last_dns_check_at ? `Last checked ${timeAgo(d.last_dns_check_at).toLowerCase()}` : "Not checked yet"}</span>
      </div>

      {!live && <ProgressSteps steps={DOMAIN_STEPS} current={STEP_OF[d.status] ?? 1} error={d.status === "error"} />}

      {d.error && (
        <InlineAlert title="Something needs attention"
          action={d.status === "error" && <Button variant="danger" loading={retry.isPending} onClick={() => retry.mutate()}>Try again</Button>}>
          {d.error}
        </InlineAlert>
      )}

      {live && broken.length > 0 && (
        <InlineAlert
          title={broken.length === 1 ? `The ${RECORD_LABELS[broken[0].purpose] ?? broken[0].purpose} record is ${broken[0].observed_status === "missing" ? "missing" : "wrong"}` : `${broken.length} records are wrong`}
          action={auto && <Button variant="danger" loading={rebuild.isPending} onClick={() => rebuild.mutate()}>Restore {broken.length === 1 ? "record" : "records"}</Button>}>
          {broken.some((r) => r.purpose === "dkim")
            ? "Outgoing mail from this domain is not signed, so Gmail and Outlook may send it to spam."
            : manualHint(auto)}
        </InlineAlert>
      )}

      {d.status === "pending" && <InlineAlert tone="info" title="Preparing the mail server">Creating the domain and its DKIM key. This takes a few seconds.</InlineAlert>}

      {progressPlan && recs.length > 0 && (
        <DnsProgress plan={progressPlan} records={recs} domainStatus={d.status} provider={provider} lastCheck={d.last_dns_check_at} activatedAt={d.activated_at} />
      )}

      {draftPlan && <ChangePlanReview domainId={id} domainName={d.name} plan={draftPlan} providerName={provider} />}

      {live && (
        <section className="card flex flex-wrap items-center justify-between gap-3">
          <p className="text-[14.5px]"><b>{boxes.data?.length ?? 0}</b> {boxes.data?.length === 1 ? "mailbox" : "mailboxes"} on this domain.</p>
          <ButtonLink to={`/mailboxes?new=1&domain=${d.id}`}>Create a mailbox</ButtonLink>
        </section>
      )}

      {!draftPlan && recs.length > 0 && (
        <div className="flex flex-wrap items-start gap-4">
          {live && (
            <section className="card flex w-full flex-col items-center gap-3 sm:w-auto sm:min-w-[240px] sm:flex-[0_1_260px]">
              <Ring size={132} value={okCount} total={recs.length} caption="records OK"
                color={okCount === recs.length ? "var(--ok)" : "var(--warn-strong)"} label={`${okCount} of ${recs.length} DNS records correct`} />
              <div className="text-center text-sm text-muted">
                {okCount === recs.length ? "Every record is correct." : `Fixing ${recs.length - okCount === 1 ? "one record" : `${recs.length - okCount} records`} brings this domain back to full health.`}
              </div>
            </section>
          )}
          <section className="card min-w-0 flex-[1_1_560px]">
            <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="h2">DNS records</h2>
                {!auto && <div className="text-[14.5px] text-muted">Add these at your DNS provider. We check them automatically.</div>}
              </div>
              <div className="flex gap-2">
                {auto && <Button variant="secondary" loading={rebuild.isPending} onClick={() => rebuild.mutate()}>Rebuild plan</Button>}
                <Button variant="soft" loading={check.isPending} onClick={() => check.mutate()}>Check now</Button>
              </div>
            </div>
            <DnsHealthTable records={recs} manual={!auto} domain={d.name} dnsHost={dnsHost.data?.dns_host} settling={settling} />
          </section>
        </div>
      )}

      {live && (
        <div className="flex flex-wrap gap-4">
          <section className="card min-w-0 flex-[1_1_300px]">
            <h2 className="h2 mb-2">DKIM key</h2>
            <KeyValue label="Selector"><span className="font-mono text-[13.5px] font-medium">{d.dkim_selector}</span></KeyValue>
            <KeyValue label="Created">{formatDate(d.dkim_rotated_at)}</KeyValue>
            <KeyValue label="Next rotation"><span className="font-semibold">{formatDate(nextRotation)}</span></KeyValue>
          </section>
          <section className="card min-w-0 flex-[1_1_300px]">
            <h2 className="h2 mb-2">DNS</h2>
            <KeyValue label="Method">{auto ? `${provider}, automatic` : "Manual"}</KeyValue>
            <KeyValue label="Outbound relay">{d.relay_enabled ? "On" : "Off"}</KeyValue>
            <KeyValue label="Active since">{formatDate(d.activated_at)}</KeyValue>
          </section>
        </div>
      )}

      <Link to="/domains" className="text-sm font-bold text-primary no-underline">Back to domains</Link>
    </>
  );
}

function manualHint(auto: boolean) {
  return auto ? "Someone changed the records at your DNS provider. Restore them with one click."
    : "Check the values below at your DNS provider. We check again automatically.";
}
