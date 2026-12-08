import type { ReactNode } from "react";
import { Icon } from "@/components/ui/Icon";

export function AuthLayout({ title, subtitle, children, footer }:
  { title: string; subtitle?: ReactNode; children: ReactNode; footer?: ReactNode }) {
  return (
    <div className="flex min-h-screen flex-col bg-bg">
      <div className="bg-navy px-5 pb-20 pt-6">
        <div className="mx-auto flex max-w-[420px] items-center gap-2.5">
          <div className="grid h-[34px] w-[34px] place-items-center rounded-[10px] bg-primary text-white"><Icon name="mail" size={20} strokeWidth={1.8} /></div>
          <span className="text-[17px] font-extrabold text-white">KitoMail</span>
        </div>
      </div>
      <div className="mx-auto -mt-14 w-full max-w-[420px] px-4 pb-10">
        <div className="rounded-2xl border border-border bg-surface p-6 shadow-sm">
          <h1 className="m-0 text-[24px] font-extrabold tracking-[-0.02em]">{title}</h1>
          {subtitle && <p className="mt-1 text-[14.5px] text-muted">{subtitle}</p>}
          <div className="mt-5">{children}</div>
        </div>
        {footer && <div className="mt-4 text-center text-[14.5px] text-muted">{footer}</div>}
      </div>
    </div>
  );
}
