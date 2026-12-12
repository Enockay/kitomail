import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { useSearchParams } from "react-router-dom";
import { billingApi, formatKes } from "@/api/billing";
import { errorMessage } from "@/api/client";
import { InlineAlert } from "@/components/feedback/InlineAlert";
import { ButtonLink } from "@/components/ui/Button";
import { formatDate } from "@/lib/format";

/** Paystack sends the customer back here with ?reference=. The worker confirms the payment with Paystack. */
export function BillingReturnPage() {
  const [params] = useSearchParams();
  const reference = params.get("reference") ?? params.get("trxref") ?? "";
  const qc = useQueryClient();
  const started = useRef(Date.now());
  const asked = useRef(false);

  useEffect(() => {
    if (reference && !asked.current) {
      asked.current = true;
      billingApi.check(reference).catch(() => undefined);
    }
  }, [reference]);

  const payment = useQuery({
    queryKey: ["payment", reference], queryFn: () => billingApi.payment(reference), enabled: !!reference,
    refetchInterval: (q) => (q.state.data?.status === "pending" && Date.now() - started.current < 3 * 60_000 ? 2500 : false),
  });

  const status = payment.data?.status;
  useEffect(() => {
    if (status && status !== "pending") {
      qc.invalidateQueries({ queryKey: ["billing"] });
      qc.invalidateQueries({ queryKey: ["usage"] });
    }
  }, [status, qc]);

  if (!reference) return <InlineAlert>No payment reference in the link.</InlineAlert>;
  if (payment.isError) return <InlineAlert>{errorMessage(payment.error)}</InlineAlert>;
  const p = payment.data;

  return (
    <section className="card mx-auto flex w-full max-w-[560px] flex-col items-center gap-4 py-10 text-center">
      {!p || p.status === "pending" ? (
        <>
          <span className="h-10 w-10 animate-spin rounded-full border-4 border-primary-soft border-t-primary" aria-hidden />
          <h1 className="m-0 text-[22px] font-extrabold">Confirming your payment…</h1>
          <p className="m-0 max-w-[420px] text-[15px] text-muted">
            This usually takes a few seconds. Paying with M-Pesa or Airtel Money? Enter your PIN on your phone when asked.
          </p>
          {Date.now() - started.current > 2 * 60_000 && (
            <p className="m-0 text-sm text-muted">Still waiting. You can leave this page: we will email you the receipt once it goes through.</p>
          )}
        </>
      ) : p.status === "success" ? (
        <>
          <div className="grid h-14 w-14 place-items-center rounded-full bg-ok-soft text-[28px] text-ok" aria-hidden>✓</div>
          <h1 className="m-0 text-[24px] font-extrabold">Payment received</h1>
          {p.kind === "api_emails" ? (
            <>
              <p className="m-0 text-[15px] text-muted">
                {formatKes(p.amount_cents, p.currency)} for <b className="text-text">{(p.api_emails ?? 0).toLocaleString()} Email API emails</b>.
                They're in your balance now and never expire. A receipt is on its way to your email.
              </p>
              <ButtonLink to="/email-api">Back to Email API</ButtonLink>
            </>
          ) : (
            <>
              <p className="m-0 text-[15px] text-muted">
                {formatKes(p.amount_cents, p.currency)} for {p.plan_name}. Your plan runs until <b className="text-text">{formatDate(p.period_end)}</b>.
                A receipt is on its way to your email.
              </p>
              <ButtonLink to="/">Go to the dashboard</ButtonLink>
            </>
          )}
        </>
      ) : (
        <>
          <h1 className="m-0 text-[22px] font-extrabold">{p.status === "abandoned" ? "Payment cancelled" : "Payment did not go through"}</h1>
          <p className="m-0 text-[15px] text-muted">{p.error ?? "Nothing was charged."} You can try again.</p>
          <ButtonLink to={p.kind === "api_emails" ? "/email-api" : "/billing"}>{p.kind === "api_emails" ? "Back to Email API" : "Back to billing"}</ButtonLink>
        </>
      )}
    </section>
  );
}
