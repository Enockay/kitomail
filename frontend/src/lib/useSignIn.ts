import { useQueryClient } from "@tanstack/react-query";
import { useNavigate, useSearchParams } from "react-router-dom";
import type { TokenOut } from "@/api/auth";
import { useAuth } from "@/store/auth";

export function useSignIn() {
  const qc = useQueryClient();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  return (t: TokenOut) => {
    useAuth.getState().setToken(t.access_token);
    useAuth.getState().setAccount(t.account_id ?? null);
    qc.removeQueries({ queryKey: ["me"] });
    const next = params.get("next");
    navigate(next && next.startsWith("/") && !next.startsWith("//") ? next : "/", { replace: true });
  };
}
