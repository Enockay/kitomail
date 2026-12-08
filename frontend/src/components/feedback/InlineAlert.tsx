import type { ReactNode } from "react";

const TONES = {
  error: "border-danger-border bg-danger-soft text-[#7A1812]",
  warn: "border-[#F3D9A0] bg-[#FFF7E6] text-[#5C4400]",
  info: "border-[#C9D5FF] bg-primary-soft text-primary-ink",
} as const;

export function InlineAlert({ tone = "error", title, children, action }:
  { tone?: keyof typeof TONES; title?: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div role={tone === "error" ? "alert" : "status"}
      className={`flex flex-wrap items-center justify-between gap-3.5 rounded-[14px] border px-5 py-4 text-[14.5px] ${TONES[tone]}`}>
      <div className="min-w-0 flex-[1_1_300px]">
        {title && <div className="text-base font-extrabold">{title}</div>}
        {children && <div>{children}</div>}
      </div>
      {action}
    </div>
  );
}
