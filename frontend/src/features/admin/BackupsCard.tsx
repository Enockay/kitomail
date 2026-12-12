import { useQuery } from "@tanstack/react-query";
import { Link, useLocation } from "react-router-dom";
import { adminApi } from "@/api/admin";
import type { Schema } from "@/api/schema";
import { StatusChip, type Tone } from "@/components/feedback/StatusChip";
import { Card } from "@/components/ui/Card";
import { Icon } from "@/components/ui/Icon";
import { timeAgo } from "@/lib/format";

type Part = Schema<"BackupPart">;

const STATE: Record<string, [Tone, string]> = {
  ok: ["ok", "Working"], running: ["info", "Running now"], failed: ["danger", "Failed"], late: ["warn", "Late"],
  not_set_up: ["neutral", "Not set up"], never_run: ["neutral", "Waiting for first run"],
};

// The steps the server scripts report, in order (infra/mailstack/server/backup.sh and offsite-backup.sh).
const LOCAL_STEPS = ["Saving the database", "Saving the mailboxes", "Saving DKIM keys and webmail contacts"];
const OFFSITE_STEPS = ["Connecting to Backblaze B2", "Uploading changes (encrypted)",
  "Removing restore points older than the keep rules", "Weekly check: making sure the stored backups can be read back"];

// Setting up off-site copies: what is done and what is left.
const SETUP = [
  "Create a private Backblaze B2 bucket and an application key for it",
  "Put the key and an encryption password in /opt/kitomail/offsite.env on the server",
  "First encrypted upload (runs with the nightly backup at 02:30, or start it by hand)",
  "Off-site copies running every night",
];

function setupStep(p: Part): number {
  if (p.state === "not_set_up") return 0;
  if (p.last_ok_at) return 3;
  return 2;   // the file is there and a first run has started or failed
}

function Steps({ steps, current, failed }: { steps: string[]; current: number; failed?: boolean }) {
  return (
    <ol className="m-0 mt-3 flex list-none flex-col gap-2 p-0 text-[13.5px]">
      {steps.map((s, i) => {
        const done = i < current;
        const now = i === current;
        return (
          <li key={s} className={`flex items-start gap-2.5 ${done ? "text-text" : now ? "font-semibold text-text" : "text-muted"}`}>
            <span className={`mt-[1px] grid h-[18px] w-[18px] flex-none place-items-center rounded-full text-[11px] font-bold ${
              done ? "bg-ok text-white" : now ? (failed ? "bg-danger text-white" : "bg-primary text-white") : "border border-border bg-surface"}`}>
              {done ? <Icon name="check" size={12} strokeWidth={3} /> : now && failed ? "!" : i + 1}
            </span>
            <span>{s}{now && !failed && <span className="ml-1.5 inline-block h-2 w-2 animate-pulse rounded-full bg-primary align-middle" aria-hidden />}</span>
          </li>
        );
      })}
    </ol>
  );
}

function Row({ title, where, part, steps, setup }: { title: string; where: string; part: Part; steps: string[]; setup?: boolean }) {
  const [tone, label] = STATE[part.state] ?? ["neutral", part.state];
  const runStep = part.state === "running" ? Math.max(0, steps.findIndex((s) => part.detail.startsWith(s.slice(0, 18)))) : -1;
  const failedRun = part.state === "failed" && !!part.last_ok_at;
  return (
    <div className="flex flex-col gap-1 py-4 first:pt-0 last:pb-0">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <div className="text-[15px] font-extrabold">{title}</div>
          <div className="text-[13px] text-muted">{where}</div>
        </div>
        <StatusChip tone={tone} label={label} />
      </div>
      <p className={`m-0 mt-1 text-[14px] ${part.state === "failed" ? "text-danger" : part.state === "late" ? "text-warn" : "text-muted"}`}>{part.detail}</p>
      <div className="flex flex-wrap gap-x-5 gap-y-1 text-[13px] text-muted">
        {part.last_ok_at && <span>Last good backup: <b className="text-text">{timeAgo(part.last_ok_at)}</b></span>}
        {part.size && <span>{setup ? "" : "Size: "}<b className="text-text">{part.size}</b></span>}
        {part.state === "running" && part.started_at && <span>Started {timeAgo(part.started_at)}</span>}
        {part.last_failed_at && part.state !== "failed" && <span>Last failure: {timeAgo(part.last_failed_at)}</span>}
      </div>
      {part.state === "running" && runStep >= 0 && <Steps steps={steps} current={runStep} />}
      {setup && (part.state === "not_set_up" || !part.last_ok_at) && (
        <>
          <div className="mt-2 text-[13px] font-semibold text-muted">Setting up · step {Math.min(setupStep(part) + 1, 4)} of 4</div>
          <Steps steps={SETUP} current={setupStep(part)} failed={part.state === "failed" && !failedRun} />
        </>
      )}
    </div>
  );
}

export function BackupsCard() {
  const q = useQuery({
    queryKey: ["admin", "backups"], queryFn: adminApi.backups,
    refetchInterval: (query) => (query.state.data && [query.state.data.local, query.state.data.offsite].some((p) => p.state === "running") ? 5000 : 60_000),
  });
  const b = q.data;
  const onPage = useLocation().pathname === "/admin/backups";
  const points = b?.restore_points.length ?? 0;
  return (
    <Card title={onPage ? "Status" : "Backups"} subtitle={b?.schedule}
      actions={!onPage && <Link to="/admin/backups" className="text-[13.5px] font-bold text-primary">{points ? `See all ${points} restore points` : "See backups"}</Link>}>
      {!b ? <p className="m-0 text-muted">{q.isError ? "Could not load backup status." : "Loading…"}</p> : (
        <div className="divide-y divide-border">
          <Row title="On this server" where="Database, mailboxes, DKIM keys and webmail contacts · 7 days kept" part={b.local} steps={LOCAL_STEPS} />
          <Row title="Off-site copy" where="Encrypted, in Backblaze B2 · 14 daily, 8 weekly, 12 monthly restore points" part={b.offsite} steps={OFFSITE_STEPS} setup />
        </div>
      )}
    </Card>
  );
}
