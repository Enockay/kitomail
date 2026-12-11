import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent } from "react";
import { errorMessage } from "@/api/client";
import { API_BASE, emailApi, type Template } from "@/api/emailApi";
import { InlineAlert } from "@/components/feedback/InlineAlert";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { CopyButton } from "@/components/ui/CopyField";
import { Dialog } from "@/components/ui/Dialog";
import { Field } from "@/components/ui/Field";
import { useDebounce } from "@/hooks/useDebounce";
import { timeAgo } from "@/lib/format";

const STARTER = {
  name: "",
  description: "",
  subject: "Your order #{{ order_id }} is confirmed",
  html: `<p>Hi {{ first_name | there }},</p>
<p>Thank you for your order <strong>#{{ order_id }}</strong>. We will let you know when it ships.</p>
<p>Acme</p>`,
  text: `Hi {{ first_name | there }},

Thank you for your order #{{ order_id }}. We will let you know when it ships.

Acme`,
};

type Draft = typeof STARTER;

/** Templates: saved subject and body with {{ placeholders }}, sent with "template": "<name>". */
export function TemplatesTab({ canManage }: { canManage: boolean }) {
  const qc = useQueryClient();
  const list = useQuery({ queryKey: ["api-templates"], queryFn: emailApi.templates });
  const [editing, setEditing] = useState<Template | "new" | null>(null);
  const [deleting, setDeleting] = useState<Template | null>(null);
  const remove = useMutation({
    mutationFn: (id: string) => emailApi.deleteTemplate(id),
    onSuccess: () => { setDeleting(null); void qc.invalidateQueries({ queryKey: ["api-templates"] }); },
  });

  if (editing) return <Editor template={editing === "new" ? null : editing} onDone={() => setEditing(null)} canManage={canManage} />;
  const items = list.data ?? [];
  return (
    <Card title="Templates"
      subtitle="Write a subject and body once, with {{ placeholders }} for what changes, then send it by name from your app."
      actions={canManage && <Button onClick={() => setEditing("new")}>New template</Button>}>
      {list.isError && <InlineAlert>{errorMessage(list.error)}</InlineAlert>}
      <ul className="m-0 list-none p-0">
        {items.map((t) => (
          <li key={t.id} className="flex flex-wrap items-center gap-3 border-t border-border py-3 first:border-t-0">
            <div className="min-w-0 flex-1 basis-full sm:basis-0">
              <div className="font-mono text-[14px] font-bold">{t.name}</div>
              <div className="truncate text-[13.5px] text-muted">{t.description || t.subject}</div>
              <div className="mt-0.5 text-[12.5px] text-muted">
                {t.variables?.length ? `Variables: ${t.variables.join(", ")}` : "No variables"} · edited {timeAgo(t.updated_at)}
              </div>
            </div>
            <Button variant="secondary" onClick={() => setEditing(t)}>{canManage ? "Edit" : "View"}</Button>
            {canManage && <Button variant="ghost" onClick={() => setDeleting(t)}>Delete</Button>}
          </li>
        ))}
        {list.data && items.length === 0 && (
          <li className="py-8 text-center text-muted">
            No templates yet. {canManage ? "Start with an example order confirmation and make it yours." : ""}
          </li>
        )}
      </ul>
      <Dialog open={!!deleting} onClose={() => setDeleting(null)} title={`Delete ${deleting?.name}?`}>
        <p className="mt-0 text-[14.5px] text-muted">
          Emails your app sends with <code className="font-mono">"template": "{deleting?.name}"</code> will be refused
          until a template with that name exists again. Emails already sent are not affected.
        </p>
        {remove.isError && <InlineAlert>{errorMessage(remove.error)}</InlineAlert>}
        <div className="mt-4 flex justify-end gap-2.5">
          <Button variant="secondary" onClick={() => setDeleting(null)}>Cancel</Button>
          <Button variant="danger" loading={remove.isPending} onClick={() => deleting && remove.mutate(deleting.id)}>Delete</Button>
        </div>
      </Dialog>
    </Card>
  );
}

