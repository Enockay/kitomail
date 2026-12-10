import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { authApi } from "@/api/auth";
import { errorMessage } from "@/api/client";
import { InlineAlert } from "@/components/feedback/InlineAlert";
import { AuthLayout } from "@/components/layout/AuthLayout";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { useAuth } from "@/store/auth";

/** Shown instead of the app until the user confirms their email. The server refuses account routes until then. */
export function CheckEmailPage({ email }: { email: string }) {
  const qc = useQueryClient();
  const navigate = useNavigate();
  const resend = useMutation({ mutationFn: authApi.resendVerification });
  const logout = useMutation({
    mutationFn: authApi.logout,
    onSettled: () => {
      useAuth.getState().setToken(null);
      useAuth.getState().setAccount(null);
      qc.clear();
      navigate("/login");
    },
  });

  // When the link is opened in another tab, notice it and let the user in.
  useEffect(() => {
    const t = setInterval(() => qc.invalidateQueries({ queryKey: ["me"] }), 5000);
    const onFocus = () => qc.invalidateQueries({ queryKey: ["me"] });
    window.addEventListener("focus", onFocus);
    return () => { clearInterval(t); window.removeEventListener("focus", onFocus); };
  }, [qc]);

  return (
    <AuthLayout title="Check your inbox"
      subtitle={<>We sent a confirmation link to <span className="font-bold text-text">{email}</span>.</>}
      footer={<>Wrong address or account?{" "}
        <button type="button" className="font-bold text-primary" onClick={() => logout.mutate()}>Sign out</button></>}>
      <div className="flex flex-col gap-5">
        <div className="flex gap-4 rounded-2xl border border-border bg-white p-5">
          <span className="grid h-12 w-12 flex-none place-items-center rounded-xl bg-primary-soft text-primary">
            <Icon name="mail" size={24} />
          </span>
          <ol className="m-0 flex list-none flex-col gap-1.5 p-0 text-[14.5px] text-text">
            <li>1. Open the email from KitoMail.</li>
            <li>2. Click <span className="font-bold">Confirm my email</span>.</li>
            <li>3. Come back here: this page opens your account on its own.</li>
          </ol>
        </div>
        {resend.isSuccess && <InlineAlert tone="info" title="Sent again">Check your inbox, and the spam folder too.</InlineAlert>}
        {resend.isError && <InlineAlert>{errorMessage(resend.error)}</InlineAlert>}
        <Button variant="secondary" className="w-full !min-h-[50px]" loading={resend.isPending} onClick={() => resend.mutate()}>
          Send the email again
        </Button>
        <p className="text-center text-[13px] text-muted">Not there after a few minutes? Look in your spam or promotions folder.</p>
      </div>
    </AuthLayout>
  );
}
