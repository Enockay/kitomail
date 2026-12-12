import { useMemo, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Icon } from "@/components/ui/Icon";
import { useSupport } from "./SupportWidget";

type Article = { topic: string; q: string; a: ReactNode; text: string };

const a = (topic: string, q: string, text: string, a?: ReactNode): Article => ({ topic, q, text, a: a ?? <p className="m-0">{text}</p> });

export const ARTICLES: Article[] = [
  a("Getting started", "How do I set up business email on my domain?",
    "Add your domain under Domains. KitoMail shows the DNS records your domain needs (MX for receiving, SPF, DKIM and DMARC so your mail is trusted) and checks them for you. If your DNS is with a provider we can connect to, we add the records for you after you approve them. Once the domain is active, create mailboxes for your team."),
  a("Getting started", "How long does it take for my domain to start working?",
    "Usually a few minutes after the records are in place, but DNS changes can take up to 24 to 48 hours to reach everyone. The domain page checks again on its own and shows which records are still missing."),
  a("Domains and DNS", "My domain is stuck on verifying or a record shows as missing",
    "Open the domain under Domains and compare each record with what your DNS provider shows. The most common causes are a typo, the record added on the wrong name (for example mail.yourdomain.com instead of yourdomain.com), an old MX record from a previous email provider still there, or the change not having spread yet. Fix it at your provider, then press Check again."),
  a("Domains and DNS", "Will moving to KitoMail interrupt my email?",
    "Mail switches to KitoMail when you change your MX records. Create the mailboxes first, then change MX, so nothing arrives at an address that does not exist yet. Old mail stays with your previous provider until you move it."),
  a("Mailboxes and phones", "How do I read my email?",
    "Sign in to webmail at mail.kitomailer.com with your full email address and its password, or add the mailbox to your phone or computer. On the mailbox's page, make a setup link: open it on the phone, or scan its code, and the account is added for you."),
  a("Mailboxes and phones", "I forgot a mailbox password",
    "An owner or admin can set a new one on the mailbox's page under Mailboxes. Then update the password on every phone and computer that uses the mailbox."),
  a("Mailboxes and phones", "Why can a mailbox not send right now?",
    "Each mailbox can send a set number of emails a day on your plan, and sending pauses if a mailbox sends something that looks like spam or many messages bounce. The mailbox page says why. If your plan has ended, mailboxes keep receiving mail but cannot send until you renew."),
  a("Aliases", "What is an alias?",
    "An extra address, like info@ or sales@, that delivers to one or more mailboxes or other addresses. It costs no mailbox. Create them under Aliases."),
  a("Billing and payments", "How do I pay?",
    "Under Billing choose a plan and the number of months, then pay with M-Pesa, Airtel Money or a Visa or Mastercard card through Paystack. Paying early adds the months after your current end date, so you lose no days. A receipt is emailed to you."),
  a("Billing and payments", "What happens when my trial or plan ends?",
    "Your mailboxes keep receiving mail and nothing is deleted, but they stop sending until you renew. Renew on the Billing page at any time."),
  a("Billing and payments", "I paid but my plan has not updated",
    "Mobile money can take a minute to confirm. Open Billing: the payment shows as pending until Paystack confirms it. If it still has not gone through after 15 minutes, contact us with the Paystack reference (it starts with km_) and we will check it."),
  a("Email API", "How do I send email from my app or website?",
    "Under Email API, create a key and allow your server's IP address, then send with one HTTPS request. The API docs at kitomailer.com/docs have examples in cURL, Node.js, Python and PHP.",
    <p className="m-0">Under <Link to="/email-api">Email API</Link>, create a key and allow your server's IP address, then send with one HTTPS request. The <a href="https://kitomailer.com/docs" target="_blank" rel="noreferrer">API docs</a> have examples in cURL, Node.js, Python and PHP.</p>),
  a("Email API", "How many emails can I send through the API?",
    "Every plan includes emails each month (1,000 on the free trial), counted per recipient and starting again on the 1st. When they run out, buy more under Email API: US$1 buys 1,000 emails, paid by card, and bought emails never expire."),
  a("Email API", "My API request is refused",
    "The error message says why. The usual reasons: the key is wrong or revoked (401), the request came from an IP address the key does not allow (403), the from address is not on one of your active domains, or this month's emails are used up (402). The Sent emails tab shows what happened to each email."),
  a("My account", "How do I change my name, email or password?",
    "Sign out and use Forgot password on the sign-in page to set a new password. To change the email you sign in with, or anything else about your account, contact us and we will help."),
];

export function HelpPage() {
  const openSupport = useSupport();
  const [q, setQ] = useState("");
  const [openKey, setOpenKey] = useState<string | null>(null);
  const shown = useMemo(() => {
    const words = q.toLowerCase().split(/\s+/).filter(Boolean);
    return ARTICLES.filter((x) => words.every((w) => `${x.topic} ${x.q} ${x.text}`.toLowerCase().includes(w)));
  }, [q]);
  const topics = [...new Set(shown.map((x) => x.topic))];
  return (
    <>
      <PageHeader title="Find answers" subtitle="Quick answers to the questions we hear most." />
      <div className="relative max-w-[560px]">
        <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted"><Icon name="search" size={18} /></span>
        <input type="search" value={q} onChange={(e) => setQ(e.target.value)} autoFocus className="input w-full pl-10"
          placeholder="Search, e.g. DNS, password, M-Pesa, API" aria-label="Search help" />
      </div>
      {shown.length === 0 ? (
        <Card>
          <p className="mt-0 text-[15px]">Nothing matches “{q}”.</p>
          <Button onClick={() => openSupport("question")}>Ask us instead</Button>
        </Card>
      ) : topics.map((t) => (
        <Card key={t} title={t}>
          <ul className="m-0 list-none divide-y divide-border p-0">
            {shown.filter((x) => x.topic === t).map((x) => {
              const open = openKey === x.q || q.trim().length > 0 && shown.length <= 3;
              return (
                <li key={x.q}>
                  <button type="button" aria-expanded={open} onClick={() => setOpenKey(openKey === x.q ? null : x.q)}
                    className="flex w-full items-center justify-between gap-3 py-3.5 text-left text-[15.5px] font-bold text-text">
                    {x.q}
                    <span className={`flex-none text-muted transition ${open ? "rotate-45" : ""}`}><Icon name="plus" size={18} /></span>
                  </button>
                  {open && <div className="pb-4 text-[15px] leading-relaxed text-muted">{x.a}</div>}
                </li>
              );
            })}
          </ul>
        </Card>
      ))}
      <Card>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="text-[16px] font-bold">Still stuck?</div>
            <div className="text-[14.5px] text-muted">Send us a message and we'll reply by email.</div>
          </div>
          <Button onClick={() => openSupport("question")}>Contact us</Button>
        </div>
      </Card>
    </>
  );
}
