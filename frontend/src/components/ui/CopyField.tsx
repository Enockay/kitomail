import { useCopy } from "@/hooks/useCopy";

function CopyButton({ value, label }: { value: string; label: string }) {
  const { copied, copy } = useCopy();
  return (
    <button type="button" onClick={() => copy(value)} aria-label={`Copy ${label}`}
      className="min-h-[36px] flex-none rounded-lg bg-primary-soft px-3 text-[13px] font-bold text-primary-ink hover:brightness-95">
      {copied ? "Copied" : "Copy"}
    </button>
  );
}

/** A settings row. Phones: label above value, Copy on the right. Wider: label left, value right. */
export function CopyRow({ label, value, stacked }: { label: string; value: string; stacked?: boolean }) {
  return (
    <div className={`flex items-center justify-between gap-3 border-t border-border py-2.5 first:border-t-0 ${stacked ? "px-[18px]" : "px-3.5"}`}>
      <div className={`min-w-0 flex-1 ${stacked ? "" : "sm:flex sm:items-center sm:justify-between sm:gap-3"}`}>
        <div className={`text-[12.5px] font-semibold text-muted ${stacked ? "" : "sm:text-[14.5px] sm:font-normal"}`}>{label}</div>
        <div className="break-all font-mono text-[13.5px] font-medium sm:text-[13px]">{value}</div>
      </div>
      <CopyButton value={value} label={label} />
    </div>
  );
}

export function CopyField({ label, value }: { label?: string; value: string }) {
  return (
    <div className="overflow-hidden rounded-xl border border-border">
      <CopyRow label={label ?? ""} value={value} />
    </div>
  );
}

export { CopyButton };
