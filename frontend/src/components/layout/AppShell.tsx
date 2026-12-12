import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { formatDate } from "@/lib/format";
import { useUsage } from "@/api/account";
import { authApi } from "@/api/auth";
import { Avatar } from "@/components/ui/Avatar";
import { Button } from "@/components/ui/Button";
import { Icon, type IconName } from "@/components/ui/Icon";
import { useMe } from "@/routes/guards";
import { useAuth } from "@/store/auth";
import { SupportProvider } from "@/features/support/SupportWidget";

const NAV: { to: string; label: string; icon: IconName }[] = [
  { to: "/", label: "Dashboard", icon: "dashboard" },
  { to: "/domains", label: "Domains", icon: "globe" },
  { to: "/mailboxes", label: "Mailboxes", icon: "mail" },
  { to: "/aliases", label: "Aliases", icon: "at" },
  { to: "/email-api", label: "Email API", icon: "code" },
  { to: "/billing", label: "Billing", icon: "card" },
  { to: "/team", label: "Team", icon: "team" },
  { to: "/settings", label: "Settings", icon: "sliders" },
];

const ROLE_LABEL: Record<string, string> = { owner: "Owner", admin: "Admin", member: "Member", billing: "Billing" };

function Logo({ small }: { small?: boolean }) {
  return (
    <div className="flex items-center gap-3">
      <div className={`grid place-items-center rounded-[11px] bg-primary text-white ${small ? "h-[34px] w-[34px]" : "h-[38px] w-[38px]"}`}>
        <Icon name="mail" size={small ? 20 : 22} strokeWidth={1.8} />
      </div>
      <div>
        <div className="text-[19px] font-extrabold leading-tight text-white">KitoMail</div>
        {!small && <div className="text-[12.5px] text-navy-muted">by Blackie Networks</div>}
      </div>
    </div>
  );
}

function PastDueBanner() {
  const u = useUsage().data;
  const { pathname } = useLocation();
  if (u?.account_status === "suspended") {
    return (
      <div className="rounded-[14px] border border-danger-border bg-danger-soft px-5 py-3 text-[14.5px] text-danger">
        <b>Your account is suspended.</b> Mailboxes still receive mail but cannot send. Contact KitoMail support to sort it out.
      </div>
    );
  }
  if (u?.account_status !== "past_due" || pathname.startsWith("/billing")) return null;
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 rounded-[14px] border border-danger-border bg-danger-soft px-5 py-3 text-[14.5px] text-danger">
      <span><b>Your plan has ended.</b> Mailboxes still receive mail but cannot send until you renew.</span>
      <Link to="/billing" className="font-bold text-danger">Renew now</Link>
    </div>
  );
}

function PlanCard() {
  const u = useUsage().data;
  if (!u) return null;
  const pct = u.plan.max_mailboxes ? Math.min(100, (u.mailboxes / u.plan.max_mailboxes) * 100) : 0;
  return (
    <Link to="/billing" className="block rounded-[14px] bg-white/[.06] p-4 no-underline hover:bg-white/[.09]">
      <div className="text-[15px] font-bold text-white">{u.plan.name} plan</div>
      <div className={`mb-3 text-[13px] ${u.account_status === "past_due" ? "font-bold text-[#FF9C8A]" : "text-navy-muted"}`}>
        {u.account_status === "trial" ? `Trial ends ${formatDate(u.period_end)}`
          : u.account_status === "past_due" ? "Ended: renew to send mail" : `Paid until ${formatDate(u.period_end)}`}
      </div>
      <div className="h-1.5 rounded-full bg-white/[.12]">
        <div className="h-1.5 rounded-full bg-[#7C97FF]" style={{ width: `${pct}%` }} />
      </div>
      <div className="mt-2 text-[13px] text-navy-text">{u.mailboxes} of {u.plan.max_mailboxes} mailboxes used</div>
    </Link>
  );
}

