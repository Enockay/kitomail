import type { DnsRecord } from "@/api/domains";
import { StatusChip } from "@/components/feedback/StatusChip";
import { useCopy } from "@/hooks/useCopy";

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

function CopyButton({ value, label }: { value: string; label: string }) {
  const { copied, copy } = useCopy();
  return (
    <button type="button" onClick={() => copy(value)} aria-label={`Copy ${label}`}
      className="min-h-[32px] rounded-md bg-primary-soft px-2.5 text-[12.5px] font-bold text-primary-ink">{copied ? "Copied" : "Copy"}</button>
  );
}

/** Automatic mode shows what DNS returned. Manual mode adds what to type, with copy buttons. */
export function DnsHealthTable({ records, manual }: { records: DnsRecord[]; manual: boolean }) {
  const sorted = [...records].sort((a, b) => ORDER.indexOf(a.purpose) - ORDER.indexOf(b.purpose));
  return (
    <div className="overflow-x-auto">
      <table className="data-table min-w-[560px] !text-sm">
        <thead><tr><th>Record</th><th>{manual ? "Add this value" : "Found in DNS"}</th><th className="!text-right">Status</th></tr></thead>
        <tbody>
          {sorted.map((r) => {
            const bad = r.observed_status !== "ok" && r.observed_status !== "unknown";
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
                    <span className={bad ? "text-danger" : ""}>{r.observed_value ?? (r.observed_status === "unknown" ? "Not checked yet" : "Nothing found")}</span>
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
  );
}
