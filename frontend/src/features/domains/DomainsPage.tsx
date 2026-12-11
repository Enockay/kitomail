import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { useUsage } from "@/api/account";
import { errorMessage } from "@/api/client";
import { connectionsApi, domainsApi, type Domain } from "@/api/domains";
import { mailboxesApi } from "@/api/mailboxes";
import { InlineAlert } from "@/components/feedback/InlineAlert";
import { StatusChip, Tag } from "@/components/feedback/StatusChip";
import { PageHeader } from "@/components/layout/PageHeader";
import { ButtonLink } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { MobileItem, MobileList } from "@/components/ui/MobileList";
import { formatDate, timeAgo } from "@/lib/format";

const TRANSIENT = ["pending", "awaiting_dns", "verifying"];
type Filter = "all" | "healthy" | "attention";

const needsAttention = (d: Domain) => d.status === "degraded" || d.status === "error" || (d.status === "active" && d.health !== "healthy");

export function DomainsPage() {
  const [filter, setFilter] = useState<Filter>("all");
  const usage = useUsage().data;
  const q = useQuery({
    queryKey: ["domains"], queryFn: domainsApi.list,
    refetchInterval: (query) => (query.state.data?.some((d) => TRANSIENT.includes(d.status)) ? 5000 : false),
  });
  const boxes = useQuery({ queryKey: ["mailboxes", ""], queryFn: () => mailboxesApi.list({}) });
  const conns = useQuery({ queryKey: ["dns-connections"], queryFn: connectionsApi.list });
  const connLabel = (id: string | null) => conns.data?.find((c) => c.id === id)?.label;

  const all = q.data ?? [];
  const counts = { all: all.length, healthy: all.filter((d) => d.health === "healthy").length, attention: all.filter(needsAttention).length };
  const rows = all.filter((d) => filter === "all" || (filter === "healthy" ? d.health === "healthy" : needsAttention(d)));
  const add = <ButtonLink to="/domains/new">Add domain</ButtonLink>;

  return (
    <>
      <PageHeader title="Domains" actions={add}
        subtitle={usage && `${usage.domains} of ${usage.plan.max_domains} domains used on your ${usage.plan.name} plan`} />
      {q.isError && <InlineAlert>{errorMessage(q.error)}</InlineAlert>}

      {all.length === 0 && q.isSuccess ? (
        <EmptyState title="No domains yet" body="Add the domain you want email on, such as yourbusiness.co.ke." action={add} />
      ) : (
        <>
          <div className="flex flex-wrap gap-2" role="group" aria-label="Filter domains">
            {([["all", "All"], ["healthy", "Healthy"], ["attention", "Needs attention"]] as const).map(([k, label]) => (
              <button key={k} type="button" aria-pressed={filter === k} onClick={() => setFilter(k)}
                className={`min-h-[40px] rounded-full px-4 text-sm ${filter === k ? "bg-navy font-bold text-white" : "border border-border bg-surface font-semibold text-text"}`}>
                {label} {counts[k]}
              </button>
            ))}
          </div>

          <section className="card !pb-3 !pt-1.5">
            <MobileList>
              {rows.map((d) => (
                <MobileItem key={d.id}>
                  <div className="flex items-center justify-between gap-2">
                    <Link to={`/domains/${d.id}`} className="min-w-0 break-all font-mono text-sm font-medium text-text no-underline">{d.name}</Link>
                    <StatusChip status={d.status === "active" ? d.health : d.status} />
                  </div>
                  <div className="flex flex-wrap gap-x-4 gap-y-1 text-[13px] text-muted">
                    <span>{d.dns_mode === "auto" ? `${connLabel(d.dns_connection_id) ?? "Provider"}, automatic` : "Manual DNS"}</span>
                    <span>Relay {d.relay_enabled ? "on" : "off"}</span>
                    <span>{(boxes.data ?? []).filter((m) => m.domain_id === d.id).length} mailboxes</span>
                    <span>Checked {d.last_dns_check_at ? timeAgo(d.last_dns_check_at).toLowerCase() : "not yet"}</span>
                  </div>
                </MobileItem>
              ))}
            </MobileList>
            <div className="hidden overflow-x-auto sm:block">
            <table className="data-table min-w-[780px]">
              <thead><tr><th className="!pb-2.5 !pt-3.5">Domain</th><th>Status</th><th>DNS</th><th>Outbound relay</th><th>Last check</th><th className="!text-right">Mailboxes</th></tr></thead>
              <tbody>
                {rows.map((d) => (
                  <tr key={d.id}>
                    <td className="py-4"><Link to={`/domains/${d.id}`} className="font-mono text-sm font-medium text-text no-underline">{d.name}</Link></td>
                    <td><StatusChip status={d.status === "active" ? d.health : d.status} /></td>
                    <td className="text-muted">{d.dns_mode === "auto" ? `${connLabel(d.dns_connection_id) ?? "Provider"}, automatic` : "Manual"}</td>
                    <td><Tag tone={d.relay_enabled ? "info" : "neutral"}>{d.relay_enabled ? "On" : "Off"}</Tag></td>
                    <td className="text-muted">{d.last_dns_check_at ? timeAgo(d.last_dns_check_at) : "Not yet"}</td>
                    <td className="text-right font-semibold">{(boxes.data ?? []).filter((m) => m.domain_id === d.id).length}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            </div>
          </section>
        </>
      )}

      <section className="card max-w-[720px]">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="h2">DNS connections</h2>
          <Link to="/domains/new" className="text-sm font-bold text-primary no-underline">Connect another</Link>
        </div>
        {conns.data?.length === 0 && <p className="text-[14.5px] text-muted">No connections yet. You can connect Spaceship, cPanel and others while adding a domain.</p>}
        <div className="flex flex-col gap-2.5">
          {conns.data?.map((c) => (
            <div key={c.id} className="flex items-center gap-3.5 rounded-xl border border-border px-4 py-3.5">
              <div className="grid h-10 w-10 place-items-center rounded-[10px] bg-primary-soft font-extrabold text-primary">{c.provider[0].toUpperCase()}</div>
              <div className="min-w-0 flex-1">
                <div className="text-[15px] font-bold">{c.label}</div>
                <div className="text-[13px] text-muted">
                  {c.last_error ?? (c.last_verified_at ? `Verified ${formatDate(c.last_verified_at)}` : "Not checked yet")}
                </div>
              </div>
              <StatusChip status={c.status === "ok" ? "active" : c.status === "invalid" ? "error" : "pending"}
                label={c.status === "ok" ? "Working" : c.status === "invalid" ? "Not working" : "Checking"} />
            </div>
          ))}
        </div>
        <p className="mt-3 text-[13.5px] text-muted">Domains without a connection show the records to copy by hand, and we check them for you.</p>
      </section>
    </>
  );
}
