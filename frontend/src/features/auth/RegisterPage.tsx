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
import { Field, Select } from "@/components/ui/Field";
import { PasswordField } from "@/components/ui/PasswordField";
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
    <AuthLayout title="Create your account" subtitle="1 month free trial. No card needed."
      footer={<>Already have an account? <Link className="font-bold text-primary no-underline" to="/login">Sign in</Link></>}>
      <form className="flex flex-col gap-[18px]" noValidate
        onSubmit={handleSubmit((v) => reg.mutate({ ...v, account_name: v.account_name || null }))}>
        {reg.isError && <InlineAlert>{errorMessage(reg.error)}</InlineAlert>}
        <div className="grid gap-[18px] sm:grid-cols-2">
          <Field label="Your name" autoComplete="name" placeholder="Jane Wanjiku" {...register("full_name")}
            error={errors.full_name?.message} />
          <Field label="Business name" autoComplete="organization" placeholder="Optional" {...register("account_name")} />
        </div>
        <Field label="Work email" type="email" autoComplete="email" placeholder="you@yourbusiness.co.ke"
          {...register("email")} error={errors.email?.message} />
        <PasswordField label="Password" autoComplete="new-password" placeholder="Create a strong password" {...register("password")}
          error={errors.password?.message} hint="At least 10 characters, with letters and numbers." />
        <Select label="Country" {...register("country")}>
          <option value="KE">Kenya (prices in KES)</option>
          <option value="UG">Uganda</option>
          <option value="TZ">Tanzania</option>
          <option value="RW">Rwanda</option>
          <option value="US">Another country (prices in USD)</option>
        </Select>
        <Button type="submit" className="mt-1 w-full !min-h-[50px] !text-[15.5px]" loading={reg.isPending}>Create account</Button>
        <p className="text-center text-[13px] text-muted">We send a link to confirm your email before you add a domain.</p>
      </form>
    </AuthLayout>
  );
}
