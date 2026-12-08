import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { accountApi, formatMb, useUsage } from "@/api/account";
import { domainsApi } from "@/api/domains";
import { mailboxesApi } from "@/api/mailboxes";
import { StatusChip } from "@/components/feedback/StatusChip";
import { PageHeader } from "@/components/layout/PageHeader";
import { ButtonLink } from "@/components/ui/Button";
import { Icon, iconForAction } from "@/components/ui/Icon";
import { MobileItem, MobileList } from "@/components/ui/MobileList";
import { Ring } from "@/components/ui/Ring";
import { CheckTags } from "@/features/domains/CheckTags";
import { useDomainChecks } from "@/features/domains/useDomainChecks";
import { describeAction, greeting, timeAgo } from "@/lib/format";
import { useCurrentRole, useMe } from "@/routes/guards";

function StatTile({ label, value, note, tag }: { label: string; value: string; note: string; tag?: string }) {
  return (
    <div className="card !py-[18px] px-5">
      <div className="flex items-center justify-between gap-2">
        <span className="text-sm font-semibold text-muted">{label}</span>
        {tag && <span className="rounded-full bg-neutral-soft px-2.5 py-0.5 text-[12.5px] font-bold text-neutral">{tag}</span>}
      </div>
      <div className="mt-2 text-[30px] font-extrabold leading-tight tracking-[-0.03em]">{value}</div>
      <div className="mt-1.5 text-[13px] text-muted">{note}</div>
    </div>
  );
}

