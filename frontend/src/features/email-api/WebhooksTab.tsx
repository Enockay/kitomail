import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { errorMessage } from "@/api/client";
import { emailApi, WEBHOOK_EVENTS, type Webhook, type WebhookCreated } from "@/api/emailApi";
import { InlineAlert } from "@/components/feedback/InlineAlert";
import { StatusChip } from "@/components/feedback/StatusChip";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { CopyButton, CopyField } from "@/components/ui/CopyField";
import { Dialog } from "@/components/ui/Dialog";
import { Field } from "@/components/ui/Field";
import { PasswordField } from "@/components/ui/PasswordField";
import { timeAgo } from "@/lib/format";

const DEFAULT_EVENTS = ["email.delivered", "email.bounced", "email.complained"];

const VERIFY = `// Node.js (Express): check that a webhook really came from KitoMail
import crypto from "node:crypto";

app.post("/hooks/kitomail", express.raw({ type: "application/json" }), (req, res) => {
  const header = req.get("KitoMail-Signature") ?? "";        // t=1765000000,v1=ab12...
  const { t, v1 } = Object.fromEntries(header.split(",").map((p) => p.split("=")));
  const expected = crypto.createHmac("sha256", process.env.KITOMAIL_WEBHOOK_SECRET)
    .update(\`\${t}.\${req.body}\`).digest("hex");
  const fresh = Math.abs(Date.now() / 1000 - Number(t)) < 300;
  const same = v1?.length === expected.length && crypto.timingSafeEqual(Buffer.from(v1), Buffer.from(expected));
  if (!fresh || !same) {
    return res.status(400).end();
  }
  const event = JSON.parse(req.body);   // { id, type, created_at, data: { email_id, recipient, ... } }
  res.status(200).end();                // answer fast; we retry anything that is not 2xx
});`;

export function WebhooksTab() {
  const qc = useQueryClient();
  const [creating, setCreating] = useState(false);
  const [deleting, setDeleting] = useState<Webhook | null>(null);
  const hooks = useQuery({ queryKey: ["api-webhooks"], queryFn: emailApi.webhooks });
  const refresh = () => qc.invalidateQueries({ queryKey: ["api-webhooks"] });
  const toggle = useMutation({
    mutationFn: (h: Webhook) => emailApi.updateWebhook(h.id, { active: !h.active }), onSuccess: refresh,
  });
  const remove = useMutation({
    mutationFn: (id: string) => emailApi.deleteWebhook(id), onSuccess: () => { setDeleting(null); refresh(); },
  });
  const items = hooks.data ?? [];

  return (
    <>
      <Card title="Webhooks"
        subtitle="We POST to your endpoint when an email is delivered, bounces or is reported as spam, so your app can react."
        actions={items.length < 5 && <Button onClick={() => setCreating(true)}>Add endpoint</Button>}>
        {hooks.isError && <InlineAlert>{errorMessage(hooks.error)}</InlineAlert>}
        {hooks.data && items.length === 0 && <p className="py-4 text-center text-muted">No endpoints yet.</p>}
        <ul className="m-0 list-none p-0">
          {items.map((h) => <HookRow key={h.id} hook={h} onToggle={() => toggle.mutate(h)} onDelete={() => setDeleting(h)}
            toggling={toggle.isPending && toggle.variables?.id === h.id} />)}
        </ul>
        {toggle.isError && <InlineAlert>{errorMessage(toggle.error)}</InlineAlert>}
      </Card>
      <Card title="Checking the signature"
        subtitle="Every request carries KitoMail-Signature: an HMAC-SHA256 of the timestamp and raw body with your endpoint's secret. Refuse requests that do not match.">
        <div className="relative overflow-hidden rounded-xl bg-navy">
          <div className="absolute right-2 top-2"><CopyButton value={VERIFY} label="example" /></div>
          <pre className="m-0 overflow-x-auto p-4 pr-20 font-mono text-[12.5px] leading-relaxed text-white"><code>{VERIFY}</code></pre>
        </div>
        <p className="mb-0 mt-3 text-[13.5px] text-muted">
          Failed deliveries are retried for about 4 hours. An endpoint that keeps failing is switched off after 100 failures in a row.
        </p>
      </Card>
      <CreateDialog open={creating} onClose={() => setCreating(false)} />
      <Dialog open={!!deleting} onClose={() => setDeleting(null)} title="Remove this endpoint?">
        <p className="mt-0 break-all text-[14.5px] text-muted">{deleting?.url} will stop receiving events.</p>
        {remove.isError && <InlineAlert>{errorMessage(remove.error)}</InlineAlert>}
        <div className="mt-4 flex justify-end gap-2.5">
          <Button variant="secondary" onClick={() => setDeleting(null)}>Cancel</Button>
          <Button variant="danger" loading={remove.isPending} onClick={() => deleting && remove.mutate(deleting.id)}>Remove</Button>
        </div>
      </Dialog>
    </>
  );
}

