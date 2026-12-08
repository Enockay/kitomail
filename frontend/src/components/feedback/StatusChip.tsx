// One component for every status value: text plus colour, never colour alone (section 18.4).
const TONE: Record<string, string> = {
  active: "accent", healthy: "accent", ok: "accent",
  provisioning: "muted", pending: "muted", verifying: "muted", applying: "muted", unknown: "muted",
  awaiting_dns: "warn", degraded: "warn", past_due: "warn",
  error: "danger", broken: "danger", suspended: "danger", failed: "danger",
};

export function StatusChip({ status }: { status: string }) {
  const tone = TONE[status] ?? "muted";
  return (
    <span
      className="inline-flex items-center gap-1.5 rounded-full border border-border px-2 py-0.5 text-xs"
      style={{ color: `var(--${tone})` }}
    >
      <span className="h-1.5 w-1.5 rounded-full" style={{ background: `var(--${tone})` }} aria-hidden />
      {status.replace(/_/g, " ")}
    </span>
  );
}
