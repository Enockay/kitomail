import { useState, type ReactNode } from "react";
import { Link, NavLink, Outlet } from "react-router-dom";
import { ACCOUNT_STATUS, PAYMENT_STATUS } from "@/api/admin";
import { Icon, type IconName } from "@/components/ui/Icon";
import { useMe } from "@/routes/guards";

const NAV: { to: string; label: string; icon: IconName }[] = [
  { to: "/admin", label: "Overview", icon: "dashboard" },
  { to: "/admin/customers", label: "Customers", icon: "team" },
  { to: "/admin/plans", label: "Plans and prices", icon: "sliders" },
  { to: "/admin/payments", label: "Payments", icon: "card" },
  { to: "/admin/email-api", label: "Email API", icon: "code" },
  { to: "/admin/sending", label: "Sending", icon: "pause" },
  { to: "/admin/support", label: "Support", icon: "help" },
  { to: "/admin/backups", label: "Backups", icon: "shield" },
  { to: "/admin/activity", label: "Activity log", icon: "pulse" },
];

/** Shown only to platform admins; the API refuses everyone else as well. */
export function RequireAdmin({ children }: { children: ReactNode }) {
  const me = useMe().data;
  if (!me?.is_platform_admin) {
    return (
      <div className="grid min-h-screen place-items-center bg-bg p-6 text-center">
        <div>
          <h1 className="text-2xl font-extrabold">Admins only</h1>
          <p className="mt-2 text-muted">This area is for KitoMail staff.</p>
          <Link to="/" className="mt-4 inline-block font-bold text-primary">Back to your dashboard</Link>
        </div>
      </div>
    );
  }
  return <>{children}</>;
}

export function AdminLayout() {
  const [open, setOpen] = useState(false);
  const me = useMe().data;
  const nav = (
    <nav className="flex flex-col gap-1" aria-label="Admin">
      {NAV.map((n) => (
        <NavLink key={n.to} to={n.to} end={n.to === "/admin"} onClick={() => setOpen(false)}
          className={({ isActive }) => `flex items-center gap-3 rounded-[10px] px-3 py-2.5 text-[15px] font-semibold no-underline
            ${isActive ? "bg-white/10 text-white" : "text-navy-text hover:bg-white/[.07]"}`}>
          <Icon name={n.icon} /> {n.label}
        </NavLink>
      ))}
      <Link to="/" className="mt-4 flex items-center gap-3 rounded-[10px] px-3 py-2.5 text-[14.5px] font-semibold text-navy-muted no-underline hover:text-white">
        <Icon name="arrow" className="rotate-180" /> Back to my account
      </Link>
    </nav>
  );
  const brand = (
    <div className="flex items-center gap-3">
      <div className="grid h-[38px] w-[38px] place-items-center rounded-[11px] bg-[#F59E0B] text-navy"><Icon name="shield" size={21} /></div>
      <div className="min-w-0">
        <div className="text-[18px] font-extrabold leading-tight text-white">KitoMail Admin</div>
        <div className="truncate text-[12.5px] text-navy-muted" title={me?.email}>{me?.email}</div>
      </div>
    </div>
  );
  return (
    <div className="flex min-h-screen flex-col bg-bg md:flex-row">
      <header className="sticky top-0 z-30 flex items-center justify-between bg-navy px-4 py-3 md:hidden">
        {brand}
        <button type="button" aria-label="Menu" aria-expanded={open} onClick={() => setOpen((o) => !o)}
          className="grid h-11 w-11 place-items-center rounded-[10px] text-white"><Icon name="menu" /></button>
      </header>
      {open && <div className="sticky top-[64px] z-30 bg-navy px-3.5 pb-4 md:hidden">{nav}</div>}
      <div className="hidden w-[248px] flex-none bg-navy md:block">
        <aside className="sticky top-0 flex h-screen flex-col gap-6 px-3.5 py-[22px]">
          <div className="px-2">{brand}</div>
          {nav}
        </aside>
      </div>
      <main className="flex min-w-0 flex-1 flex-col gap-[22px] px-[clamp(18px,3vw,40px)] pb-10 pt-7">
        <Outlet />
      </main>
    </div>
  );
}

export function StatusChip({ status }: { status: string }) {
  const s = ACCOUNT_STATUS[status] ?? { label: status, tone: "bg-neutral-soft text-neutral" };
  return <span className={`inline-flex rounded-full px-2.5 py-0.5 text-[12.5px] font-bold ${s.tone}`}>{s.label}</span>;
}

export function PaymentChip({ status }: { status: string }) {
  return <span className={`inline-flex rounded-full px-2.5 py-0.5 text-[12.5px] font-bold capitalize ${PAYMENT_STATUS[status] ?? "bg-neutral-soft text-neutral"}`}>{status}</span>;
}

export function Stat({ label, value, note, tone = "text-text", to }:
  { label: string; value: ReactNode; note?: ReactNode; tone?: string; to?: string }) {
  const body = (
    <>
      <div className="text-[13px] font-semibold text-muted">{label}</div>
      <div className={`mt-1 text-[26px] font-extrabold tracking-[-0.02em] ${tone}`}>{value}</div>
      {note && <div className="mt-0.5 text-[13px] text-muted">{note}</div>}
    </>
  );
  return to
    ? <Link to={to} className="card block text-text no-underline transition hover:border-border-strong">{body}</Link>
    : <div className="card">{body}</div>;
}
