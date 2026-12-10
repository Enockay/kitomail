import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useUsage } from "@/api/account";
import { errorMessage } from "@/api/client";
import { domainsApi } from "@/api/domains";
import { mailboxesApi } from "@/api/mailboxes";
import { InlineAlert } from "@/components/feedback/InlineAlert";
import { StatusChip } from "@/components/feedback/StatusChip";
import { PageHeader } from "@/components/layout/PageHeader";
import { Avatar } from "@/components/ui/Avatar";
import { Button, ButtonAnchor } from "@/components/ui/Button";
import { WEBMAIL_URL } from "@/lib/webmail";
import { EmptyState } from "@/components/ui/EmptyState";
import { MobileItem, MobileList } from "@/components/ui/MobileList";
import { Select } from "@/components/ui/Field";
import { useDebounce } from "@/hooks/useDebounce";
import { timeAgo } from "@/lib/format";
import { CreateMailboxDialog } from "./CreateMailboxDialog";
import { QuotaBar } from "./QuotaBar";

export function MailboxesPage() {
  const [params, setParams] = useSearchParams();
  const [search, setSearch] = useState(params.get("q") ?? "");
  const [domainId, setDomainId] = useState("");
  const [status, setStatus] = useState("");
  const q = useDebounce(search, 300);
  const usage = useUsage().data;
  const domains = useQuery({ queryKey: ["domains"], queryFn: domainsApi.list });
  const list = useQuery({
    queryKey: ["mailboxes", q, domainId],
    queryFn: () => mailboxesApi.list({ q: q || undefined, domain_id: domainId || undefined }),
    refetchInterval: (query) => (query.state.data?.some((m) => m.status === "provisioning") ? 2000 : false),
  });
  const rows = (list.data ?? []).filter((m) => !status || m.status === status);
  const open = params.get("new") === "1";
  const openDialog = () => setParams({ new: "1" });

  return (
    <>
      <PageHeader title="Mailboxes" actions={<>
          <ButtonAnchor variant="secondary" href={WEBMAIL_URL}>Open webmail</ButtonAnchor>
          <Button onClick={openDialog}>Create mailbox</Button>
        </>}
        subtitle={usage && `${usage.mailboxes} of ${usage.plan.max_mailboxes} mailboxes used on your ${usage.plan.name} plan`} />

      <div className="flex flex-wrap gap-2.5">
        <div className="w-full sm:w-auto sm:flex-[0_1_260px]">
          <label className="sr-only" htmlFor="mb-search">Search mailboxes</label>
          <input id="mb-search" type="search" className="input" placeholder="Search addresses" value={search} onChange={(e) => setSearch(e.target.value)} />
        </div>
        <div className="min-w-0 flex-1 sm:flex-[0_1_220px]">
          <Select label="Filter by domain" hideLabel value={domainId} onChange={(e) => setDomainId(e.target.value)}>
            <option value="">All domains</option>
            {domains.data?.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </Select>
        </div>
        <div className="min-w-0 flex-1 sm:flex-[0_1_180px]">
          <Select label="Filter by status" hideLabel value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">Any status</option>
            <option value="active">Active</option>
            <option value="provisioning">Setting up</option>
            <option value="suspended">Suspended</option>
            <option value="error">Error</option>
          </Select>
        </div>
      </div>

      {list.isError && <InlineAlert>{errorMessage(list.error)}</InlineAlert>}
      {list.data?.length === 0 && !q && !domainId ? (
        <EmptyState title="No mailboxes yet" body="Create one for each person or role, like info@ or sales@."
          action={<Button onClick={openDialog}>Create mailbox</Button>} />
      ) : (
        <section className="card !pb-3 !pt-1.5">
          <MobileList>
            {rows.map((m) => (
              <MobileItem key={m.id}>
                <Link to={`/mailboxes/${m.id}`} className="flex items-center gap-3 text-text no-underline">
                  <Avatar name={m.display_name || m.local_part} keyFor={m.address} />
                  <span className="min-w-0 flex-1">
                    <span className="block text-[14.5px] font-bold">{m.display_name || m.local_part}</span>
                    <span className="block break-all font-mono text-[12.5px] text-muted">{m.address}</span>
                  </span>
                  {m.sending_paused_at ? <StatusChip tone="warn" label="Sending paused" /> : <StatusChip status={m.status} />}
                </Link>
                <div className="flex items-end justify-between gap-3 pl-[50px]">
                  <QuotaBar used={m.used_mb} quota={m.quota_mb} width={120} />
                  <span className="text-[13px] text-muted">Signed in: {timeAgo(m.last_login_at)}</span>
                </div>
              </MobileItem>
            ))}
            {rows.length === 0 && <li className="py-6 text-center text-muted">No mailboxes match.</li>}
          </MobileList>
          <div className="hidden overflow-x-auto sm:block">
          <table className="data-table min-w-[780px]">
            <thead><tr><th className="!pb-2.5 !pt-3.5">Mailbox</th><th>Status</th><th className="w-[200px]">Storage</th><th className="!text-right">Last sign in</th></tr></thead>
            <tbody>
              {rows.map((m) => (
                <tr key={m.id}>
                  <td className="py-3">
                    <Link to={`/mailboxes/${m.id}`} className="flex items-center gap-3 text-text no-underline">
                      <Avatar name={m.display_name || m.local_part} keyFor={m.address} />
                      <span className="min-w-0">
                        <span className="block text-[14.5px] font-bold">{m.display_name || m.local_part}</span>
                        <span className="block break-all font-mono text-[12.5px] text-muted">{m.address}</span>
                      </span>
                    </Link>
                  </td>
                  <td>{m.sending_paused_at ? <StatusChip tone="warn" label="Sending paused" /> : <StatusChip status={m.status} />}</td>
                  <td><QuotaBar used={m.used_mb} quota={m.quota_mb} /></td>
                  <td className="text-right text-muted">{timeAgo(m.last_login_at)}</td>
                </tr>
              ))}
              {rows.length === 0 && (
                <tr><td colSpan={4} className="py-6 text-center text-muted">No mailboxes match.</td></tr>
              )}
            </tbody>
          </table>
          </div>
        </section>
      )}
      <CreateMailboxDialog open={open} onClose={() => setParams({})} defaultDomainId={params.get("domain") ?? undefined} />
    </>
  );
}