export function AppShell() {
  const me = useMe().data;
  const accountId = useAuth((s) => s.accountId);
  const account = me?.accounts.find((a) => a.id === accountId);
  const [menuOpen, setMenuOpen] = useState(false);
  const [q, setQ] = useState("");
  const qc = useQueryClient();
  const navigate = useNavigate();

  const logout = useMutation({
    mutationFn: authApi.logout,
    onSettled: () => {
      useAuth.getState().setToken(null);
      useAuth.getState().setAccount(null);
      qc.clear();
      navigate("/login");
    },
  });
  const resend = useMutation({ mutationFn: authApi.resendVerification });

  function onSearch(e: FormEvent) {
    e.preventDefault();
    navigate(`/mailboxes${q.trim() ? `?q=${encodeURIComponent(q.trim())}` : ""}`);
  }

  const nav = (
    <nav className="flex flex-col gap-1" aria-label="Main">
      <div className="px-3 pb-1.5 text-[12.5px] font-semibold text-navy-muted">Workspace</div>
      {NAV.map((n) => (
        <NavLink key={n.to} to={n.to} end={n.to === "/"} onClick={() => setMenuOpen(false)}
          className={({ isActive }) => `flex items-center gap-3 rounded-[10px] px-3 py-2.5 text-[15px] font-semibold no-underline
            ${isActive ? "bg-white/10 text-white" : "text-navy-text hover:bg-white/[.07]"}`}>
          <Icon name={n.icon} />
          {n.label}
        </NavLink>
      ))}
      {me?.is_platform_admin && (
        <>
          <div className="px-3 pb-1.5 pt-5 text-[12.5px] font-semibold text-navy-muted">KitoMail staff</div>
          <NavLink to="/admin" onClick={() => setMenuOpen(false)}
            className="flex items-center gap-3 rounded-[10px] px-3 py-2.5 text-[15px] font-semibold text-[#FCD34D] no-underline hover:bg-white/[.07]">
            <Icon name="shield" /> Admin
          </NavLink>
        </>
      )}
    </nav>
  );

  const name = me?.full_name || me?.email || "";

  return (
    <SupportProvider>
    <div className="flex min-h-screen flex-col bg-bg md:flex-row">
      {/* Phone header */}
      <header className="sticky top-0 z-30 flex items-center justify-between bg-navy px-4 py-3 md:hidden">
        <Logo small />
        <button type="button" aria-label="Menu" aria-expanded={menuOpen} onClick={() => setMenuOpen((o) => !o)}
          className="grid h-11 w-11 place-items-center rounded-[10px] text-white">
          <Icon name="menu" />
        </button>
      </header>
      {menuOpen && <div className="sticky top-[68px] z-30 bg-navy px-3.5 pb-4 md:hidden">{nav}</div>}

      <div className="hidden w-[248px] flex-none bg-navy md:block">
        <aside className="sticky top-0 flex h-screen flex-col gap-1 overflow-y-auto px-3.5 py-[22px]">
          <div className="px-2 pb-[26px] pt-0.5"><Logo /></div>
          {nav}
          <div className="mt-auto"><PlanCard /></div>
        </aside>
      </div>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex items-center gap-3.5 border-b border-border bg-surface/95 px-[clamp(18px,3vw,40px)] py-3.5 backdrop-blur max-md:top-[68px]">
          <form onSubmit={onSearch} role="search" className="flex min-w-0 flex-[0_1_380px] items-center gap-2.5 rounded-[10px] border border-border bg-bg px-3.5">
            <Icon name="search" size={18} className="text-muted" strokeWidth={1.8} />
            <label className="sr-only" htmlFor="global-search">Search mailboxes</label>
            <input id="global-search" type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search mailboxes"
              className="min-w-0 flex-1 border-0 bg-transparent py-[11px] text-[14.5px] outline-none" />
          </form>
          <span className="flex-1" />
          <div className="flex items-center gap-2.5">
            <Avatar name={name || "?"} />
            <div className="hidden leading-tight sm:block">
              <div className="text-sm font-bold">{name}</div>
              <div className="text-[12.5px] text-muted">{ROLE_LABEL[account?.role ?? ""] ?? ""}{account ? ` · ${account.name}` : ""}</div>
            </div>
            <button type="button" aria-label="Sign out" title="Sign out" onClick={() => logout.mutate()}
              className="ml-1 grid h-10 w-10 place-items-center rounded-[10px] border border-border text-muted hover:text-text">
              <Icon name="logout" size={19} />
            </button>
          </div>
        </header>

        <main className="flex flex-col gap-[22px] px-[clamp(18px,3vw,40px)] pb-10 pt-7">
          {me && !me.email_verified && (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-[14px] border border-[#F3D9A0] bg-[#FFF7E6] px-5 py-3 text-[14.5px] text-[#5C4400]">
              <span>Confirm your email address ({me.email}) to add a domain.</span>
              <Button variant="ghost" loading={resend.isPending} disabled={resend.isSuccess} onClick={() => resend.mutate()}>
                {resend.isSuccess ? "Email sent" : "Resend the email"}
              </Button>
            </div>
          )}
          <PastDueBanner />
          <Outlet />
        </main>
      </div>
    </div>
    </SupportProvider>
  );
}
