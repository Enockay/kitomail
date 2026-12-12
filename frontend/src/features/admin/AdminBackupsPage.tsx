import { useQuery } from "@tanstack/react-query";
import { adminApi } from "@/api/admin";
import { StatusChip } from "@/components/feedback/StatusChip";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { CopyButton } from "@/components/ui/CopyField";
import { MobileItem, MobileList } from "@/components/ui/MobileList";
import { timeAgo } from "@/lib/format";
import { BackupsCard } from "./BackupsCard";

export function bytes(n: number | null | undefined): string {
  if (n == null) return "—";
  if (n < 1024) return `${n} B`;
  if (n < 1024 ** 2) return `${(n / 1024).toFixed(n < 10 * 1024 ? 1 : 0)} KB`;
  if (n < 1024 ** 3) return `${(n / 1024 ** 2).toFixed(1)} MB`;
  return `${(n / 1024 ** 3).toFixed(2)} GB`;
}

function when(iso: string): string {
  return new Date(iso).toLocaleString(undefined, { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}

function duration(start: string | null | undefined, end: string): string {
  if (!start) return "";
  const s = Math.max(0, Math.round((new Date(end).getTime() - new Date(start).getTime()) / 1000));
  return s < 60 ? `${s} s` : `${Math.floor(s / 60)} min ${s % 60} s`;
}

const PARTS: [string, string][] = [["db", "Database"], ["mail", "Mailboxes"], ["dkim", "DKIM keys"], ["webmail", "Webmail contacts"]];

const RESTORE_STEPS: [string, string][] = [
  ["List the off-site restore points", "sh /opt/kitomail/offsite-restore.sh"],
  ["Download one into a folder (latest, or an ID from the table)", "sh /opt/kitomail/offsite-restore.sh latest /root/restore"],
  ["Put the database back", "docker exec -i tpekl4rkwdq5jpsh8j7os3ad pg_restore -U Kito -d Kitodatabase --clean --if-exists < /root/restore/src/database/kitodatabase.dump"],
  ["Put the mailboxes back (stop Dovecot first)", "cp -a /root/restore/src/mail/. /var/lib/docker/volumes/<resource>_mail-data/_data/"],
  ["Put the DKIM keys back", "cp -a /root/restore/src/dkim/. /data/kitomail/dkim/"],
];

export function AdminBackupsPage() {
  const q = useQuery({ queryKey: ["admin", "backups"], queryFn: adminApi.backups });
  const b = q.data;
  const points = b?.restore_points ?? [];
  const copies = b?.local_copies ?? [];
  const history = b?.history ?? [];

  return (
    <>
      <PageHeader title="Backups"
        subtitle="Every night the server saves the database, every mailbox, the DKIM keys and webmail contacts, then sends an encrypted copy to Backblaze B2."
        actions={<Button variant="secondary" loading={q.isFetching} onClick={() => q.refetch()}>Refresh</Button>} />

      <BackupsCard />

      <Card title="Restore points in Backblaze B2"
        subtitle={points.length ? `${points.length} kept · 14 daily, 8 weekly and 12 monthly · encrypted before upload` : undefined}>
        {points.length === 0 ? <p className="m-0 text-muted">No off-site restore points yet. They appear after the first upload.</p> : (
          <>
            <MobileList>
              {points.map((p, i) => (
                <MobileItem key={p.id}>
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold">{when(p.time)}</span>
                    {i === 0 && <StatusChip tone="ok" label="Latest" dot={false} />}
                  </div>
                  <div className="text-[13.5px] text-muted">{p.files?.toLocaleString() ?? "—"} files · {bytes(p.bytes)} · {bytes(p.uploaded)} uploaded</div>
                  <div className="font-mono text-[12.5px] text-muted">{p.id}</div>
                </MobileItem>
              ))}
            </MobileList>
            <div className="hidden overflow-x-auto sm:block">
              <table className="data-table min-w-[640px] !text-sm">
                <thead><tr><th>Made</th><th>Restore point</th><th className="!text-right">Files</th><th className="!text-right">Size</th><th className="!text-right">Uploaded that night</th></tr></thead>
                <tbody>
                  {points.map((p, i) => (
                    <tr key={p.id}>
                      <td><span className="font-semibold">{when(p.time)}</span> <span className="text-muted">· {timeAgo(p.time).toLowerCase()}</span></td>
                      <td><span className="flex items-center gap-2 font-mono text-[13px]">{p.id}<CopyButton value={p.id} label={`restore point ${p.id}`} />
                        {i === 0 && <StatusChip tone="ok" label="Latest" dot={false} />}</span></td>
                      <td className="text-right">{p.files?.toLocaleString() ?? "—"}</td>
                      <td className="text-right">{bytes(p.bytes)}</td>
                      <td className="text-right text-muted">{bytes(p.uploaded)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </Card>

      <Card title="Copies on this server" subtitle="In /var/backups/kitomail · the last 7 days · fastest to restore, but lost if the server is">
        {copies.length === 0 ? <p className="m-0 text-muted">No copies listed yet. They appear after the next nightly run.</p> : (
          <div className="overflow-x-auto">
            <table className="data-table min-w-[620px] !text-sm">
              <thead><tr><th>Day</th>{PARTS.map(([, l]) => <th key={l} className="!text-right">{l}</th>)}<th className="!text-right">Total</th></tr></thead>
              <tbody>
                {copies.map((c) => (
                  <tr key={c.day}>
                    <td className="font-semibold">{new Date(`${c.day}T12:00:00`).toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" })}</td>
                    {PARTS.map(([k]) => <td key={k} className="text-right">{bytes(c.files[k])}</td>)}
                    <td className="text-right font-semibold">{bytes(Object.values(c.files).reduce((n, v) => n + v, 0))}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <div className="grid gap-[22px] xl:grid-cols-2">
        <Card title="Recent runs" subtitle={history.length ? `Last ${history.length}` : undefined}>
          {history.length === 0 ? <p className="m-0 text-muted">No runs recorded yet.</p> : (
            <ul className="m-0 list-none divide-y divide-border p-0">
              {history.map((h, i) => (
                <li key={i} className="flex items-start justify-between gap-3 py-2.5">
                  <div className="min-w-0">
                    <div className="text-[14px] font-semibold">{h.kind === "offsite" ? "Off-site copy" : "On this server"}
                      <span className="font-normal text-muted"> · {when(h.finished_at)}{h.started_at ? ` · took ${duration(h.started_at, h.finished_at)}` : ""}</span></div>
                    {h.state !== "ok" && <div className="text-[13px] text-danger">{h.detail}</div>}
                  </div>
                  <StatusChip tone={h.state === "ok" ? "ok" : "danger"} label={h.state === "ok" ? "Done" : "Failed"} dot={false} />
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card title="How to restore" subtitle="On the server as root. The same works on a new server with Docker and /opt/kitomail/offsite.env.">
          <ol className="m-0 flex list-none flex-col gap-3 p-0">
            {RESTORE_STEPS.map(([label, cmd], i) => (
              <li key={i}>
                <div className="mb-1 text-[13.5px] font-semibold">{i + 1}. {label}</div>
                <div className="flex items-start gap-2 rounded-lg bg-bg px-3 py-2">
                  <code className="min-w-0 flex-1 break-all text-[12.5px]">{cmd}</code>
                  <CopyButton value={cmd} label={label} />
                </div>
              </li>
            ))}
          </ol>
          <p className="mb-0 mt-3 text-[13px] text-muted">The encryption password is RESTIC_PASSWORD in /opt/kitomail/offsite.env. Keep a copy in a password manager: without it nothing can be restored.</p>
        </Card>
      </div>
    </>
  );
}
