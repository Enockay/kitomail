import { useCopy } from "@/hooks/useCopy";

/** A settings row: label on the left, mono value and a Copy button on the right. */
export function CopyRow({ label, value, stacked }: { label: string; value: string; stacked?: boolean }) {
  const { copied, copy } = useCopy();
  const btn = (
    <button type="button" onClick={() => copy(value)} aria-label={`Copy ${label}`}
      className="min-h-[36px] flex-none rounded-lg bg-primary-soft px-3 text-[13px] font-bold text-primary-ink hover:brightness-95">
      {copied ? "Copied" : "Copy"}
    </button>
  );
  if (stacked) {
    return (
      <div className="flex items-center justify-between gap-2.5 border-t border-border px-[18px] py-[11px]">
        <div className="min-w-0">
          <div className="text-[12.5px] font-semibold text-muted">{label}</div>
          <div className="break-all font-mono text-[13.5px] font-medium">{value}</div>
        </div>
        {btn}
      </div>
    );
  }
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border px-3.5 py-[9px] text-[14.5px] first:border-t-0">
      <span className="text-muted">{label}</span>
      <span className="flex min-w-0 items-center gap-2.5">
        <span className="break-all font-mono text-[13px] font-medium">{value}</span>
        {btn}
      </span>
    </div>
  );
}

/** Kept for places that show a single value to copy, such as a new password or link. */
export function CopyField({ label, value }: { label?: string; value: string }) {
  return (
    <div className="overflow-hidden rounded-xl border border-border">
      <CopyRow label={label ?? ""} value={value} />
    </div>
  );
}
