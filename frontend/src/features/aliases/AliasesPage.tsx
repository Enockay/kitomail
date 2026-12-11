import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent, type KeyboardEvent } from "react";
import { Link } from "react-router-dom";
import { useUsage } from "@/api/account";
import { aliasesApi, type Alias } from "@/api/aliases";
import { errorMessage } from "@/api/client";
import { domainsApi } from "@/api/domains";
import { mailboxesApi } from "@/api/mailboxes";
import { InlineAlert } from "@/components/feedback/InlineAlert";
import { StatusChip } from "@/components/feedback/StatusChip";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/Button";
import { Dialog } from "@/components/ui/Dialog";
import { EmptyState } from "@/components/ui/EmptyState";
import { Field, Select } from "@/components/ui/Field";
import { Icon } from "@/components/ui/Icon";
import { useDebounce } from "@/hooks/useDebounce";
import { useCurrentRole } from "@/routes/guards";

const USABLE = ["active", "degraded"];
const MAX = 10;
const EMAIL = /^[^@\s,;<>"']+@[^@\s,;<>"']+\.[a-z]{2,}$/i;

/** Aliases: extra addresses (sales@, info@) that deliver to mailboxes or other addresses. */
export function AliasesPage() {
  const role = useCurrentRole();
  const canManage = role === "owner" || role === "admin";
  const qc = useQueryClient();
  const usage = useUsage().data;
  const [search, setSearch] = useState("");
  const [domainId, setDomainId] = useState("");
  const [editing, setEditing] = useState<Alias | "new" | null>(null);
  const [deleting, setDeleting] = useState<Alias | null>(null);
  const q = useDebounce(search, 300);
  const domains = useQuery({ queryKey: ["domains"], queryFn: domainsApi.list });
  const list = useQuery({
    queryKey: ["aliases", q, domainId],
    queryFn: () => aliasesApi.list({ q: q || undefined, domain_id: domainId || undefined }),
    refetchInterval: (query) => (query.state.data?.some((a) => a.status === "provisioning") ? 2000 : false),
  });
  const refresh = () => { void qc.invalidateQueries({ queryKey: ["aliases"] }); void qc.invalidateQueries({ queryKey: ["usage"] }); };
  const remove = useMutation({ mutationFn: (id: string) => aliasesApi.remove(id), onSuccess: () => { setDeleting(null); refresh(); } });
  const retry = useMutation({ mutationFn: (id: string) => aliasesApi.retry(id), onSuccess: refresh });
  const rows = list.data ?? [];
  const usable = domains.data?.filter((d) => USABLE.includes(d.status)) ?? [];
  const full = !!usage && usage.aliases >= usage.plan.max_aliases;
  const newButton = canManage && (
    <Button onClick={() => setEditing("new")} disabled={full || usable.length === 0}>New alias</Button>
  );

  return (
    <>
      <PageHeader title="Aliases" actions={newButton}
        subtitle={usage ? `${usage.aliases} of ${usage.plan.max_aliases} aliases used on your ${usage.plan.name} plan. `
          + "An alias is an extra address, like sales@, whose mail goes to one or more mailboxes." : undefined} />

      {full && <InlineAlert tone="warn" title="You have used every alias on your plan">
        Delete one you no longer need, or <Link to="/billing">move to a bigger plan</Link>.</InlineAlert>}
      {domains.data && usable.length === 0 && (
        <InlineAlert tone="warn" title="No domain is ready yet">
          Aliases work on domains whose DNS is set up. <Link to="/domains">Finish a domain</Link> first.
        </InlineAlert>
      )}
      {list.isError && <InlineAlert>{errorMessage(list.error)}</InlineAlert>}

      {list.data?.length === 0 && !q && !domainId ? (
        <EmptyState title="No aliases yet"
          body="Give your business addresses like sales@, info@ or support@ without paying for more mailboxes. Mail sent to them lands in the mailboxes you choose."
          action={newButton} />
      ) : (
        <>
          <div className="flex flex-wrap gap-2.5">
            <div className="w-full sm:w-auto sm:flex-[0_1_260px]">
              <label className="sr-only" htmlFor="al-search">Search aliases</label>
              <input id="al-search" type="search" className="input" placeholder="Search aliases" value={search} onChange={(e) => setSearch(e.target.value)} />
            </div>
            <div className="min-w-0 flex-1 sm:flex-[0_1_220px]">
              <Select label="Filter by domain" hideLabel value={domainId} onChange={(e) => setDomainId(e.target.value)}>
                <option value="">All domains</option>
                {domains.data?.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
              </Select>
            </div>
          </div>
          <section className="card !py-1.5">
            <ul className="m-0 list-none p-0">
              {rows.map((a) => (
                <li key={a.id} className="flex flex-wrap items-center gap-3 border-t border-border py-3.5 first:border-t-0">
                  <div className="min-w-0 flex-1 basis-full sm:basis-0">
                    <div className="break-all font-mono text-[14px] font-bold">{a.address}</div>
                    {a.description && <div className="text-[13.5px] text-muted">{a.description}</div>}
                    <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-[13px] text-muted">
                      <Icon name="arrow" size={14} strokeWidth={2} className="flex-none" />
                      {a.destinations.map((d) => (
                        <span key={d} className="rounded-md bg-bg px-2 py-0.5 font-mono text-[12.5px] text-text">{d}</span>
                      ))}
                    </div>
                    {a.status === "error" && a.error && <div className="mt-1 text-[13px] text-danger">{a.error}</div>}
                  </div>
                  <StatusChip status={a.status} />
                  {canManage && <div className="flex gap-2">
                    {a.status === "error" && <Button variant="secondary" loading={retry.isPending} onClick={() => retry.mutate(a.id)}>Try again</Button>}
                    <Button variant="secondary" onClick={() => setEditing(a)}>Edit</Button>
                    <Button variant="ghost" onClick={() => setDeleting(a)}>Delete</Button>
                  </div>}
                </li>
              ))}
              {list.data && rows.length === 0 && <li className="py-6 text-center text-muted">No aliases match.</li>}
            </ul>
          </section>
        </>
      )}

      {editing && <AliasDialog alias={editing === "new" ? null : editing} domains={usable}
        onClose={() => setEditing(null)} onSaved={() => { setEditing(null); refresh(); }} />}
      <Dialog open={!!deleting} onClose={() => setDeleting(null)} title={`Delete ${deleting?.address}?`}>
        <p className="mt-0 text-[14.5px] text-muted">
          Mail sent to this address will bounce from now on. The mailboxes it delivered to, and the mail already in
          them, are not affected.
        </p>
        {remove.isError && <InlineAlert>{errorMessage(remove.error)}</InlineAlert>}
        <div className="mt-4 flex justify-end gap-2.5">
          <Button variant="secondary" onClick={() => setDeleting(null)}>Cancel</Button>
          <Button variant="danger" loading={remove.isPending} onClick={() => deleting && remove.mutate(deleting.id)}>Delete alias</Button>
        </div>
      </Dialog>
    </>
  );
}

function AliasDialog({ alias, domains, onClose, onSaved }: {
  alias: Alias | null; domains: { id: string; name: string }[]; onClose: () => void; onSaved: () => void;
}) {
  const [domainId, setDomainId] = useState(alias?.domain_id ?? domains[0]?.id ?? "");
  const [local, setLocal] = useState(alias?.local_part ?? "");
  const [description, setDescription] = useState(alias?.description ?? "");
  const [targets, setTargets] = useState<string[]>(alias?.destinations ?? []);
  const [draft, setDraft] = useState("");
  const [draftError, setDraftError] = useState("");
  const mailboxes = useQuery({ queryKey: ["mailboxes", "", ""], queryFn: () => mailboxesApi.list({}) });
  const ownDomains = new Set(domains.map((d) => d.name));
  const domainName = domains.find((d) => d.id === domainId)?.name ?? alias?.address.split("@")[1] ?? "";
  const suggestions = (mailboxes.data ?? []).filter((m) => m.status !== "deleting" && !targets.includes(m.address));

  const add = (raw: string = draft) => {
    const a = raw.trim().toLowerCase();
    if (!a) return;
    if (!EMAIL.test(a)) { setDraftError(`${a} is not an email address.`); return; }
    if (targets.length >= MAX) { setDraftError(`At most ${MAX} addresses.`); return; }
    if (!targets.includes(a)) setTargets([...targets, a]);
    setDraft(""); setDraftError("");
  };
  const onKey = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter" || e.key === ",") { e.preventDefault(); add(); }
  };
  const save = useMutation({
    mutationFn: () => {
      const destinations = draft.trim() && EMAIL.test(draft.trim()) ? [...targets, draft.trim().toLowerCase()] : targets;
      return alias
        ? aliasesApi.update(alias.id, { destinations, description: description || null })
        : aliasesApi.create({ domain_id: domainId, local_part: local, destinations, description: description || null });
    },
    onSuccess: onSaved,
  });
  const submit = (e: FormEvent) => { e.preventDefault(); save.mutate(); };
  const external = targets.filter((t) => !ownDomains.has(t.split("@")[1]));

  return (
    <Dialog open onClose={onClose} title={alias ? `Edit ${alias.address}` : "New alias"}>
      <form onSubmit={submit} className="flex flex-col gap-4">
        {!alias && (
          <div>
            <span className="mb-1.5 block text-[13.5px] font-semibold text-muted">Address</span>
            <div className="flex items-stretch gap-2">
              <input className="input min-w-0 flex-1 font-mono" aria-label="Alias name" required autoFocus value={local}
                placeholder="sales" onChange={(e) => setLocal(e.target.value)} />
              <span className="self-center text-muted">@</span>
              <select className="input w-auto max-w-[55%] font-semibold" aria-label="Domain" value={domainId} onChange={(e) => setDomainId(e.target.value)}>
                {domains.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
              </select>
            </div>
          </div>
        )}
        <div>
          <span className="mb-1.5 block text-[13.5px] font-semibold text-muted">
            Deliver mail for {local || alias?.local_part || "it"}@{domainName} to
          </span>
          {targets.length > 0 && (
            <ul className="mb-2 flex list-none flex-wrap gap-1.5 p-0">
              {targets.map((t) => (
                <li key={t} className="inline-flex items-center gap-1 rounded-lg border border-border bg-bg py-1 pl-2.5 pr-1 font-mono text-[13px]">
                  {t}
                  <button type="button" aria-label={`Remove ${t}`} onClick={() => setTargets(targets.filter((x) => x !== t))}
                    className="grid h-6 w-6 place-items-center rounded-md text-muted hover:bg-border hover:text-text">×</button>
                </li>
              ))}
            </ul>
          )}
          <div className="flex gap-2">
            <input className="input min-w-0 flex-1" list="alias-mailboxes" value={draft} onKeyDown={onKey}
              onChange={(e) => { setDraft(e.target.value); setDraftError(""); }}
              placeholder={targets.length ? "Add another address" : "Pick a mailbox or type an address"} aria-label="Destination address" />
            <Button type="button" variant="secondary" onClick={() => add()}>Add</Button>
          </div>
          <datalist id="alias-mailboxes">
            {suggestions.map((m) => <option key={m.id} value={m.address}>{m.display_name ?? ""}</option>)}
          </datalist>
          {draftError
            ? <span className="mt-1 block text-[13px] text-danger">{draftError}</span>
            : <span className="mt-1 block text-[13px] text-muted">Up to {MAX}. Press Enter after each one.</span>}
          {suggestions.length > 0 && targets.length === 0 && (
            <div className="mt-2 flex flex-wrap gap-1.5">
              {suggestions.slice(0, 6).map((m) => (
                <button key={m.id} type="button" onClick={() => add(m.address)}
                  className="rounded-full border border-border px-2.5 py-1 font-mono text-[12.5px] text-text hover:border-primary hover:text-primary">
                  + {m.address}
                </button>
              ))}
            </div>
          )}
        </div>
        {external.length > 0 && (
          <InlineAlert tone="warn" title="Forwarding outside your domains">
            Mail to {external.join(", ")} is forwarded as it arrives. Some senders' strict anti-spoofing rules can make
            forwarded mail land in spam or bounce there, so prefer your own mailboxes where you can.
          </InlineAlert>
        )}
        <Field label="Note (optional)" name="alias-desc" value={description} onChange={(e) => setDescription(e.target.value)}
          placeholder="Who reads this, or what it is for" maxLength={200} />
        {save.isError && <InlineAlert>{errorMessage(save.error)}</InlineAlert>}
        <div className="flex justify-end gap-2.5">
          <Button type="button" variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" loading={save.isPending} disabled={targets.length === 0 && !EMAIL.test(draft.trim())}>
            {alias ? "Save" : "Create alias"}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
