import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { authApi } from "@/api/auth";
import { CheckEmailPage } from "@/features/auth/CheckEmailPage";
import { LandingPage } from "@/features/landing/LandingPage";
import { useAuth } from "@/store/auth";

/** The access token lives in memory, so a page reload restores it from the refresh cookie first. */
export function useMe() {
  return useQuery({
    queryKey: ["me"],
    queryFn: async () => {
      const { accessToken, setToken, setAccount } = useAuth.getState();
      if (!accessToken) {
        const t = await authApi.refresh();
        setToken(t.access_token);
        setAccount(t.account_id ?? null);
      }
      const me = await authApi.me();
      if (!useAuth.getState().accountId && me.accounts[0]) setAccount(me.accounts[0].id);
      return me;
    },
    retry: false,
    staleTime: 60_000,
  });
}

export function useCurrentRole(): string | undefined {
  const me = useMe().data;
  const accountId = useAuth((s) => s.accountId);
  return me?.accounts.find((a) => a.id === accountId)?.role;
}

export function RequireAuth({ children }: { children: ReactNode }) {
  const me = useMe();
  const loc = useLocation();
  if (me.isLoading) {
    return <div className="flex min-h-screen items-center justify-center text-muted">Loading…</div>;
  }
  if (me.isError) {
    // Visitors who are not signed in see the landing page at the root, and sign in for anything deeper.
    if (loc.pathname === "/") return <LandingPage />;
    return <Navigate to={`/login?next=${encodeURIComponent(loc.pathname + loc.search)}`} replace />;
  }
  if (!me.data?.email_verified) return <CheckEmailPage email={me.data?.email ?? ""} />;
  return <>{children}</>;
}

export function RequireRole({ roles, children }: { roles: string[]; children: ReactNode }) {
  const role = useCurrentRole();
  if (!role || !roles.includes(role)) {
    return <p className="text-muted">Your role does not give access to this page.</p>;
  }
  return <>{children}</>;
}
