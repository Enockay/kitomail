import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { Link, useSearchParams } from "react-router-dom";
import { z } from "zod";
import { authApi } from "@/api/auth";
import { errorMessage } from "@/api/client";
import { InlineAlert } from "@/components/feedback/InlineAlert";
import { AuthLayout } from "@/components/layout/AuthLayout";
import { Button } from "@/components/ui/Button";
import { PasswordField } from "@/components/ui/PasswordField";
import { password } from "@/lib/zod-schemas";

const schema = z.object({ password, confirm: z.string() })
  .refine((v) => v.password === v.confirm, { path: ["confirm"], message: "The passwords do not match." });
type Values = z.infer<typeof schema>;

export function ResetPasswordPage() {
  const token = useSearchParams()[0].get("token") ?? "";
  const { register, handleSubmit, formState: { errors } } = useForm<Values>({ resolver: zodResolver(schema) });
  const reset = useMutation({ mutationFn: (v: Values) => authApi.resetPassword(token, v.password) });
  return (
    <AuthLayout title="Choose a new password">
      {reset.isSuccess ? (
        <div className="space-y-3">
          <InlineAlert tone="info" title="Password changed">All your sessions were signed out.</InlineAlert>
          <Link to="/login" className="block text-center text-[14.5px] font-bold text-primary no-underline">Sign in</Link>
        </div>
      ) : (
        <form className="flex flex-col gap-[18px]" noValidate onSubmit={handleSubmit((v) => reset.mutate(v))}>
          {!token && <InlineAlert>This link is missing its token. Open the link from the email again.</InlineAlert>}
          {reset.isError && <InlineAlert>{errorMessage(reset.error)}</InlineAlert>}
          <PasswordField label="New password" autoComplete="new-password" placeholder="Create a strong password" {...register("password")}
            error={errors.password?.message} />
          <PasswordField label="Repeat the password" autoComplete="new-password" placeholder="Type it again" {...register("confirm")}
            error={errors.confirm?.message} />
          <Button type="submit" className="w-full !min-h-[50px] !text-[15.5px]" loading={reset.isPending} disabled={!token}>Save password</Button>
        </form>
      )}
    </AuthLayout>
  );
}
