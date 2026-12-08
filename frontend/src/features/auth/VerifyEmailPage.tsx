import { useMutation } from "@tanstack/react-query";
import { useEffect } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { authApi } from "@/api/auth";
import { errorMessage } from "@/api/client";
import { InlineAlert } from "@/components/feedback/InlineAlert";
import { AuthLayout } from "@/components/layout/AuthLayout";

export function VerifyEmailPage() {
  const [params] = useSearchParams();
  const token = params.get("token");
  const verify = useMutation({ mutationFn: authApi.verifyEmail });
  const { mutate } = verify;

  useEffect(() => {
    if (token) mutate(token);
  }, [token, mutate]);

  return (
    <AuthLayout title="Confirm your email">
      {!token && <InlineAlert>This link is missing its token. Open the link from the email again.</InlineAlert>}
      {verify.isPending && <p className="text-sm text-muted">Confirming…</p>}
      {verify.isError && <InlineAlert>{errorMessage(verify.error)}</InlineAlert>}
      {verify.isSuccess && (
        <div className="space-y-3">
          <InlineAlert tone="info" title="Email confirmed">You can now add your domain.</InlineAlert>
          <Link to="/domains/new" className="block text-center text-[14.5px] font-bold text-primary no-underline">Add a domain</Link>
        </div>
      )}
    </AuthLayout>
  );
}
