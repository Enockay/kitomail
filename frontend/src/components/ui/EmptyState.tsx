import type { ReactNode } from "react";

export function EmptyState({ title, body, action }: { title: string; body?: ReactNode; action?: ReactNode }) {
  return (
    <div className="rounded-[14px] border border-dashed border-border-strong bg-surface p-10 text-center">
      <div className="text-base font-extrabold">{title}</div>
      {body && <p className="mx-auto mt-1 max-w-md text-[14.5px] text-muted">{body}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