function Editor({ template, onDone, canManage }: { template: Template | null; onDone: () => void; canManage: boolean }) {
  const qc = useQueryClient();
  const [d, setD] = useState<Draft>(template
    ? { name: template.name, description: template.description ?? "", subject: template.subject, html: template.html ?? "", text: template.text ?? "" }
    : STARTER);
  const [values, setValues] = useState<Record<string, string>>({ first_name: "Jane", order_id: "1042" });
  const [view, setView] = useState<"html" | "text">("html");
  const set = (k: keyof Draft) => (e: { target: { value: string } }) => setD({ ...d, [k]: e.target.value });

  const debounced = useDebounce(JSON.stringify({ subject: d.subject, html: d.html, text: d.text, values }), 300);
  const preview = useQuery({
    queryKey: ["api-template-preview", debounced],
    queryFn: () => {
      const p = JSON.parse(debounced) as { subject: string; html: string; text: string; values: Record<string, string> };
      return emailApi.previewTemplate({ subject: p.subject, html: p.html || null, text: p.text || null, variables: p.values });
    },
    placeholderData: (prev) => prev,
  });
  const variables = preview.data?.variables ?? template?.variables ?? [];

  const save = useMutation({
    mutationFn: () => {
      const body = { name: d.name, description: d.description || null, subject: d.subject, html: d.html || null, text: d.text || null };
      return template ? emailApi.updateTemplate(template.id, body) : emailApi.createTemplate(body);
    },
    onSuccess: () => { void qc.invalidateQueries({ queryKey: ["api-templates"] }); onDone(); },
  });
  const submit = (e: FormEvent) => { e.preventDefault(); save.mutate(); };
  const example = JSON.stringify({
    from: "Acme <orders@yourdomain.com>", to: "jane@example.com", template: d.name || "your-template",
    variables: Object.fromEntries(variables.map((v) => [v, values[v] ?? ""])),
  }, null, 2);

  return (
    <form onSubmit={submit} className="grid gap-5 xl:grid-cols-2">
      <Card title={template ? `Edit ${template.name}` : "New template"}
        subtitle="Use {{ name }} for a value your app sends, or {{ name | fallback }} to show the fallback when it is left out.">
        <fieldset disabled={!canManage} className="m-0 flex flex-col gap-3.5 border-0 p-0">
          <Field label="Name" name="tpl-name" required mono value={d.name} onChange={set("name")} placeholder="order-confirmation"
            hint={'What your app sends as "template". Lowercase letters, digits, - and _.'} />
          <Field label="Description (optional)" name="tpl-desc" value={d.description} onChange={set("description")}
            placeholder="Sent when an order is paid" />
          <Field label="Subject" name="tpl-subject" required value={d.subject} onChange={set("subject")} />
          <label className="block">
            <span className="mb-1.5 block text-[13.5px] font-semibold text-muted">HTML body</span>
            <textarea className="input min-h-[200px] font-mono text-[13px] leading-relaxed" value={d.html} onChange={set("html")} spellCheck={false} />
          </label>
          <label className="block">
            <span className="mb-1.5 block text-[13.5px] font-semibold text-muted">Plain-text body</span>
            <textarea className="input min-h-[140px] font-mono text-[13px] leading-relaxed" value={d.text} onChange={set("text")} />
            <span className="mt-1 block text-[13px] text-muted">Recommended alongside HTML. Send at least one of the two.</span>
          </label>
        </fieldset>
        {save.isError && <div className="mt-3"><InlineAlert>{errorMessage(save.error)}</InlineAlert></div>}
        <div className="mt-4 flex justify-end gap-2.5">
          <Button type="button" variant="secondary" onClick={onDone}>{canManage ? "Cancel" : "Back"}</Button>
          {canManage && <Button type="submit" loading={save.isPending}>{template ? "Save changes" : "Create template"}</Button>}
        </div>
      </Card>

      <div className="flex min-w-0 flex-col gap-5">
        <Card title="Preview" subtitle="With the test values below. Values are made safe in the HTML body, so a name cannot add markup.">
          {variables.length > 0 && (
            <div className="mb-4 grid gap-3 sm:grid-cols-2">
              {variables.map((v) => (
                <Field key={v} label={v} name={`var-${v}`} mono value={values[v] ?? ""}
                  onChange={(e) => setValues({ ...values, [v]: e.target.value })} />
              ))}
            </div>
          )}
          {preview.data && preview.data.missing.length > 0 && (
            <InlineAlert tone="warn" title="Required values missing">
              Sending without {preview.data.missing.join(", ")} is refused (422). Give them a fallback, like
              {" "}<code className="font-mono">{`{{ ${preview.data.missing[0]} | something }}`}</code>, to make them optional.
            </InlineAlert>
          )}
          <div className="mt-1 rounded-xl border border-border">
            <div className="border-b border-border px-4 py-2.5 text-[14px]">
              <span className="text-muted">Subject: </span><span className="font-semibold">{preview.data?.subject ?? d.subject}</span>
            </div>
            <div className="flex gap-1 border-b border-border px-2" role="tablist">
              {(["html", "text"] as const).map((k) => (
                <button key={k} type="button" role="tab" aria-selected={view === k} onClick={() => setView(k)}
                  className={`-mb-px border-b-2 px-3 py-2 text-[13px] font-bold ${view === k ? "border-primary text-text" : "border-transparent text-muted"}`}>
                  {k === "html" ? "HTML" : "Plain text"}
                </button>
              ))}
            </div>
            {view === "html"
              ? <PreviewFrame html={preview.data?.html ?? ""} />
              : <pre className="m-0 min-h-[220px] whitespace-pre-wrap p-4 font-sans text-[14px]">{preview.data?.text || "No plain-text body."}</pre>}
          </div>
        </Card>
        <Card title="Send it from your app" subtitle={`POST ${API_BASE}/emails with:`}>
          <div className="relative overflow-hidden rounded-xl bg-navy">
            <div className="absolute right-2 top-2"><CopyButton value={example} label="example" /></div>
            <pre className="m-0 overflow-x-auto p-4 pr-20 font-mono text-[13px] leading-relaxed text-white"><code>{example}</code></pre>
          </div>
        </Card>
      </div>
    </form>
  );
}

/** The HTML in a sandboxed frame: no scripts, no access to this page. */
function PreviewFrame({ html }: { html: string }) {
  const [height, setHeight] = useState(240);
  const doc = `<!doctype html><html><head><meta charset="utf-8"><base target="_blank"><style>body{font-family:system-ui,sans-serif;font-size:15px;line-height:1.55;color:#111;margin:16px}img{max-width:100%}</style></head><body>${html || "<p style='color:#888'>No HTML body.</p>"}</body></html>`;
  useEffect(() => { setHeight(240); }, [html]);
  return (
    <iframe title="Email preview" sandbox="allow-same-origin" srcDoc={doc} className="block w-full border-0" style={{ height }}
      onLoad={(e) => {
        const body = e.currentTarget.contentDocument?.body;
        if (body) setHeight(Math.min(Math.max(body.scrollHeight + 32, 200), 900));
      }} />
  );
}
