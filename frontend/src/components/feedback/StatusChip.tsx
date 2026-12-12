// One tag for every status: text plus colour, never colour alone (section 18.4).
export type Tone = "ok" | "danger" | "warn" | "neutral" | "info";

export const TONE_CLASSES: Record<Tone, string> = {
  ok: "bg-ok-soft text-ok",
  danger: "bg-danger-soft text-danger",
  warn: "bg-warn-soft text-warn",
  neutral: "bg-neutral-soft text-neutral",
  info: "bg-primary-soft text-primary-ink",
};

const STATUS: Record<string, [Tone, string]> = {
  active: ["ok", "Active"], healthy: ["ok", "Healthy"], ok: ["ok", "OK"], ready: ["ok", "Ready"],
  provisioning: ["warn", "Setting up"], pending: ["warn", "Preparing"], awaiting_dns: ["warn", "Waiting for DNS"],
  verifying: ["warn", "Verifying"], unknown: ["neutral", "Not checked"],
  degraded: ["danger", "Degraded"], broken: ["danger", "Broken"], error: ["danger", "Error"],
  missing: ["danger", "Missing"], mismatch: ["danger", "Wrong value"], conflict: ["danger", "Conflict"], updating: ["info", "Updating"],
  suspended: ["neutral", "Suspended"], deleting: ["neutral", "Deleted"], disabled: ["neutral", "Disabled"],
  trial: ["info", "Trial"], past_due: ["warn", "Payment due"],
};

export function StatusChip({ status, label, tone, dot = true }:
  { status?: string; label?: string; tone?: Tone; dot?: boolean }) {
  const [t, text] = STATUS[status ?? ""] ?? ["neutral", (status ?? "").replace(/_/g, " ")];
  return (
    <span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-[11px] py-[3px] text-[13px] font-bold ${TONE_CLASSES[tone ?? t]}`}>
      {dot && <span className="h-[7px] w-[7px] rounded-full bg-current" aria-hidden />}
      {label ?? text}
    </span>
  );
}

export function Tag({ tone, children }: { tone: Tone; children: React.ReactNode }) {
  return <span className={`inline-block rounded-md px-2 py-0.5 text-xs font-bold ${TONE_CLASSES[tone]}`}>{children}</span>;
}
