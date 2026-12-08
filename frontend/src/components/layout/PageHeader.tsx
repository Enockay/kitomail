import type { ReactNode } from "react";

export function PageHeader({ title, subtitle, actions, mono }:
  { title: ReactNode; subtitle?: ReactNode; actions?: ReactNode; mono?: boolean }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-4">
      <div className="min-w-0">
        <h1 className={`m-0 break-all text-[30px] font-extrabold tracking-[-0.025em] ${mono ? "font-mono text-[28px] tracking-[-0.02em]" : ""}`}>{title}</h1>
        {subtitle && <div className="text-[15px] text-muted">{subtitle}</div>}
      </div>
      {actions && <div className="flex flex-wrap gap-2.5">{actions}</div>}
    </div>
  );
}