export function DashboardPage() {
  const me = useMe().data;
  const role = useCurrentRole();
  const isAdmin = role === "owner" || role === "admin";
  const usage = useUsage().data;
  const domains = useQuery({ queryKey: ["domains"], queryFn: domainsApi.list });
  const boxes = useQuery({ queryKey: ["mailboxes", ""], queryFn: () => mailboxesApi.list({}) });
  const activity = useQuery({ queryKey: ["audit"], queryFn: () => accountApi.audit(6), enabled: isAdmin });
  const checks = useDomainChecks(domains.data);

  const live = (domains.data ?? []).filter((d) => d.status === "active" || d.status === "degraded");
  const healthy = live.filter((d) => d.health === "healthy");
  const troubled = (domains.data ?? []).filter((d) => d.status === "degraded" || d.status === "error" || d.health === "broken");
  const fullBoxes = (boxes.data ?? []).filter((m) => m.quota_mb && m.used_mb / m.quota_mb >= 0.8);
  const boxCount = (id: string) => (boxes.data ?? []).filter((m) => m.domain_id === id).length;

  const first = me?.full_name?.split(" ")[0];
  const summary = !domains.data?.length
    ? "Add your first domain to start."
    : troubled.length
      ? `${healthy.length} ${healthy.length === 1 ? "domain is" : "domains are"} healthy. ${troubled.length} ${troubled.length === 1 ? "needs" : "need"} attention.`
      : `All ${live.length || ""} active domains are healthy.`.replace("  ", " ");

  return (
    <>
      <PageHeader
        title={`${greeting()}${first ? `, ${first}` : ""}`}
        subtitle={summary}
        actions={isAdmin && <>
          <ButtonLink variant="secondary" to="/mailboxes?new=1">Create mailbox</ButtonLink>
          <ButtonLink to="/domains/new">Add domain</ButtonLink>
        </>}
      />

      {usage && (
        <div className="grid gap-4 [grid-template-columns:repeat(auto-fit,minmax(220px,1fr))]">
          <StatTile label="Domains" value={`${usage.domains} of ${usage.plan.max_domains}`} note={`${usage.plan.name} plan limit`} />
          <StatTile label="Mailboxes" value={`${usage.mailboxes} of ${usage.plan.max_mailboxes}`}
            note={usage.mailboxes_near_quota ? `${usage.mailboxes_near_quota} near quota` : "None near quota"} />
          <StatTile label="Storage used" value={formatMb(usage.storage_used_mb)}
            note={`Of ${formatMb(usage.storage_allowed_mb)} allocated to mailboxes`} />
        </div>
      )}

      <div className="flex flex-wrap gap-4">
        <section className="card flex min-w-0 flex-[2_1_520px] flex-col">
          <div className="mb-1.5 flex items-center justify-between">
            <h2 className="h2">Your domains</h2>
            <Link to="/domains" className="text-sm font-bold text-primary no-underline">View all</Link>
          </div>
          {domains.data?.length === 0 ? (
            <p className="text-[14.5px] text-muted">No domains yet.</p>
          ) : (
            <>
            <MobileList>
              {domains.data?.slice(0, 6).map((d) => (
                <MobileItem key={d.id}>
                  <div className="flex items-center justify-between gap-2">
                    <Link to={`/domains/${d.id}`} className="min-w-0 break-all font-mono text-sm font-medium text-text no-underline">{d.name}</Link>
                    <StatusChip status={d.status === "active" ? d.health : d.status} />
                  </div>
                  <div className="flex items-center justify-between gap-2">
                    <CheckTags checks={checks[d.id]} />
                    <span className="text-[13px] text-muted">{boxCount(d.id)} mailboxes</span>
                  </div>
                </MobileItem>
              ))}
            </MobileList>
            <div className="hidden overflow-x-auto sm:block">
              <table className="data-table min-w-[620px]">
                <thead><tr><th>Domain</th><th>Status</th><th>Checks</th><th className="!text-right">Mailboxes</th></tr></thead>
                <tbody>
                  {domains.data?.slice(0, 6).map((d) => (
                    <tr key={d.id}>
                      <td className="py-3.5"><Link to={`/domains/${d.id}`} className="font-mono text-sm font-medium text-text no-underline">{d.name}</Link></td>
                      <td><StatusChip status={d.status === "active" ? d.health : d.status} /></td>
                      <td><CheckTags checks={checks[d.id]} /></td>
                      <td className="text-right font-semibold">{boxCount(d.id)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            </>
          )}
        </section>

        <section className="card flex min-w-0 flex-[1_1_280px] flex-col">
          <h2 className="h2 mb-3.5">Domain health</h2>
          <div className="flex items-center gap-5">
            <Ring value={healthy.length} total={live.length} color="var(--ok)" caption="healthy"
              label={`${healthy.length} of ${live.length} active domains healthy`} />
            <div className="flex flex-col gap-2.5 text-sm font-semibold">
              <span className="inline-flex items-center gap-2"><span className="h-2.5 w-2.5 rounded-full bg-ok" />{healthy.length} healthy</span>
              <span className="inline-flex items-center gap-2"><span className="h-2.5 w-2.5 rounded-full bg-[var(--danger-strong)]" />{live.length - healthy.length} need a fix</span>
            </div>
          </div>
          {troubled[0] && (
            <div className="mt-auto pt-4">
              <Link to={`/domains/${troubled[0].id}`} className="text-sm font-bold text-primary no-underline">Fix {troubled[0].name}</Link>
            </div>
          )}
        </section>
      </div>

      <div className="flex flex-wrap gap-4">
        {isAdmin && (
          <section className="card min-w-0 flex-[1_1_420px]">
            <h2 className="h2 mb-2">Recent activity</h2>
            {activity.data?.length === 0 && <p className="text-[14.5px] text-muted">Nothing yet.</p>}
            {activity.data?.map((a) => (
              <div key={a.id} className="flex items-center gap-3 border-t border-border py-[11px]">
                <span className="grid h-8 w-8 flex-none place-items-center rounded-[9px] bg-primary-soft text-primary">
                  <Icon name={iconForAction(a.action)} size={16} strokeWidth={2} />
                </span>
                <span className="min-w-0 flex-1 text-[14.5px] font-semibold">{describeAction(a.action, a.meta)}</span>
                <span className="whitespace-nowrap text-[13px] text-muted">{timeAgo(a.created_at)}</span>
              </div>
            ))}
          </section>
        )}
        <section className="card min-w-0 flex-[1_1_300px]">
          <h2 className="h2 mb-2">Needs attention</h2>
          {troubled.length === 0 && fullBoxes.length === 0 && (
            <p className="border-t border-border pt-3.5 text-[14.5px] text-muted">Nothing right now.</p>
          )}
          {troubled.map((d) => (
            <div key={d.id} className="border-t border-border py-3.5">
              <span className="inline-block rounded-full bg-danger-soft px-2.5 py-0.5 text-[12.5px] font-bold text-danger">
                {d.status === "error" ? "Setup failed" : "DNS problem"}
              </span>
              <div className="mb-0.5 mt-2 text-[14.5px] font-bold">{d.name} {d.status === "error" ? "could not be set up" : "has a DNS record wrong"}</div>
              {d.error && <div className="mb-2.5 text-[13.5px] text-muted">{d.error}</div>}
              <Link to={`/domains/${d.id}`} className="text-sm font-bold text-primary no-underline">Review the fix</Link>
            </div>
          ))}
          {fullBoxes.length > 0 && (
            <div className="border-t border-border pt-3.5">
              <span className="inline-block rounded-full bg-warn-soft px-2.5 py-0.5 text-[12.5px] font-bold text-warn">Storage</span>
              <div className="mb-0.5 mt-2 text-[14.5px] font-bold">
                {fullBoxes.length} {fullBoxes.length === 1 ? "mailbox is" : "mailboxes are"} above 80% of quota
              </div>
              <div className="text-[13.5px] text-muted">Raise the quota or ask owners to clear mail.</div>
            </div>
          )}
        </section>
      </div>
    </>
  );
}