function HookRow({ hook: h, onToggle, onDelete, toggling }:
  { hook: Webhook; onToggle: () => void; onDelete: () => void; toggling: boolean }) {
  const test = useMutation({ mutationFn: () => emailApi.testWebhook(h.id) });
  const failing = h.active && h.failures > 0;
  return (
    <li className="border-t border-border py-3.5 first:border-t-0">
      <div className="flex flex-wrap items-center gap-3">
        <div className="min-w-0 flex-1 basis-full sm:basis-0">
          <div className="break-all font-mono text-[13.5px] font-semibold">{h.url}</div>
          <div className="mt-0.5 text-[13px] text-muted">{h.events.map((e) => e.replace("email.", "")).join(", ")}</div>
          <div className="text-[13px] text-muted">
            Last success: {timeAgo(h.last_success_at)}
            {h.last_error && <> · <span className={failing ? "font-semibold text-danger" : ""}>Last error {timeAgo(h.last_error_at)}: {h.last_error}</span></>}
          </div>
        </div>
        {!h.active ? <StatusChip tone="neutral" label="Off" /> : failing ? <StatusChip tone="warn" label="Failing" /> : <StatusChip tone="ok" label="On" />}
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" loading={test.isPending} onClick={() => test.mutate()}>Send test</Button>
          <Button variant="secondary" loading={toggling} onClick={onToggle}>{h.active ? "Turn off" : "Turn on"}</Button>
          <Button variant="danger-outline" onClick={onDelete}>Remove</Button>
        </div>
      </div>
      {test.data && (
        <div className="mt-2">
          {test.data.ok
            ? <InlineAlert tone="info">Your endpoint answered HTTP {test.data.status}. It works.</InlineAlert>
            : <InlineAlert>{test.data.error}</InlineAlert>}
        </div>
      )}
      {test.isError && <div className="mt-2"><InlineAlert>{errorMessage(test.error)}</InlineAlert></div>}
    </li>
  );
}

function CreateDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const qc = useQueryClient();
  const [url, setUrl] = useState("");
  const [events, setEvents] = useState<string[]>(DEFAULT_EVENTS);
  const [password, setPassword] = useState("");
  const [created, setCreated] = useState<WebhookCreated | null>(null);
  const create = useMutation({
    mutationFn: () => emailApi.createWebhook({ url: url.trim(), events, password }),
    onSuccess: (h) => { setCreated(h); qc.invalidateQueries({ queryKey: ["api-webhooks"] }); },
  });
  const close = () => { setUrl(""); setEvents(DEFAULT_EVENTS); setPassword(""); setCreated(null); create.reset(); onClose(); };
  const ready = url.trim().startsWith("https://") && events.length > 0 && password;
  const submit = (e: FormEvent) => { e.preventDefault(); if (ready) create.mutate(); };
  const flip = (e: string) => setEvents((cur) => (cur.includes(e) ? cur.filter((x) => x !== e) : [...cur, e]));

  if (created) {
    return (
      <Dialog open={open} onClose={close} title="Endpoint added">
        <InlineAlert tone="warn">Copy the signing secret now. For your safety we only show it once.</InlineAlert>
        <div className="mt-3"><CopyField label="Signing secret" value={created.secret} /></div>
        <p className="text-[13.5px] text-muted">
          Store it in your app's secrets, for example as <code className="font-mono">KITOMAIL_WEBHOOK_SECRET</code>, and
          check every request with it. Then press <b>Send test</b> to try the endpoint.
        </p>
        <div className="mt-4 flex justify-end"><Button onClick={close}>Done</Button></div>
      </Dialog>
    );
  }
  return (
    <Dialog open={open} onClose={close} title="Add a webhook endpoint">
      <form onSubmit={submit} className="flex flex-col gap-3.5">
        <Field label="Endpoint URL" name="hook-url" type="url" placeholder="https://shop.example.com/hooks/kitomail" required
          autoFocus mono value={url} onChange={(e) => setUrl(e.target.value)}
          hint="Must be https and reachable from the internet." />
        <fieldset className="m-0 border-0 p-0">
          <legend className="mb-1.5 text-[13.5px] font-semibold text-muted">Send me</legend>
          <div className="flex flex-col gap-1.5">
            {WEBHOOK_EVENTS.map(([value, label]) => (
              <label key={value} className="flex items-start gap-2.5 text-[14px]">
                <input type="checkbox" className="mt-1" checked={events.includes(value)} onChange={() => flip(value)} />
                <span>{label}</span>
              </label>
            ))}
          </div>
        </fieldset>
        <PasswordField label="Your KitoMail password" name="hook-password" autoComplete="current-password" required
          value={password} onChange={(e) => setPassword(e.target.value)}
          hint="Webhooks carry recipients and subjects to this address, so we confirm it is you." />
        {create.isError && <InlineAlert>{errorMessage(create.error)}</InlineAlert>}
        <div className="flex justify-end gap-2.5">
          <Button type="button" variant="secondary" onClick={close}>Cancel</Button>
          <Button type="submit" loading={create.isPending} disabled={!ready}>Add endpoint</Button>
        </div>
      </form>
    </Dialog>
  );
}
