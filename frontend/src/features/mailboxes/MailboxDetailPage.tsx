import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { formatMb } from "@/api/account";
import { errorMessage } from "@/api/client";
import { mailboxesApi } from "@/api/mailboxes";
import { InlineAlert } from "@/components/feedback/InlineAlert";
import { StatusChip } from "@/components/feedback/StatusChip";
import { Avatar } from "@/components/ui/Avatar";
import { Button } from "@/components/ui/Button";
import { KeyValue } from "@/components/ui/Card";
import { CopyField } from "@/components/ui/CopyField";
import { Dialog } from "@/components/ui/Dialog";
import { Field } from "@/components/ui/Field";
import { MailboxInbox, useCanReadMail } from "@/features/mailboxes/MailboxInbox";
import { DeviceSetupPanel, QrCard } from "@/features/setup/DeviceSetupPanel";
import { formatDate } from "@/lib/format";
import { useAuth } from "@/store/auth";

export function MailboxDetailPage() {
  const { id = "" } = useParams();
  const qc = useQueryClient();
  const token = useAuth((s) => s.accessToken);
  const [pwOpen, setPwOpen] = useState(false);
  const [pw, setPw] = useState("");
  const [newPw, setNewPw] = useState<string | null>(null);
  const [linkUrl, setLinkUrl] = useState<string | null>(null);
  const [sendTo, setSendTo] = useState("");
  const canRead = useCanReadMail();

  const mb = useQuery({ queryKey: ["mailbox", id], queryFn: () => mailboxesApi.get(id),
    refetchInterval: (q) => (q.state.data?.status === "provisioning" ? 2000 : false) });
  const ready = !!mb.data && ["active", "suspended"].includes(mb.data.status);
  const setup = useQuery({ queryKey: ["mailbox", id, "setup"], queryFn: () => mailboxesApi.setup(id), enabled: ready });
  const links = useQuery({ queryKey: ["mailbox", id, "links"], queryFn: () => mailboxesApi.links(id), enabled: ready });
  const sending = useQuery({ queryKey: ["mailbox", id, "sending"], queryFn: () => mailboxesApi.sending(id), enabled: ready,
    refetchInterval: 60_000 });

  const invalidate = () => { qc.invalidateQueries({ queryKey: ["mailbox", id] }); qc.invalidateQueries({ queryKey: ["mailboxes"] }); };
  const update = useMutation({ mutationFn: (suspended: boolean) => mailboxesApi.update(id, { suspended }), onSuccess: invalidate });
  const remove = useMutation({ mutationFn: () => mailboxesApi.remove(id), onSuccess: invalidate });
  const restore = useMutation({ mutationFn: () => mailboxesApi.restore(id), onSuccess: invalidate });
  const setPassword = useMutation({
    mutationFn: () => mailboxesApi.setPassword(id, pw || null),
    onSuccess: (r) => { setNewPw(r.generated_password ?? null); setPw(""); if (!r.generated_password) setPwOpen(false); invalidate(); },
  });
  const createLink = useMutation({
    mutationFn: (email: string | null) => mailboxesApi.createLink(id, { send_to_email: email, expires_days: 7, max_uses: 20 }),
    onSuccess: (l) => { setLinkUrl(l.url); setSendTo(""); qc.invalidateQueries({ queryKey: ["mailbox", id, "links"] }); },
  });
  const resume = useMutation({ mutationFn: () => mailboxesApi.resumeSending(id),
    onSuccess: () => { invalidate(); qc.invalidateQueries({ queryKey: ["mailbox", id, "sending"] }); } });
  const revoke = useMutation({ mutationFn: mailboxesApi.revokeLink,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["mailbox", id, "links"] }) });

  if (mb.isError) return <InlineAlert>{errorMessage(mb.error)}</InlineAlert>;
  const m = mb.data;
  if (!m) return <p className="text-muted">Loading…</p>;
  const name = m.display_name || m.local_part;

  // The profile needs the bearer token, so it is fetched and saved as a file.
  async function downloadProfile() {
    const r = await fetch(`/api/v1/mailboxes/${id}/setup/ios.mobileconfig`, { headers: { Authorization: `Bearer ${token}` } });
    const url = URL.createObjectURL(await r.blob());
    Object.assign(document.createElement("a"), { href: url, download: `${m!.address}.mobileconfig` }).click();
    URL.revokeObjectURL(url);
  }

  return (
    <>
      <div className="flex flex-wrap items-center gap-4">
        <Avatar name={name} keyFor={m.address} size={56} />
        <div className="min-w-0">
          <h1 className="m-0 text-[26px] font-extrabold tracking-[-0.02em]">{name}</h1>
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="break-all font-mono text-sm text-muted">{m.address}</span>
            <StatusChip status={m.status === "active" ? "ready" : m.status} />
          </div>
        </div>
      </div>

      {m.sending_paused_at && (
        <InlineAlert tone="warn" title="Sending is paused"
          action={<Button variant="secondary" loading={resume.isPending} onClick={() => resume.mutate()}>Resume sending</Button>}>
          {m.sending_paused_reason} Incoming mail still arrives. If you did not send this mail, set a new password
          before you resume.
          {resume.isError && <span className="mt-1 block font-semibold">{errorMessage(resume.error)}</span>}
        </InlineAlert>
      )}
      {m.status === "provisioning" && <InlineAlert tone="info" title="Creating the mailbox">This usually takes a few seconds.</InlineAlert>}
      {m.error && <InlineAlert title="Something needs attention">{m.error}</InlineAlert>}
      {m.status === "deleting" && (
        <InlineAlert tone="warn" title="This mailbox is deleted"
          action={<Button variant="secondary" loading={restore.isPending} onClick={() => restore.mutate()}>Restore</Button>}>
          Mail is kept until {formatDate(m.purge_after)}. Restore it before then to keep the address.
        </InlineAlert>
      )}

      {canRead && m.status === "active" && <MailboxInbox mailboxId={id} />}

      {ready && setup.data && (
        <section className="card !p-[22px]">
          <h2 className="m-0 mb-1 text-lg font-extrabold">Set up on a device</h2>
          <div className="mb-4 text-[14.5px] text-muted">Pick the device. You type the mailbox password in your mail app. We never show or store it.</div>
          <DeviceSetupPanel info={setup.data} onDownloadProfile={downloadProfile}
            qr={
              <QrCard url={linkUrl ?? undefined}>
                {linkUrl ? "Opens the setup page on the phone. The link works for 7 days." : (
                  <>Make a setup link to show a code you can scan.{" "}
                    <button type="button" className="font-bold text-primary" onClick={() => createLink.mutate(null)}>Make link</button></>
                )}
              </QrCard>
            } />
        </section>
      )}

      <div className="flex flex-wrap gap-4">
        {ready && (
          <section className="card min-w-0 flex-[1_1_320px]">
            <h2 className="h2 mb-1">Send the setup link</h2>
            <div className="mb-3 text-[14.5px] text-muted">Email the link to the person who will use this mailbox.</div>
            <form className="flex flex-col gap-3" onSubmit={(e) => { e.preventDefault(); if (sendTo) createLink.mutate(sendTo); }}>
              <Field label="Their email address" type="email" placeholder="name@gmail.com" value={sendTo} onChange={(e) => setSendTo(e.target.value)} />
              <div><Button type="submit" loading={createLink.isPending} disabled={!sendTo}>Send link</Button></div>
            </form>
            {createLink.isError && <div className="mt-3"><InlineAlert>{errorMessage(createLink.error)}</InlineAlert></div>}
            {linkUrl && <div className="mt-3"><CopyField label="Link" value={linkUrl} /></div>}
            {!!links.data?.length && (
              <ul className="mt-3 list-none p-0 text-sm">
                {links.data.map((l) => (
                  <li key={l.id} className="flex items-center justify-between gap-2 border-t border-border py-2.5">
                    <span className="text-muted">
                      {l.sent_to_email ?? "Not emailed"} · used {l.used_count} of {l.max_uses} ·{" "}
                      {l.revoked_at ? "revoked" : `until ${formatDate(l.expires_at)}`}
                    </span>
                    {!l.revoked_at && <Button variant="ghost" className="!min-h-0" onClick={() => revoke.mutate(l.id)}>Revoke</Button>}
                  </li>
                ))}
              </ul>
            )}
          </section>
        )}

        {m.status !== "deleting" && (
          <section className="card min-w-0 flex-[1_1_320px]">
            <h2 className="h2 mb-2">Manage mailbox</h2>
            <KeyValue label="Storage"><span className="font-semibold">{formatMb(m.used_mb)} of {formatMb(m.quota_mb)}</span></KeyValue>
            {sending.data && (
              <KeyValue label="Sent today">
                <span className="font-semibold" title={`Calendar day in UTC. Over ${sending.data.hourly_limit} in one hour pauses sending.`}>
                  {sending.data.sent_today} of {sending.data.daily_limit} recipients
                </span>
              </KeyValue>
            )}
            <KeyValue label="Password">
              <button type="button" className="font-bold text-primary" onClick={() => { setNewPw(null); setPwOpen(true); }}>Set a new password</button>
            </KeyValue>
            <KeyValue label="Access">
              {m.status === "suspended" ? (
                <button type="button" className="font-bold text-primary" disabled={update.isPending} onClick={() => update.mutate(false)}>Unsuspend mailbox</button>
              ) : (
                <button type="button" className="font-bold text-danger" disabled={update.isPending || m.status !== "active"} onClick={() => update.mutate(true)}>Suspend mailbox</button>
              )}
            </KeyValue>
            <KeyValue label="Delete">
              <button type="button" className="font-bold text-danger" disabled={remove.isPending}
                onClick={() => confirm(`Delete ${m.address}? Mail is kept for 14 days and can be restored.`) && remove.mutate()}>
                Delete mailbox
              </button>
            </KeyValue>
            {(update.isError || remove.isError) && <div className="mt-2"><InlineAlert>{errorMessage(update.error ?? remove.error)}</InlineAlert></div>}
          </section>
        )}
      </div>

      <Link to="/mailboxes" className="text-sm font-bold text-primary no-underline">Back to mailboxes</Link>

      <Dialog open={pwOpen} onClose={() => setPwOpen(false)} title="Set a new password">
        {newPw ? (
          <div className="flex flex-col gap-3">
            <InlineAlert tone="warn" title="Save this password now">It is shown only once.</InlineAlert>
            <CopyField label="Password" value={newPw} />
            <div><Button onClick={() => setPwOpen(false)}>Done</Button></div>
          </div>
        ) : (
          <div className="flex flex-col gap-3">
            {setPassword.isError && <InlineAlert>{errorMessage(setPassword.error)}</InlineAlert>}
            <Field label="New password" type="password" autoComplete="new-password" value={pw}
              onChange={(e) => setPw(e.target.value)} hint="Leave empty to generate one. Devices using the old password will need the new one." />
            <div className="flex justify-end gap-2">
              <Button variant="secondary" onClick={() => setPwOpen(false)}>Cancel</Button>
              <Button loading={setPassword.isPending} onClick={() => setPassword.mutate()}>Save</Button>
            </div>
          </div>
        )}
      </Dialog>
    </>
  );
}
