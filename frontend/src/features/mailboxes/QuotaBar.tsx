import { formatMb } from "@/api/account";

export function QuotaBar({ used, quota, width = 140 }: { used: number; quota: number; width?: number }) {
  const pct = quota ? Math.min(100, Math.max(1, Math.round((used / quota) * 100))) : 0;
  const color = pct >= 95 ? "var(--danger)" : pct >= 80 ? "var(--warn-strong)" : "var(--primary)";
  return (
    <div aria-label={`${formatMb(used)} of ${formatMb(quota)} used`}>
      <div className="h-1.5 rounded-full bg-border" style={{ width }}>
        <div className="h-1.5 rounded-full" style={{ width: `${pct}%`, background: color }} />
      </div>
      <div className="mt-1 text-[13px] text-muted">{formatMb(used)} of {formatMb(quota)}</div>
    </div>
  );
}
