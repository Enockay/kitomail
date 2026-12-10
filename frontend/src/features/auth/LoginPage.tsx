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
import { PasswordField } from "@/components/ui/PasswordField";
import { email } from "@/lib/zod-schemas";
import { useSignIn } from "@/lib/useSignIn";

const schema = z.object({ email, password: z.string().min(1, "Enter your password.") });
type Values = z.infer<typeof schema>;

export function LoginPage() {
  const signIn = useSignIn();
  const { register, handleSubmit, formState: { errors } } = useForm<Values>({ resolver: zodResolver(schema) });
  const login = useMutation({ mutationFn: authApi.login, onSuccess: signIn });

  return (
    <AuthLayout title="Welcome back" subtitle="Sign in to manage your domains and mailboxes."
      footer={<>New to KitoMail? <Link className="font-bold text-primary no-underline" to="/register">Start a free trial</Link></>}>
      <form className="flex flex-col gap-[18px]" onSubmit={handleSubmit((v) => login.mutate(v))} noValidate>
        {login.isError && <InlineAlert>{errorMessage(login.error)}</InlineAlert>}
        <Field label="Email" type="email" autoComplete="email" placeholder="you@yourbusiness.co.ke" {...register("email")} error={errors.email?.message} />
        <div>
          <PasswordField label="Password" autoComplete="current-password" placeholder="Enter your password" {...register("password")}
            error={errors.password?.message} />
          <Link to="/forgot-password" className="mt-2 inline-block text-[13.5px] font-bold text-primary no-underline">
            Forgot your password?
          </Link>
        </div>
        <Button type="submit" className="w-full !min-h-[50px] !text-[15.5px]" loading={login.isPending}>Sign in</Button>
      </form>
    </AuthLayout>
  );
}
