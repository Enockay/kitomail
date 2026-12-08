import type { ReactNode } from "react";

export function PageHeader({ title, subtitle, actions, mono }:
  { title: ReactNode; subtitle?: ReactNode; actions?: ReactNode; mono?: boolean }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-4">
      <div className="min-w-0">
        <h1 className={`m-0 font-extrabold [overflow-wrap:anywhere] ${mono ? "font-mono text-[21px] tracking-[-0.02em] sm:text-[28px]" : "text-[26px] tracking-[-0.025em] sm:text-[30px]"}`}>{title}</h1>
        {subtitle && <div className="text-[15px] text-muted">{subtitle}</div>}
      </div>
      {actions && <div className="flex flex-wrap gap-2.5">{actions}</div>}
    </div>
  );
}
