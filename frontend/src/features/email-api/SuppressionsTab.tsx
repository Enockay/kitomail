import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { errorMessage } from "@/api/client";
import { emailApi, type Suppression } from "@/api/emailApi";
import { InlineAlert } from "@/components/feedback/InlineAlert";
import { StatusChip, type Tone } from "@/components/feedback/StatusChip";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Dialog } from "@/components/ui/Dialog";
import { Field, Select } from "@/components/ui/Field";
import { useDebounce } from "@/hooks/useDebounce";
import { timeAgo } from "@/lib/format";

const PAGE = 50;
const REASONS: Record<string, [Tone, string]> = {
  bounce: ["danger", "Bounced"], complaint: ["danger", "Spam report"], manual: ["neutral", "Added by you"],
};

export function SuppressionsTab({ canManage }: { canManage: boolean }) {
  const qc = useQueryClient();
  const [search, setSearch] = useState("");
  const [reason, setReason] = useState("");
  const [page, setPage] = useState(0);
  const [adding, setAdding] = useState(false);
  const [removing, setRemoving] = useState<Suppression | null>(null);
  const q = useDebounce(search, 300);
  const list = useQuery({
    queryKey: ["api-suppressions", q, reason, page],
    queryFn: () => emailApi.suppressions({ q: q || undefined, reason: reason || undefined, limit: PAGE, offset: page * PAGE }),
  });
  const remove = useMutation({
    mutationFn: (email: string) => emailApi.unsuppress(email),
    onSuccess: () => { setRemoving(null); qc.invalidateQueries({ queryKey: ["api-suppressions"] }); },
  });
  const rows = list.data?.items ?? [];
  const total = list.data?.total ?? 0;

  return (
    <Card title="Suppression list"
      subtitle="Addresses your API email skips. Ones that bounced or reported spam are added automatically, which protects your domain's reputation."
      actions={canManage && <Button variant="secondary" onClick={() => setAdding(true)}>Add address</Button>}>
      <div className="mb-3 flex flex-wrap gap-2.5">
        <div className="w-full sm:w-auto sm:flex-[0_1_280px]">
          <label className="sr-only" htmlFor="sup-search">Search addresses</label>
          <input id="sup-search" type="search" className="input" placeholder="Search addresses" value={search}
            onChange={(e) => { setSearch(e.target.value); setPage(0); }} />
        </div>
        <div className="min-w-0 flex-1 sm:flex-[0_1_200px]">
          <Select label="Filter by reason" hideLabel value={reason} onChange={(e) => { setReason(e.target.value); setPage(0); }}>
            <option value="">Any reason</option>
            <option value="bounce">Bounced</option>
            <option value="complaint">Spam report</option>
            <option value="manual">Added by you</option>
          </Select>
        </div>
      </div>
      {list.isError && <InlineAlert>{errorMessage(list.error)}</InlineAlert>}
      <ul className="m-0 list-none p-0">
        {rows.map((r) => {
          const [tone, label] = REASONS[r.reason] ?? ["neutral", r.reason];
          return (
            <li key={r.email} className="flex flex-wrap items-center gap-3 border-t border-border py-3 first:border-t-0">
              <div className="min-w-0 flex-1 basis-full sm:basis-0">
                <div className="break-all font-mono text-[13.5px] font-semibold">{r.email}</div>
                <div className="text-[13px] text-muted">
                  {timeAgo(r.created_at)}{r.detail && r.reason !== "manual" ? ` · ${r.detail}` : ""}
                </div>
              </div>
              <StatusChip tone={tone} label={label} />
              {canManage && <Button variant="secondary" onClick={() => setRemoving(r)}>Remove</Button>}
            </li>
          );
        })}
        {list.data && rows.length === 0 && (
          <li className="py-6 text-center text-muted">{q || reason ? "No addresses match." : "Nothing here yet. That is a good sign."}</li>
        )}
      </ul>
      {total > PAGE && (
        <div className="mt-3 flex items-center justify-between text-[13.5px] text-muted">
          <span>{page * PAGE + 1}–{Math.min(total, (page + 1) * PAGE)} of {total.toLocaleString()}</span>
          <div className="flex gap-2">
            <Button variant="secondary" disabled={page === 0} onClick={() => setPage(page - 1)}>Previous</Button>
            <Button variant="secondary" disabled={(page + 1) * PAGE >= total} onClick={() => setPage(page + 1)}>Next</Button>
          </div>
        </div>
      )}
      <AddDialog open={adding} onClose={() => setAdding(false)} />
      <Dialog open={!!removing} onClose={() => setRemoving(null)} title={`Remove ${removing?.email}?`}>
        <p className="mt-0 text-[14.5px] text-muted">
          {removing?.reason === "manual"
            ? "Your API email will reach this address again."
            : "Only do this if you know the address works now. Mailing addresses that bounce or complain gets your domain's mail sent to spam, or blocked."}
        </p>
        {remove.isError && <InlineAlert>{errorMessage(remove.error)}</InlineAlert>}
        <div className="mt-4 flex justify-end gap-2.5">
          <Button variant="secondary" onClick={() => setRemoving(null)}>Cancel</Button>
          <Button variant="danger" loading={remove.isPending} onClick={() => removing && remove.mutate(removing.email)}>Remove</Button>
        </div>
      </Dialog>
    </Card>
  );
}

function AddDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const qc = useQueryClient();
  const [email, setEmail] = useState("");
  const add = useMutation({
    mutationFn: () => emailApi.suppress(email.trim()),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["api-suppressions"] }); close(); },
  });
  const close = () => { setEmail(""); add.reset(); onClose(); };
  const submit = (e: FormEvent) => { e.preventDefault(); if (email.trim()) add.mutate(); };
  return (
    <Dialog open={open} onClose={close} title="Stop emailing an address">
      <form onSubmit={submit} className="flex flex-col gap-3.5">
        <Field label="Email address" name="sup-email" type="email" required autoFocus value={email}
          onChange={(e) => setEmail(e.target.value)} hint="For example someone who asked you to stop. Your API email will skip it." />
        {add.isError && <InlineAlert>{errorMessage(add.error)}</InlineAlert>}
        <div className="flex justify-end gap-2.5">
          <Button type="button" variant="secondary" onClick={close}>Cancel</Button>
          <Button type="submit" loading={add.isPending} disabled={!email.trim()}>Add</Button>
        </div>
      </form>
    </Dialog>
  );
}
