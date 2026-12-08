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
import { email, password } from "@/lib/zod-schemas";
import { useSignIn } from "@/lib/useSignIn";

const schema = z.object({
  full_name: z.string().trim().min(1, "Enter your name."),
  account_name: z.string().trim().optional(),
  email,
  password,
  country: z.string().length(2),
});
type Values = z.infer<typeof schema>;

export function RegisterPage() {
  const signIn = useSignIn();
  const { register, handleSubmit, formState: { errors } } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { country: "KE" },
  });
  const reg = useMutation({ mutationFn: authApi.register, onSuccess: signIn });

  return (
    <AuthLayout title="Create your account" subtitle="7 day free trial. No card needed."
      footer={<>Already have an account? <Link className="font-bold text-primary no-underline" to="/login">Sign in</Link></>}>
      <form className="space-y-4" noValidate
        onSubmit={handleSubmit((v) => reg.mutate({ ...v, account_name: v.account_name || null }))}>
        {reg.isError && <InlineAlert>{errorMessage(reg.error)}</InlineAlert>}
        <Field label="Your name" autoComplete="name" {...register("full_name")} error={errors.full_name?.message} />
        <Field label="Business name" hint="Optional. Defaults to your name." {...register("account_name")} />
        <Field label="Email" type="email" autoComplete="email" {...register("email")} error={errors.email?.message} />
        <Field label="Password" type="password" autoComplete="new-password" {...register("password")}
          error={errors.password?.message} hint="At least 10 characters, letters and numbers." />
        <label className="block space-y-1">
          <span className="text-sm font-medium">Country</span>
          <select {...register("country")} className="w-full rounded-md border border-border bg-bg px-3 py-2 text-sm">
            <option value="KE">Kenya (prices in KES)</option>
            <option value="UG">Uganda</option>
            <option value="TZ">Tanzania</option>
            <option value="RW">Rwanda</option>
            <option value="US">Other (prices in USD)</option>
          </select>
        </label>
        <Button type="submit" className="w-full" loading={reg.isPending}>Create account</Button>
      </form>
    </AuthLayout>
  );
}
