import type { ReactNode } from "react";

/** On phones, tables are replaced by this stacked list (tables stay from the sm breakpoint up). */
export function MobileList({ children }: { children: ReactNode }) {
  return <ul className="m-0 list-none divide-y divide-border p-0 sm:hidden">{children}</ul>;
}

export function MobileItem({ children }: { children: ReactNode }) {
  return <li className="flex flex-col gap-2 py-3.5">{children}</li>;
}
