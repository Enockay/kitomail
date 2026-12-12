import { useQuery } from "@tanstack/react-query";
import { type FormEvent, useEffect, useRef, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { errorMessage } from "@/api/client";
import { type InboxItem, type InboxMessage, inboxApi, mailboxesApi } from "@/api/mailboxes";
import { InlineAlert } from "@/components/feedback/InlineAlert";
import { Avatar } from "@/components/ui/Avatar";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { useMe } from "@/routes/guards";
import { useAuth } from "@/store/auth";

/** Owners and admins can read mailboxes; other team members cannot. */
export function useCanReadMail(): boolean {
  const me = useMe().data;
  const accountId = useAuth((s) => s.accountId);
  const role = me?.accounts.find((a) => a.id === accountId)?.role;
  return role === "owner" || role === "admin";
}

export function formatBytes(n: number): string {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${Math.round(n / 1024)} KB`;
  return `${(n / 1024 / 1024).toFixed(1)} MB`;
}

function listDate(iso: string | null | undefined): string {
  if (!iso) return "";
  const d = new Date(iso);
  const now = new Date();
  if (d.toDateString() === now.toDateString()) return d.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
  return d.toLocaleDateString(undefined, { day: "numeric", month: "short", ...(d.getFullYear() !== now.getFullYear() ? { year: "numeric" } : {}) });
}

function fullDate(iso: string | null | undefined): string {
  if (!iso) return "";
  return new Date(iso).toLocaleString(undefined, { weekday: "short", day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

function who(a: { name: string; email: string } | undefined): string {
  return a ? a.name || a.email || "(unknown sender)" : "(unknown sender)";
}

/* ---------- The list, shown on the mailbox page ---------- */

export function MailboxInbox({ mailboxId }: { mailboxId: string }) {
  const [params, setParams] = useSearchParams();
  const folder = params.get("folder") || "INBOX";
  const page = Math.max(1, Number(params.get("page")) || 1);
  const q = params.get("q") || "";
  const [search, setSearch] = useState(q);
  useEffect(() => setSearch(q), [q]);

  const set = (next: Record<string, string | null>) => {
    const p = new URLSearchParams(params);
    for (const [k, v] of Object.entries(next)) if (v) p.set(k, v); else p.delete(k);
    setParams(p, { replace: true });
  };

  const folders = useQuery({ queryKey: ["inbox", mailboxId, "folders"], queryFn: () => inboxApi.folders(mailboxId),
    retry: false, refetchInterval: 60_000 });
  const list = useQuery({ queryKey: ["inbox", mailboxId, folder, page, q], queryFn: () => inboxApi.messages(mailboxId, { folder, page, q: q || undefined }),
    retry: false, refetchInterval: 60_000, placeholderData: (prev) => prev });

  const error = folders.error ?? list.error;
  const data = list.data;
  const pages = data ? Math.max(1, Math.ceil(data.total / data.size)) : 1;
  const current = folders.data?.find((f) => f.id === folder);

  function onSearch(e: FormEvent) { e.preventDefault(); set({ q: search.trim() || null, page: null }); }

  return (
    <section className="card !p-0" aria-labelledby="inbox-title">
      <div className="flex flex-wrap items-end justify-between gap-3 px-[22px] pt-[20px]">
        <div className="min-w-0">
          <h2 id="inbox-title" className="h2 mb-1">Emails</h2>
          <p className="m-0 text-[13.5px] text-muted">
            Owners and admins can read this mailbox. Reading here does not mark emails as read or change them, and each email you open is listed in Activity.
          </p>
        </div>
        <form onSubmit={onSearch} role="search" className="flex w-full items-center gap-2 rounded-[10px] border border-border bg-bg px-3 sm:w-[300px]">
          <Icon name="search" size={16} className="flex-none text-muted" />
          <input className="min-h-[40px] w-full border-0 bg-transparent text-[14.5px] outline-none" placeholder="Search sender or subject"
            aria-label="Search emails" value={search} onChange={(e) => setSearch(e.target.value)} />
          {q && <button type="button" className="text-muted" aria-label="Clear search" onClick={() => set({ q: null, page: null })}><Icon name="close" size={16} /></button>}
        </form>
      </div>

      {!!folders.data?.length && (
        <div className="mt-4 flex gap-1.5 overflow-x-auto px-[22px]" role="tablist" aria-label="Folders">
          {folders.data.map((f) => (
            <button key={f.id} type="button" role="tab" aria-selected={f.id === folder}
              onClick={() => set({ folder: f.id === "INBOX" ? null : f.id, page: null })}
              className={`flex-none rounded-full px-3.5 py-1.5 text-[13.5px] font-semibold ${f.id === folder ? "bg-primary-soft text-primary-ink" : "text-muted hover:bg-bg"}`}>
              {f.name}{f.total > 0 && <span className="ml-1.5 font-normal opacity-80">{f.unseen > 0 ? `${f.unseen} unread · ` : ""}{f.total.toLocaleString()}</span>}
            </button>
          ))}
        </div>
      )}

      <div className="mt-3 border-t border-border">
        {error ? (
          <div className="p-[22px]"><InlineAlert title="Could not open this mailbox">{errorMessage(error)}</InlineAlert></div>
        ) : !data ? (
          <p className="m-0 p-[22px] text-muted">Loading emails…</p>
        ) : data.items.length === 0 ? (
          <div className="p-[22px] py-10 text-center text-muted">
            <Icon name="mail" size={28} className="mx-auto mb-2 opacity-60" />
            {q ? <>No emails match “{q}”.</> : <>No emails in {current?.name ?? "this folder"} yet.</>}
          </div>
        ) : (
          <ul className={`m-0 list-none p-0 ${list.isFetching && list.isPlaceholderData ? "opacity-60" : ""}`}>
            {data.items.map((m) => <Row key={m.uid} m={m} mailboxId={mailboxId} folder={folder} sent={current?.name === "Sent" || current?.name === "Drafts"} />)}
          </ul>
        )}
      </div>

      {data && data.total > data.size && (
        <div className="flex items-center justify-between gap-3 border-t border-border px-[22px] py-3 text-[13.5px] text-muted">
          <span>{((page - 1) * data.size + 1).toLocaleString()}–{Math.min(page * data.size, data.total).toLocaleString()} of {data.total.toLocaleString()}</span>
          <div className="flex gap-2">
            <Button variant="secondary" disabled={page <= 1} onClick={() => set({ page: page - 1 > 1 ? String(page - 1) : null })}>Newer</Button>
            <Button variant="secondary" disabled={page >= pages} onClick={() => set({ page: String(page + 1) })}>Older</Button>
          </div>
        </div>
      )}
    </section>
  );
}

function Row({ m, mailboxId, folder, sent }: { m: InboxItem; mailboxId: string; folder: string; sent: boolean }) {
  const person = sent ? m.to[0] : m.sender;
  const name = sent ? `To: ${who(person)}` : who(person);
  return (
    <li className="border-b border-border last:border-b-0">
      <Link to={`/mailboxes/${mailboxId}/emails/${m.uid}?folder=${encodeURIComponent(folder)}`}
        className="flex items-center gap-3 px-[22px] py-3 text-text no-underline hover:bg-bg">
        <span className="relative flex-none">
          <Avatar name={person?.name || person?.email || "?"} keyFor={person?.email} size={36} />
          {!m.seen && <span className="absolute -left-1 top-0 h-2.5 w-2.5 rounded-full border-2 border-surface bg-primary" aria-label="Unread" />}
        </span>
        <span className="min-w-0 flex-1">
          <span className="flex items-baseline gap-3">
            <span className={`min-w-0 flex-1 truncate text-[14.5px] ${m.seen ? "font-medium" : "font-extrabold"}`}>{name}</span>
            <span className={`flex-none text-[12.5px] ${m.seen ? "text-muted" : "font-bold text-text"}`}>{listDate(m.date)}</span>
          </span>
          <span className="flex items-center gap-2">
            <span className={`min-w-0 flex-1 truncate text-[14px] ${m.seen ? "text-muted" : "font-semibold"}`}>{m.subject || "(no subject)"}</span>
            {m.has_attachments && <Icon name="clip" size={15} className="flex-none text-muted" />}
            {m.flagged && <span className="flex-none text-[12px] font-bold text-warn">Flagged</span>}
          </span>
        </span>
      </Link>
    </li>
  );
}

/* ---------- One email: /mailboxes/:id/emails/:uid?folder= ---------- */

const REMOTE = /(<img[^>]+src\s*=\s*["']?\s*https?:|url\(\s*["']?\s*https?:|<link[^>]+href\s*=\s*["']?\s*https?:)/i;

export function frameDoc(html: string, images: boolean): string {
  const remote = images ? " https: http:" : "";
  const csp = `default-src 'none'; img-src data:${remote}; style-src 'unsafe-inline'${remote}; font-src data:${remote}`;
  return `<!doctype html><html><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="${csp}">`
    + `<base target="_blank"><style>html,body{margin:0}body{padding:4px 2px;font:15px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif;`
    + `color:#111827;word-break:break-word;overflow-wrap:anywhere}img{max-width:100%;height:auto}table{max-width:100%}</style></head>`
    + `<body>${html}</body></html>`;
}

function HtmlBody({ html, images }: { html: string; images: boolean }) {
  const ref = useRef<HTMLIFrameElement>(null);
  const [height, setHeight] = useState(300);
  // Measure the body, not the document: the document is always at least as tall as the frame, which would grow forever.
  function fit() {
    const body = ref.current?.contentDocument?.body;
    if (!body) return;
    const h = Math.min(20000, Math.max(120, Math.ceil(body.scrollHeight)));
    setHeight((old) => (Math.abs(old - h) > 2 ? h : old));
  }
  useEffect(() => {
    const doc = ref.current?.contentDocument;
    if (!doc) return;
    const ro = new ResizeObserver(fit);
    if (doc.body) ro.observe(doc.body);
    return () => ro.disconnect();
  });
  // No allow-scripts: nothing in the email can run. allow-same-origin only lets this page measure its height.
  return (
    <iframe ref={ref} title="Email content" srcDoc={frameDoc(html, images)} onLoad={fit} style={{ height }}
      sandbox="allow-same-origin allow-popups allow-popups-to-escape-sandbox" className="block w-full border-0 bg-white" />
  );
}

export function MailboxEmailPage() {
  const { id = "", uid = "" } = useParams();
  const [params] = useSearchParams();
  const folder = params.get("folder") || "INBOX";
  const token = useAuth((s) => s.accessToken);
  const [images, setImages] = useState(false);
  const [downloading, setDownloading] = useState<number | null>(null);
  const mb = useQuery({ queryKey: ["mailbox", id], queryFn: () => mailboxesApi.get(id) });
  const msg = useQuery({ queryKey: ["inbox", id, folder, "msg", uid], queryFn: () => inboxApi.message(id, Number(uid), folder), retry: false });
  const back = `/mailboxes/${id}${folder !== "INBOX" ? `?folder=${encodeURIComponent(folder)}` : ""}`;

  async function download(m: InboxMessage, index: number, filename: string) {
    setDownloading(index);
    try {
      const r = await fetch(inboxApi.attachmentUrl(id, m.uid, index, folder), { headers: { Authorization: `Bearer ${token}` } });
      if (!r.ok) throw new Error();
      const url = URL.createObjectURL(await r.blob());
      Object.assign(document.createElement("a"), { href: url, download: filename }).click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch {
      alert("Could not download this attachment. Try again.");
    } finally {
      setDownloading(null);
    }
  }

  const m = msg.data;
  return (
    <>
      <Link to={back} className="inline-flex items-center gap-1.5 text-sm font-bold text-primary no-underline">
        <Icon name="arrow" size={16} className="rotate-180" /> Back to {mb.data?.address ?? "mailbox"}
      </Link>
      {msg.isError && <InlineAlert title="Could not open this email">{errorMessage(msg.error)}</InlineAlert>}
      {!m && !msg.isError && <p className="text-muted">Loading email…</p>}
      {m && (
        <article className="card !p-0">
          <header className="border-b border-border px-[22px] py-5">
            <h1 className="m-0 text-[22px] font-extrabold leading-tight tracking-[-0.01em]">{m.subject || "(no subject)"}</h1>
            <div className="mt-4 flex items-start gap-3">
              <Avatar name={m.sender.name || m.sender.email} keyFor={m.sender.email} size={40} />
              <div className="min-w-0 flex-1 text-[14px]">
                <div className="flex flex-wrap items-baseline justify-between gap-x-3">
                  <span className="font-bold">{m.sender.name || m.sender.email}
                    {m.sender.name && <span className="ml-1.5 font-normal text-muted">&lt;{m.sender.email}&gt;</span>}</span>
                  <span className="text-[13px] text-muted">{fullDate(m.date)}</span>
                </div>
                <div className="break-words text-muted">To {m.to.map((a) => a.email).join(", ") || "(no recipients)"}</div>
                {m.cc.length > 0 && <div className="break-words text-muted">Cc {m.cc.map((a) => a.email).join(", ")}</div>}
                {m.reply_to.length > 0 && m.reply_to[0].email !== m.sender.email && <div className="break-words text-muted">Reply to {m.reply_to.map((a) => a.email).join(", ")}</div>}
                {!m.seen && <div className="mt-1 text-[12.5px] font-semibold text-primary">Not read yet by the mailbox user. Opening it here keeps it unread.</div>}
              </div>
            </div>
          </header>

          {m.html && !images && REMOTE.test(m.html) && (
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border bg-bg px-[22px] py-2.5 text-[13.5px] text-muted">
              <span className="flex items-center gap-2"><Icon name="image" size={16} /> Pictures from the internet are hidden, so the sender cannot tell this email was opened.</span>
              <button type="button" className="font-bold text-primary" onClick={() => setImages(true)}>Show pictures</button>
            </div>
          )}

          <div className="px-[22px] py-5">
            {m.html ? <HtmlBody html={m.html} images={images} />
              : <pre className="m-0 whitespace-pre-wrap break-words font-sans text-[15px] leading-relaxed">{m.text || "(This email has no text.)"}</pre>}
          </div>

          {m.attachments.length > 0 && (
            <footer className="border-t border-border px-[22px] py-4">
              <div className="mb-2 text-[13px] font-semibold text-muted">{m.attachments.length} {m.attachments.length === 1 ? "attachment" : "attachments"}</div>
              <ul className="m-0 flex list-none flex-wrap gap-2 p-0">
                {m.attachments.map((a) => (
                  <li key={a.index}>
                    <button type="button" disabled={downloading === a.index} onClick={() => download(m, a.index, a.filename)}
                      className="flex max-w-[320px] items-center gap-2.5 rounded-[10px] border border-border bg-surface px-3 py-2 text-left hover:bg-bg disabled:opacity-60">
                      <Icon name="clip" size={16} className="flex-none text-muted" />
                      <span className="min-w-0">
                        <span className="block truncate text-[14px] font-semibold">{a.filename}</span>
                        <span className="block text-[12.5px] text-muted">{formatBytes(a.size)}</span>
                      </span>
                      <Icon name="download" size={16} className="ml-1 flex-none text-primary" />
                    </button>
                  </li>
                ))}
              </ul>
            </footer>
          )}
        </article>
      )}
    </>
  );
}
