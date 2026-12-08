import { NavLink, Outlet } from "react-router-dom";

const NAV = [
  { to: "/", label: "Dashboard" },
  { to: "/domains", label: "Domains" },
  { to: "/mailboxes", label: "Mailboxes" },
  { to: "/aliases", label: "Aliases" },
  { to: "/billing", label: "Billing" },
  { to: "/team", label: "Team" },
];

export function AppShell() {
  return (
    <div className="flex min-h-screen">
      <aside className="hidden w-56 shrink-0 border-r border-border bg-surface p-4 md:block">
        <div className="mb-6 text-lg font-semibold text-accent">KitoMail</div>
        <nav className="flex flex-col gap-1">
          {NAV.map((n) => (
            <NavLink
              key={n.to}
              to={n.to}
              end={n.to === "/"}
              className={({ isActive }) =>
                `rounded-md px-3 py-2 text-sm ${isActive ? "bg-bg text-text" : "text-muted hover:text-text"}`
              }
            >
              {n.label}
            </NavLink>
          ))}
        </nav>
      </aside>
      <main className="flex-1 p-6">
        <Outlet />
      </main>
    </div>
  );
}
