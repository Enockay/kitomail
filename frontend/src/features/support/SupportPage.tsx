import { Link } from "react-router-dom";
import { SUPPORT_EMAIL } from "@/api/support";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { CopyButton } from "@/components/ui/CopyField";
import { Icon } from "@/components/ui/Icon";
import { useMe } from "@/routes/guards";
import { useAuth } from "@/store/auth";
import { useSupport } from "./SupportWidget";

function Option({ icon, title, body, action }: { icon: "book" | "chat" | "idea" | "mail" | "code"; title: string; body: string; action: React.ReactNode }) {
  return (
    <div className="card flex flex-col gap-3">
      <span className="grid h-11 w-11 place-items-center rounded-xl bg-primary-soft text-primary-ink"><Icon name={icon} size={21} /></span>
      <div>
        <div className="text-[16.5px] font-bold">{title}</div>
        <p className="mb-0 mt-1 text-[14.5px] text-muted">{body}</p>
      </div>
      <div className="mt-auto">{action}</div>
    </div>
  );
}

export function SupportPage() {
  const openSupport = useSupport();
  const me = useMe().data;
  const accountId = useAuth((s) => s.accountId);
  const account = me?.accounts.find((x) => x.id === accountId) ?? me?.accounts[0];
  return (
    <>
      <PageHeader title="Support" subtitle="Every way to get help with KitoMail." />
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        <Option icon="book" title="Find answers" body="Quick answers about domains, mailboxes, phones, billing and the Email API."
          action={<Link to="/help" className="font-semibold">Browse answers →</Link>} />
        <Option icon="chat" title="Send us a message" body="Tell us what's happening. We reply by email and you get a reference to quote."
          action={<Button onClick={() => openSupport("question")}>Contact us</Button>} />
        <Option icon="mail" title="Email us" body={`Write to ${SUPPORT_EMAIL} from the address you sign in with, so we can find your account.`}
          action={<a className="font-semibold" href={`mailto:${SUPPORT_EMAIL}`}>{SUPPORT_EMAIL}</a>} />
        <Option icon="idea" title="Suggest an improvement" body="Missing something? Tell us what would make KitoMail better for your business."
          action={<Button variant="secondary" onClick={() => openSupport("idea")}>Share an idea</Button>} />
        <Option icon="code" title="Email API docs" body="Every endpoint, with examples in cURL, Node.js, Python and PHP."
          action={<a className="font-semibold" href="https://kitomailer.com/docs" target="_blank" rel="noreferrer">Open the docs →</a>} />
      </div>
      {account && me && (
        <Card title="When you contact us" subtitle="Messages from the Contact us form include these already. If you email us, add them so we can help faster.">
          <dl className="m-0 text-[14.5px]">
            {[["Account", account.name], ["Account ID", account.id], ["Signed in as", me.email]].map(([k, v]) => (
              <div key={k} className="flex flex-wrap items-center gap-x-3 gap-y-1 border-t border-border py-2.5 first:border-t-0">
                <dt className="w-[120px] flex-none text-muted">{k}</dt>
                <dd className="m-0 min-w-0 break-all font-mono text-[13.5px]">{v}</dd>
                {k === "Account ID" && <CopyButton value={v} label="Copy account ID" />}
              </div>
            ))}
          </dl>
        </Card>
      )}
    </>
  );
}
