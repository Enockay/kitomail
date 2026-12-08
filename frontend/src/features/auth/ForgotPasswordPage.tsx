import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { Link } from "react-router-dom";
import { z } from "zod";
import { authApi } from "@/api/auth";
import { errorMessage } from "@/api/client";
import { InlineAlert } from "@/components/feedback/InlineAlert";
import { AuthLayout } from "@/components/layout/AuthLayout";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { email } from "@/lib/zod-schemas";

const schema = z.object({ email });

export function ForgotPasswordPage() {
  const { register, handleSubmit, formState: { errors } } = useForm<{ email: string }>({ resolver: zodResolver(schema) });
  const forgot = useMutation({ mutationFn: (v: { email: string }) => authApi.forgotPassword(v.email) });
  return (
    <AuthLayout title="Reset your password" footer={<Link className="font-bold text-primary no-underline" to="/login">Back to sign in</Link>}>
      {forgot.isSuccess ? (
        <InlineAlert tone="info" title="Check your email">
          If an account exists for that address, a reset link is on its way. It works for 1 hour.
        </InlineAlert>
      ) : (
        <form className="flex flex-col gap-[18px]" noValidate onSubmit={handleSubmit((v) => forgot.mutate(v))}>
          {forgot.isError && <InlineAlert>{errorMessage(forgot.error)}</InlineAlert>}
          <Field label="Email" type="email" autoComplete="email" {...register("email")} error={errors.email?.message} />
          <Button type="submit" className="w-full !min-h-[50px] !text-[15.5px]" loading={forgot.isPending}>Send reset link</Button>
        </form>
      )}
    </AuthLayout>
  );
}
