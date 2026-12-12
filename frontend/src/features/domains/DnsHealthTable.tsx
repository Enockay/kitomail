import type { DnsRecord } from "@/api/domains";
import { StatusChip } from "@/components/feedback/StatusChip";
import { CopyButton } from "@/components/ui/CopyField";
import { MobileItem, MobileList } from "@/components/ui/MobileList";

export const RECORD_LABELS: Record<string, string> = {
  verify: "Ownership check", mx: "Incoming mail (MX)", spf: "Sender policy (SPF)", dkim: "Signature (DKIM)",
  dmarc: "Policy (DMARC)", autoconfig: "Thunderbird setup", autodiscover: "Outlook setup",
  srv_imaps: "IMAP service (SRV)", srv_submission: "SMTP service (SRV)",
};
const ORDER = Object.keys(RECORD_LABELS);

export function expectedValue(r: DnsRecord) {
  if (r.type === "MX") return `${r.priority} ${r.value}`;
  if (r.type === "SRV") return `${r.priority} ${r.weight} ${r.port} ${r.value}`;
  return r.value;
}

/** Automatic mode shows what DNS returned. Manual mode shows each field the way DNS providers' forms ask for it. */
export function DnsHealthTable({ records, manual, domain, dnsHost, settling = false }:
  { records: DnsRecord[]; manual: boolean; domain?: string; dnsHost?: string | null; settling?: boolean }) {
  // Just after a change is written, a wrong value is usually the old one still being served: show "Updating".
  const view = (r: DnsRecord) => (settling && !manual && (r.observed_status === "missing" || r.observed_status === "mismatch")
    ? { ...r, observed_status: "updating" } : r);
  const sorted = [...records].sort((a, b) => ORDER.indexOf(a.purpose) - ORDER.indexOf(b.purpose)).map(view);
  if (manual) return <ManualRecords records={sorted} domain={domain} dnsHost={dnsHost ?? null} />;
  return (
    <>
    <MobileList>
      {sorted.map((r) => {
        const bad = !["ok", "unknown", "updating"].includes(r.observed_status);
        return (
          <MobileItem key={r.id}>
            <div className="flex items-start justify-between gap-2">
              <div className="text-[14.5px] font-bold">{RECORD_LABELS[r.purpose] ?? r.purpose}</div>
              <StatusChip status={r.observed_status} dot={false} />
            </div>
            <div className="flex items-center justify-between gap-2 rounded-lg bg-bg px-3 py-2">
              <div className="min-w-0">
                <div className="text-[12px] font-semibold text-muted">{r.type} host</div>
                <div className="break-all font-mono text-[13px]">{r.host}</div>
              </div>
              {manual && <CopyButton value={r.host} label={`${r.purpose} host`} />}
            </div>
            <div className="flex items-center justify-between gap-2 rounded-lg bg-bg px-3 py-2">
              <div className="min-w-0">
                <div className="text-[12px] font-semibold text-muted">{manual ? "Value" : "Found in DNS"}</div>
                <div className={`break-all font-mono text-[13px] ${!manual && bad ? "text-danger" : ""}`}>
                  {manual ? expectedValue(r) : r.observed_value ?? (r.observed_status === "unknown" ? "Not checked yet" : "Nothing found")}
                </div>
              </div>
              {manual && <CopyButton value={expectedValue(r)} label={`${r.purpose} value`} />}
            </div>
            {manual && bad && r.observed_value && <div className="break-all font-mono text-[12.5px] text-danger">Found instead: {r.observed_value}</div>}
          </MobileItem>
        );
      })}
    </MobileList>
    <div className="hidden overflow-x-auto sm:block">
      <table className="data-table min-w-[560px] !text-sm">
        <thead><tr><th>Record</th><th>{manual ? "Add this value" : "Found in DNS"}</th><th className="!text-right">Status</th></tr></thead>
        <tbody>
          {sorted.map((r) => {
            const bad = !["ok", "unknown", "updating"].includes(r.observed_status);
            return (
              <tr key={r.id} className="align-top">
                <td className="py-3 pr-3.5">
                  <div className="text-[14.5px] font-bold">{RECORD_LABELS[r.purpose] ?? r.purpose}</div>
                  <div className="flex items-center gap-2 font-mono text-[12.5px] text-muted">
                    {r.type} {r.host}{manual && <CopyButton value={r.host} label={`${r.purpose} host`} />}
                  </div>
                </td>
                <td className="max-w-[340px] break-all py-3 pr-3.5 font-mono text-[12.5px]">
                  {manual ? (
                    <div className="flex items-start gap-2">
                      <span className="min-w-0 flex-1">{expectedValue(r)}</span>
                      <CopyButton value={expectedValue(r)} label={`${r.purpose} value`} />
                    </div>
                  ) : (
                    <span className={bad ? "text-danger" : r.observed_status === "updating" ? "text-muted" : ""}>{r.observed_value ?? (r.observed_status === "unknown" ? "Not checked yet" : "Nothing found")}</span>
                  )}
                  {manual && bad && r.observed_value && <div className="mt-1 text-danger">Found instead: {r.observed_value}</div>}
                </td>
                <td className="py-3 text-right"><StatusChip status={r.observed_status} dot={false} /></td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
    </>
  );
}

/* ---------- Adding records by hand ---------- */

const VALUE_LABEL: Record<string, string> = { MX: "Mail server", CNAME: "Points to", A: "IP address", AAAA: "IP address", TXT: "Value", SRV: "Target" };

/** Provider quirks people trip over, keyed by the detected DNS company. */
function providerTips(dnsHost: string | null): string[] {
  const h = (dnsHost ?? "").toLowerCase();
  if (h.startsWith("hosting.com") && !h.includes("cpanel")) {
    return ["At hosting.com, leave Host **empty** where it says @ (their form says \"Leave blank for root\")."];
  }
  if (h.startsWith("cloudflare")) return ["At Cloudflare, set **Proxy status** to **DNS only** (grey cloud) for every record here."];
  if (h.startsWith("godaddy")) return ["At GoDaddy, type **@** in Name for the domain itself."];
  if (h.startsWith("namecheap")) return ["At Namecheap, open **Advanced DNS**. For MX, first set **Mail settings** to **Custom MX**."];
  return [];
}

function Rich({ text }: { text: string }) {
  return <>{text.split("**").map((part, i) => (i % 2 ? <b key={i} className="text-text">{part}</b> : part))}</>;
}

function Box({ label, value, copy = true, hint, size = "mid" }:
  { label: string; value: string; copy?: boolean; hint?: string; size?: "small" | "mid" | "wide" }) {
  const width = size === "small" ? "flex-[0_0_auto] min-w-[92px]" : size === "wide" ? "flex-[2_1_260px]" : "flex-[1_1_180px]";
  return (
    <div className={`min-w-0 rounded-lg bg-bg px-3 py-2 ${width}`}>
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="text-[12px] font-semibold text-muted">{label}</div>
          <div className="break-all font-mono text-[13.5px]">{value}</div>
        </div>
        {copy && <CopyButton value={value} label={label} />}
      </div>
      {hint && <div className="mt-1 text-[12px] text-muted">{hint}</div>}
    </div>
  );
}

function ManualRecords({ records, domain, dnsHost }: { records: DnsRecord[]; domain?: string; dnsHost: string | null }) {
  const tips = [
    ...providerTips(dnsHost),
    "**Host @** means the domain itself. If your provider says to leave the host blank for the root domain, leave it blank.",
    `Type the Host exactly as shown. Most providers add ${domain ? `**.${domain}**` : "your domain"} on the end for you, so do not type it yourself.`,
    "Put the **Priority** in its own box. The mail server box gets only the name, for example mail.kitomailer.com.",
    "TTL: choose 1 hour, or leave the default.",
  ];
  return (
    <div className="flex flex-col gap-3">
      <div className="rounded-xl border border-primary/25 bg-primary-soft px-4 py-3 text-[13.5px] text-text">
        <div className="mb-1 font-bold text-primary-ink">Tips before you start{dnsHost ? ` (your DNS is at ${dnsHost})` : ""}</div>
        <ul className="m-0 list-disc space-y-0.5 pl-5">{tips.map((t) => <li key={t}><Rich text={t} /></li>)}</ul>
      </div>
      {records.map((r) => {
        const bad = r.observed_status !== "ok" && r.observed_status !== "unknown";
        const root = r.host === "@" || r.host === "";
        const [service, proto] = r.type === "SRV" ? r.host.split(".") : [];
        return (
          <div key={r.id} className={`rounded-xl border px-4 py-3 ${bad && r.observed_status !== "missing" ? "border-danger-border" : "border-border"}`}>
            <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
              <div className="text-[14.5px] font-bold">{RECORD_LABELS[r.purpose] ?? r.purpose}</div>
              <StatusChip status={r.observed_status} dot={false} />
            </div>
            <div className="flex flex-wrap gap-2">
              <Box label="Type" value={r.type} copy={false} size="small" />
              <Box label="Host / Name" value={root ? "@" : r.host} hint={root ? "The domain itself. Blank if your provider asks." : undefined} />
              {(r.type === "MX" || r.type === "SRV") && <Box label="Priority" value={String(r.priority ?? 0)} size="small" />}
              {r.type === "SRV" && <Box label="Weight" value={String(r.weight ?? 0)} size="small" />}
              {r.type === "SRV" && <Box label="Port" value={String(r.port ?? 0)} size="small" />}
              <Box label={VALUE_LABEL[r.type] ?? "Value"} value={r.value} size="wide" />
            </div>
            {r.type === "SRV" && (
              <p className="mt-2 text-[12.5px] text-muted">
                If your provider asks for them separately: Service <b className="font-mono text-text">{service}</b>,
                Protocol <b className="font-mono text-text">{proto}</b>, Name <b className="font-mono text-text">@</b> (or blank).
              </p>
            )}
            {bad && r.observed_value && <div className="mt-2 break-all font-mono text-[12.5px] text-danger">Found instead: {r.observed_value}</div>}
          </div>
        );
      })}
    </div>
  );
}
