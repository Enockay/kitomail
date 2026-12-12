import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { errorMessage } from "@/api/client";
import { SUPPORT_EMAIL, supportApi, TOPICS, type AdminSupport } from "@/api/support";
import { InlineAlert } from "@/components/feedback/InlineAlert";
import { StatusChip } from "@/components/feedback/StatusChip";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { timeAgo } from "@/lib/format";

const FILTERS = [["open", "Open"], ["closed", "Closed"], ["", "All"]] as const;
const KINDS = [["", "Everything"], ["question", "Questions"], ["idea", "Ideas"]] as const;
const topicName = (t: string) => TOPICS.find(([v]) => v === t)?.[1] ?? t;

export function AdminSupportPage() {
  const qc = useQueryClient();
  const [status, setStatus] = useState<string>("open");
  const [kind, setKind] = useState<string>("");
  const [open, setOpen] = useState<string | null>(null);
  const list = useQuery({
    queryKey: ["admin", "support", status, kind],
    queryFn: () => supportApi.adminList({ status: status || undefined, kind: kind || undefined }),
    refetchInterval: 60_000,
  });
  const change = useMutation({
    mutationFn: ({ id, close }: { id: string; close: boolean }) => (close ? supportApi.close(id) : supportApi.reopen(id)),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin", "support"] }),
  });
  const items = list.data?.items ?? [];
  return (
    <>
      <PageHeader title="Support"
        subtitle={list.data ? `${list.data.open} open · messages from the Support button. Each one also went to ${SUPPORT_EMAIL}; reply there.` : " "} />
      <div className="flex flex-wrap items-center gap-2">
        {FILTERS.map(([v, l]) => (
          <button key={v} type="button" aria-pressed={status === v} onClick={() => setStatus(v)}
            className={`rounded-full border px-3.5 py-1.5 text-[14px] font-semibold ${status === v ? "border-navy bg-navy text-white" : "border-border bg-surface"}`}>{l}</button>
        ))}
        <span className="mx-1 h-5 w-px bg-border" />
        {KINDS.map(([v, l]) => (
          <button key={v} type="button" aria-pressed={kind === v} onClick={() => setKind(v)}
            className={`rounded-full border px-3.5 py-1.5 text-[14px] font-semibold ${kind === v ? "border-primary bg-primary-soft text-primary-ink" : "border-border bg-surface"}`}>{l}</button>
        ))}
      </div>
      {change.isError && <InlineAlert>{errorMessage(change.error)}</InlineAlert>}
      <Card>
        {list.isLoading ? <p className="text-muted">Loading…</p> : items.length === 0 ? (
          <EmptyState title={status === "open" ? "Nothing waiting" : "No requests"} body="Messages customers send from the Support button appear here." />
        ) : (
          <ul className="m-0 list-none divide-y divide-border p-0">
            {items.map((r) => (
              <Row key={r.id} r={r} expanded={open === r.id} onToggle={() => setOpen(open === r.id ? null : r.id)}
                busy={change.isPending && change.variables?.id === r.id}
                onStatus={(close) => change.mutate({ id: r.id, close })} />
            ))}
          </ul>
        )}
      </Card>
    </>
  );
}

function Row({ r, expanded, onToggle, busy, onStatus }:
  { r: AdminSupport; expanded: boolean; onToggle: () => void; busy: boolean; onStatus: (close: boolean) => void }) {
  const reply = `mailto:${r.user_email}?subject=${encodeURIComponent(`Re: [${r.number}] ${r.subject}`)}`;
  return (
    <li className="py-3.5">
      <button type="button" onClick={onToggle} aria-expanded={expanded} className="block w-full text-left">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="min-w-0 text-[15.5px] font-bold text-text">{r.subject}</span>
          <span className="flex items-center gap-2">
            {r.kind === "idea" ? <StatusChip tone="info" label="Idea" dot={false} /> : <StatusChip tone="neutral" label={topicName(r.topic)} dot={false} />}
            {r.status === "open" ? <StatusChip tone="warn" label="Open" /> : <StatusChip tone="ok" label="Closed" />}
          </span>
        </div>
        <div className="mt-0.5 text-[13.5px] text-muted">
          <span className="font-mono">{r.number}</span> · {r.user_name ? `${r.user_name} · ` : ""}{r.user_email} · {r.account_name} · {timeAgo(r.created_at)}
        </div>
        {!expanded && <div className="mt-1 line-clamp-1 text-[14px] text-muted">{r.message}</div>}
      </button>
      {expanded && (
        <div className="mt-3 flex flex-col gap-3">
          <div className="whitespace-pre-wrap rounded-xl bg-bg p-4 text-[14.5px] leading-relaxed">{r.message}</div>
          <div className="text-[13px] text-muted">
            Sent from <span className="font-mono">{r.page ?? "unknown page"}</span> ·{" "}
            <Link to={`/admin/customers/${r.account_id}`}>Open {r.account_name}</Link>
          </div>
          <div className="flex flex-wrap gap-2">
            <a href={reply} className="inline-flex items-center rounded-[10px] bg-primary px-4 py-2.5 text-[14.5px] font-bold text-white no-underline hover:brightness-110">Reply by email</a>
            {r.status === "open"
              ? <Button variant="secondary" loading={busy} onClick={() => onStatus(true)}>Mark as done</Button>
              : <Button variant="secondary" loading={busy} onClick={() => onStatus(false)}>Reopen</Button>}
          </div>
        </div>
      )}
    </li>
  );
}
