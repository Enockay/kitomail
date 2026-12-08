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

/** Automatic mode shows what DNS returned. Manual mode adds what to type, with copy buttons. */
export function DnsHealthTable({ records, manual }: { records: DnsRecord[]; manual: boolean }) {
  const sorted = [...records].sort((a, b) => ORDER.indexOf(a.purpose) - ORDER.indexOf(b.purpose));
  return (
    <>
    <MobileList>
      {sorted.map((r) => {
        const bad = r.observed_status !== "ok" && r.observed_status !== "unknown";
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
    </>
  );
}
