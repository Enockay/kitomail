import type { ReactNode } from "react";

export function Card({ title, subtitle, actions, children, className = "" }:
  { title?: ReactNode; subtitle?: ReactNode; actions?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`card min-w-0 ${className}`}>
      {(title || actions) && (
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2.5">
          <div>
            {title && <h2 className="h2">{title}</h2>}
            {subtitle && <div className="text-[14.5px] text-muted">{subtitle}</div>}
          </div>
          {actions}
        </div>
      )}
      {children}
    </section>
  );
}

export function KeyValue({ label, children, first }: { label: string; children: ReactNode; first?: boolean }) {
  return (
    <div className={`flex justify-between gap-3 border-t border-border py-[11px] text-[14.5px] ${first ? "" : ""}`}>
      <span className="text-muted">{label}</span>
      <span className="text-right">{children}</span>
    </div>
  );
}
