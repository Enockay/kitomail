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
import { useSignIn } from "@/lib/useSignIn";

const schema = z.object({ email, password: z.string().min(1, "Enter your password.") });
type Values = z.infer<typeof schema>;

export function LoginPage() {
  const signIn = useSignIn();
  const { register, handleSubmit, formState: { errors } } = useForm<Values>({ resolver: zodResolver(schema) });
  const login = useMutation({ mutationFn: authApi.login, onSuccess: signIn });

  return (
    <AuthLayout title="Sign in" footer={<>New here? <Link className="font-bold text-primary no-underline" to="/register">Create an account</Link></>}>
      <form className="space-y-4" onSubmit={handleSubmit((v) => login.mutate(v))} noValidate>
        {login.isError && <InlineAlert>{errorMessage(login.error)}</InlineAlert>}
        <Field label="Email" type="email" autoComplete="email" {...register("email")} error={errors.email?.message} />
        <Field label="Password" type="password" autoComplete="current-password" {...register("password")}
          error={errors.password?.message} />
        <Button type="submit" className="w-full" loading={login.isPending}>Sign in</Button>
        <Link to="/forgot-password" className="block text-center text-[14.5px] font-semibold text-primary no-underline">
          Forgot your password?
        </Link>
      </form>
    </AuthLayout>
  );
}
