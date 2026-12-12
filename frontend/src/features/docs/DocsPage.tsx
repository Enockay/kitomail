import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { Logo } from "@/components/layout/AuthLayout";
import { ButtonLink } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { Code, CodeTabs, LangProvider } from "./Code";
import * as S from "./samples";

// kitomailer.com/docs: the Email API guide. Pre-rendered at build time (src/prerender.tsx), so it reads without
// JavaScript and search engines see all of it. Keep it in step with the API's own description in
// backend/app/modules/transactional/public_api.py.

export const TOC = [
  { id: "quick-start", label: "Quick start" },
  { id: "authentication", label: "Authentication" },
  { id: "allowed-ips", label: "Allowed IP addresses" },
  { id: "sending-domains", label: "Sending domains" },
  { id: "send", label: "Send an email" },
  { id: "attachments", label: "Attachments" },
  { id: "templates", label: "Templates" },
  { id: "scheduling", label: "Scheduled sending" },
  { id: "tracking", label: "Delivery tracking" },
  { id: "webhooks", label: "Webhooks" },
  { id: "suppressions", label: "Suppression list" },
  { id: "idempotency", label: "Retries and idempotency" },
  { id: "limits", label: "Limits" },
  { id: "errors", label: "Errors" },
  { id: "reference", label: "Endpoints" },
  { id: "acceptable-use", label: "Acceptable use" },
];

const FIELDS: [string, string, string][] = [
  ["from", "string, required", 'Sender on one of your verified domains: "orders@acme.co.ke" or "Acme Orders <orders@acme.co.ke>".'],
  ["to", "string or list, required", "One address or a list. Up to 50 recipients across to, cc and bcc."],
  ["cc, bcc", "string or list", "Copies, counted in the same 50."],
  ["subject", "string", "Up to 998 characters. Required unless you send with a template."],
  ["html", "string", "HTML body. Send html, text or both."],
  ["text", "string", "Plain-text body. Recommended alongside html: some people read mail as text, and spam filters like it."],
  ["reply_to", "string", "Where replies go, if not the sender."],
  ["headers", "object", 'Extra headers, such as {"X-Order-Id": "1042"}. Headers that have a field of their own (From, To, Subject, ...) cannot be set here.'],
  ["attachments", "list", "Up to 10 files: {filename, content (base64), content_type}. 10 MB in total with the body."],
  ["tags", "list of strings", 'Up to 10 labels, such as ["password-reset"], to find emails in your logs and webhooks.'],
  ["template", "string", "Name of one of your templates. Its subject and bodies are used, so leave subject, html and text out."],
  ["variables", "object", 'Values for the template\'s placeholders, such as {"first_name": "Jane", "order_id": 1042}. Up to 100.'],
  ["send_at", "string", "When to send, up to 72 hours ahead: ISO 8601 with a time zone, such as 2026-12-18T08:00:00+03:00."],
];

const EVENTS: [string, string][] = [
  ["delivered", "The recipient's mail server accepted the email."],
  ["bounced", "The recipient's mail server refused it. status_code and detail carry its reason; a permanent bounce (such as 5.1.1, no such mailbox) adds the address to your suppression list."],
  ["deferred", "The recipient's server asked us to try again later. We keep trying for up to five days; this is followed by delivered or bounced."],
  ["complained", "The recipient marked the email as spam. The address is added to your suppression list."],
  ["suppressed", "Left out when you sent, because the address was already on your suppression list."],
];

const WEBHOOK_EVENTS: [string, string][] = [
  ["email.sent", "Our mail server has the email and is delivering it."],
  ["email.delivered", "A recipient's server accepted it. One event per recipient."],
  ["email.bounced", "A recipient's server refused it. One event per recipient, with status_code and detail."],
  ["email.complained", "A recipient reported it as spam."],
  ["email.failed", "The email could not be sent at all; data.error says why."],
];

const ERRORS: [string, string, string][] = [
  ["400", "bad_request", "Something in the request is wrong, such as an invalid address or attachment. The message says what."],
  ["401", "unauthorized", "The API key is missing, wrong or revoked."],
  ["403", "ip_not_allowed", "The request came from an address the key does not allow. details.ip is the address we saw."],
  ["403", "sender_not_allowed", "The from domain is not yours, not verified yet, or not the one this key is limited to."],
  ["403", "sending_paused", "API sending is paused for this account after too many bounces or spam reports."],
  ["403", "forbidden", "The account cannot send right now, for example because its plan has ended."],
  ["404", "not_found", "No such email or suppressed address in your account."],
  ["400", "invalid_json", "The body is not valid JSON. The message gives the line and column and how to fix it; details.near shows that line."],
  ["422", "validation_error", "A field is missing or has the wrong type. details lists each field."],
  ["422", "all_recipients_suppressed", "Every recipient is on your suppression list, so nothing was sent."],
  ["422", "template_variables_missing", "The template needs variables you did not send. details.missing lists them."],
  ["409", "conflict", "A template name that is taken, or canceling an email that is no longer scheduled."],
  ["402", "email_limit_reached", "This month's included emails and your bought emails are used up. Buy more in the dashboard; details.resets_at says when the included ones start again."],
  ["429", "rate_limited", "More than 10 requests in a second with one key. Wait a moment and retry."],
  ["5xx", "", "Our side. Retry after a short wait with the same Idempotency-Key."],
];

const ENDPOINTS: [string, string, string][] = [
  ["POST", "/emails", "Send an email"],
  ["GET", "/emails/{id}", "Get an email, with what happened to each recipient"],
  ["GET", "/emails", "List emails, newest first: ?status=, ?q=, ?limit= (up to 100), ?offset="],
  ["POST", "/emails/{id}/cancel", "Cancel a scheduled email"],
  ["GET", "/templates", "List your templates"],
  ["GET", "/templates/{name}", "Get a template, with the variables it uses"],
  ["POST", "/templates", "Create a template"],
  ["PATCH", "/templates/{name}", "Change a template: send only the fields to change"],
  ["DELETE", "/templates/{name}", "Delete a template"],
  ["GET", "/suppressions", "List suppressed addresses: ?reason=, ?q=, ?limit=, ?offset="],
  ["POST", "/suppressions", "Suppress an address"],
  ["DELETE", "/suppressions/{email}", "Remove a suppressed address"],
  ["GET", "/domains", "Your sending domains and whether each can send"],
  ["GET", "/usage", "This month's count, included and bought emails left, and the price of more"],
  ["GET", "/ip", "The IP address your request came from (no key needed)"],
];

function C({ children }: { children: ReactNode }) {
  return <code className="break-words rounded-md bg-[#EEF1FB] px-1.5 py-0.5 font-mono text-[0.86em] text-[#28346B] [overflow-wrap:anywhere]">{children}</code>;
}

function Section({ id, title, children }: { id: string; title: string; children: ReactNode }) {
  return (
    <section id={id} className="scroll-mt-24 border-t border-border pt-10 first:border-t-0 first:pt-0">
      <h2 className="m-0 text-[26px] font-extrabold tracking-[-0.025em] text-text">
        <a href={`#${id}`} className="text-inherit no-underline hover:underline hover:decoration-border-strong">{title}</a>
      </h2>
      <div className="mt-4 flex flex-col gap-4 text-[16px] leading-[1.7] text-[#374151]">{children}</div>
    </section>
  );
}

function H3({ children }: { children: ReactNode }) {
  return <h3 className="m-0 mt-3 text-[18px] font-extrabold text-text">{children}</h3>;
}

function Table({ head, rows, mono = [0] }: { head: string[]; rows: (string | ReactNode)[][]; mono?: number[] }) {
  return (
    <div className="overflow-x-auto rounded-xl border border-border">
      <table className="w-full border-collapse text-left text-[14.5px]">
        <thead className="bg-[#F6F7FB]">
          <tr>{head.map((h) => <th key={h} className="whitespace-nowrap px-4 py-2.5 text-[13px] font-bold text-muted">{h}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i} className="border-t border-border align-top">
              {r.map((cell, j) => (
                <td key={j} className={`px-4 py-3 ${mono.includes(j) ? "whitespace-nowrap font-mono text-[13px] font-semibold text-[#28346B]" : "leading-relaxed text-[#374151]"}`}>{cell}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Note({ children }: { children: ReactNode }) {
  return (
    <div className="flex gap-3 rounded-xl border border-[#D9E0FB] bg-[#F4F6FE] p-4 text-[15px] leading-relaxed text-[#28346B]">
      <Icon name="shield" size={20} className="mt-0.5 flex-none text-primary" />
      <div>{children}</div>
    </div>
  );
}

function Header() {
  const [open, setOpen] = useState(false);
  return (
    <header className="sticky top-0 z-30 border-b border-white/10 bg-[#0E1A2B]/95 backdrop-blur-md">
      <div className="mx-auto flex h-16 w-full max-w-[1280px] items-center justify-between px-5 sm:px-8">
        <div className="flex items-center gap-4">
          <Logo />
          <span className="hidden rounded-md bg-white/10 px-2 py-1 text-[12px] font-bold uppercase tracking-[.08em] text-white sm:inline">Docs</span>
        </div>
        <nav className="hidden items-center gap-6 md:flex">
          <Link to="/" className="text-[14.5px] font-semibold text-navy-text no-underline hover:text-white">Home</Link>
          <a href={`${S.BASE}/openapi.json`} className="text-[14.5px] font-semibold text-navy-text no-underline hover:text-white">OpenAPI spec</a>
          <Link to="/login" className="text-[14.5px] font-semibold text-navy-text no-underline hover:text-white">Sign in</Link>
          <ButtonLink to="/register" className="!min-h-[40px]">Start free</ButtonLink>
        </nav>
        <button className="grid h-10 w-10 place-items-center rounded-lg text-white md:hidden" aria-label="Menu"
          aria-expanded={open} onClick={() => setOpen(!open)}>
          <Icon name="menu" />
        </button>
      </div>
      {open && (
        <div className="border-t border-white/10 bg-navy px-5 pb-5 md:hidden">
          {TOC.map((t) => (
            <a key={t.id} href={`#${t.id}`} onClick={() => setOpen(false)}
              className="block border-b border-white/10 py-2.5 text-[15px] font-semibold text-white no-underline">{t.label}</a>
          ))}
          <div className="mt-4 grid grid-cols-2 gap-3">
            <ButtonLink to="/login" variant="secondary">Sign in</ButtonLink>
            <ButtonLink to="/register">Start free</ButtonLink>
          </div>
        </div>
      )}
    </header>
  );
}

function Intro() {
  return (
    <div className="relative overflow-hidden bg-navy">
      <div aria-hidden className="pointer-events-none absolute left-1/3 top-[-260px] h-[480px] w-[900px] rounded-full bg-primary/40 blur-[120px]" />
      <div className="relative mx-auto w-full max-w-[1280px] px-5 py-14 sm:px-8 md:py-20">
        <nav aria-label="Breadcrumb" className="text-[13.5px] text-navy-muted">
          <Link to="/" className="text-navy-muted no-underline hover:text-white">KitoMail</Link>
          <span className="mx-2">/</span><span className="text-navy-text">Email API docs</span>
        </nav>
        <h1 className="mt-4 max-w-[820px] text-[36px] font-extrabold leading-[1.08] tracking-[-0.035em] text-white sm:text-[50px]">
          Email API documentation
        </h1>
        <p className="mt-5 max-w-[680px] text-[17.5px] leading-relaxed text-navy-text">
          Send order confirmations, receipts, one-time codes and password resets from your own domain with one HTTPS
          request. Signed with DKIM, tracked to the inbox, with 1,000 free emails a month on the trial and more on every plan.
        </p>
        <div className="mt-7 flex flex-wrap gap-2">
          {["REST + JSON", "cURL, Node.js, Python, PHP", "Templates", "Scheduled sending", "Delivery webhooks", "Base URL: api.kitomailer.com/v1"].map((t) => (
            <span key={t} className="rounded-full border border-white/15 bg-white/[.06] px-3 py-1 text-[13px] font-semibold text-navy-text">{t}</span>
          ))}
        </div>
      </div>
    </div>
  );
}

function Sidebar() {
  return (
    <aside className="hidden lg:block">
      <nav aria-label="On this page" className="sticky top-24 max-h-[calc(100vh-7rem)] overflow-y-auto pb-8">
        <div className="text-[12px] font-bold uppercase tracking-[.1em] text-muted">On this page</div>
        <ul className="mt-3 flex list-none flex-col gap-0.5 p-0">
          {TOC.map((t) => (
            <li key={t.id}>
              <a href={`#${t.id}`} className="block rounded-md px-2.5 py-1.5 text-[14px] font-semibold text-[#4B5563] no-underline hover:bg-[#F1F3FA] hover:text-text">{t.label}</a>
            </li>
          ))}
        </ul>
        <div className="mt-6 rounded-xl border border-border bg-[#F6F7FB] p-4">
          <div className="text-[14px] font-extrabold text-text">Need an API key?</div>
          <p className="mt-1 text-[13.5px] leading-relaxed text-muted">Start the free trial, add your domain and create a key under Email API.</p>
          <ButtonLink to="/register" className="mt-3 w-full !min-h-[38px]">Start free</ButtonLink>
        </div>
      </nav>
    </aside>
  );
}

function Content() {
  return (
    <div className="flex min-w-0 flex-col gap-12">
      <Section id="quick-start" title="Quick start">
        <p>Three steps from nothing to your first email:</p>
        <ol className="m-0 flex list-none flex-col gap-3 p-0">
          {[
            <>Add your domain in the <Link to="/register">KitoMail dashboard</Link> and finish its DNS setup. SPF and DKIM are added as part of it.</>,
            <>Under <strong>Email API</strong>, create a key. Give it the IP address of the server that will call the API, and copy the key: it is shown once.</>,
            <>Send a <C>POST</C> to <C>/v1/emails</C> from that server, as below. You get the email's id back at once, and the email is on its way within seconds.</>,
          ].map((step, i) => (
            <li key={i} className="flex gap-3">
              <span className="grid h-7 w-7 flex-none place-items-center rounded-full bg-primary text-[13px] font-bold text-white">{i + 1}</span>
              <span className="pt-0.5">{step}</span>
            </li>
          ))}
        </ol>
        <CodeTabs samples={S.SEND} title="Send an email" />
      </Section>

      <Section id="authentication" title="Authentication">
        <p>Send your API key in the <C>Authorization</C> header of every request:</p>
        <Code title="Header">{"Authorization: Bearer km_live_xxxxxxxxxxxxxxxxxxxxxxxx"}</Code>
        <p>
          Keys start with <C>km_live_</C>. Keep them on your server, in an environment variable or secret store, never
          in a browser, a mobile app or a public repository. A key can be limited to one of your domains, and revoked
          at any time from the dashboard.
        </p>
        <Note>
          Creating a key, or changing which addresses may use it, asks for your account password, and the account owner
          gets an email each time. If you did not make the change, revoke the key straight away.
        </Note>
      </Section>

      <Section id="allowed-ips" title="Allowed IP addresses">
        <p>
          Every key lists the IP addresses, or ranges such as <C>203.0.113.0/24</C>, allowed to use it. A request from
          anywhere else is refused with <C>403 ip_not_allowed</C>, so a key that leaks is useless to whoever finds it.
          A key can hold up to 20 entries, IPv4 or IPv6.
        </p>
        <p>To see the address your server calls from, run this on that server. It needs no key:</p>
        <CodeTabs samples={S.MY_IP} title="Your IP address" />
        <p>
          Then add the address to the key under <strong>Email API</strong> in the dashboard. Your server needs a fixed
          outgoing address; most VPS and cloud servers have one. Serverless platforms usually do not, unless you set up
          a static outbound IP with your provider.
        </p>
      </Section>

      <Section id="sending-domains" title="Sending domains">
        <p>
          The <C>from</C> address must be on a domain you added to KitoMail whose DNS setup is complete. Its SPF, DKIM
          and DMARC records are already in place, so every email is signed with your domain's own DKIM key and passes the
          checks Gmail, Outlook and Yahoo make. <C>GET /v1/domains</C> lists your domains and whether each can send.
        </p>
      </Section>

      <Section id="send" title="Send an email">
        <p><C>POST https://api.kitomailer.com/v1/emails</C> with a JSON body:</p>
        <Table head={["Field", "Type", "Description"]} rows={FIELDS} />
        <p>
          The answer comes at once with <C>202 Accepted</C>. We hand the email to our mail server in the background,
          usually within a second or two.
        </p>
        <Code title="Response">{S.ACCEPTED}</Code>
        <p>
          <C>suppressed</C> lists recipients left out because they are on your <a href="#suppressions">suppression list</a>.
          The email still goes to everyone else.
        </p>
      </Section>

      <Section id="attachments" title="Attachments">
        <p>
          Add files to <C>attachments</C> with their content base64 encoded. <C>content_type</C> is worked out from the
          file name when you leave it out. Up to 10 files, and 10 MB for the whole email.
        </p>
        <CodeTabs samples={S.ATTACH} title="Attach a PDF" />
      </Section>

      <Section id="templates" title="Templates">
        <p>
          Keep the wording of your emails out of your code. Write a template once, under <strong>Email API →
          Templates</strong> in the dashboard (with a live preview) or with <C>POST /v1/templates</C>, and put
          {" "}<C>{"{{ placeholders }}"}</C> where the details change:
        </p>
        <Code title="Template: order-confirmation">{S.TEMPLATE_BODY}</Code>
        <p>Then send it by name, with a value for each placeholder:</p>
        <CodeTabs samples={S.SEND_TEMPLATE} title="Send with a template" />
        <Table mono={[0]} head={["Placeholder", "When the value is missing or empty"]} rows={[
          ["{{ order_id }}", "Required: the email is refused with 422 template_variables_missing, listing what is missing."],
          ["{{ first_name | there }}", 'Optional: shows the fallback, here "there".'],
        ]} />
        <p>
          Values are HTML-escaped in the HTML body, so a customer called <C>{"<b>Jane</b>"}</C> cannot add markup to your
          email; the subject and text body use them as they are. Names are letters, digits and <C>_</C>. There are no
          loops or conditions: work those out in your app and send the result as a value. Changing a template
          changes the emails you send from then on, never ones already sent. Each email's log shows the template it
          used.
        </p>
      </Section>

      <Section id="scheduling" title="Scheduled sending">
        <p>
          Add <C>send_at</C> to send later: up to 72 hours ahead, as an ISO 8601 time with its time zone. The answer
          comes at once with status <C>scheduled</C>, and we send it at that time, to the minute. A time in the past, or
          less than a minute away, sends straight away.
        </p>
        <CodeTabs samples={S.SCHEDULE} title="Schedule and cancel" />
        <p>
          Until it goes you can cancel it with <C>POST /v1/emails/{"{id}"}/cancel</C> (or from its log in the
          dashboard); after that you get <C>409 conflict</C>. A scheduled email counts in the month it is due to go, and a
          canceled one does not count at all: any bought emails it used come back. If your account cannot send when the time
          comes, it fails and you get an <C>email.failed</C> webhook.
        </p>
      </Section>

      <Section id="tracking" title="Delivery tracking">
        <p>
          Every email goes out with a return address that brings the receiving server's answer back to us, so we know
          what happened to each recipient. Look an email up with <C>GET /v1/emails/{"{id}"}</C>:
        </p>
        <CodeTabs samples={S.GET_EMAIL} title="Get an email" />
        <Code title="Response">{S.EMAIL_DETAIL}</Code>
        <p>
          <C>status</C> is about our side: <C>scheduled</C> (waiting for its <C>send_at</C>), <C>queued</C> (accepted,
          waiting for our mail server), <C>sent</C> (our mail server has it and is delivering it), <C>failed</C> (it could
          not be sent; <C>error</C> says why) or <C>canceled</C>.
          What happened next, recipient by recipient, is in <C>events</C>:
        </p>
        <Table head={["Event", "Meaning"]} rows={EVENTS} />
        <p>
          <C>delivered</C>, <C>bounced</C> and <C>complained</C> count them per email. Rather than asking, you can have
          us tell you: see <a href="#webhooks">webhooks</a>.
        </p>
      </Section>

      <Section id="webhooks" title="Webhooks">
        <p>
          Add an HTTPS endpoint under <strong>Email API → Webhooks</strong> in the dashboard, pick the events you want,
          and we POST each one to it as JSON. You can have up to 5 endpoints, and send a test event from the dashboard.
        </p>
        <Table head={["Event", "Sent when"]} rows={WEBHOOK_EVENTS} />
        <Code title="Example request">{S.WEBHOOK_PAYLOAD}</Code>
        <H3>Check the signature</H3>
        <p>
          Anyone can POST to a public URL, so check that a request came from us before acting on it. The
          {" "}<C>KitoMail-Signature</C> header holds a Unix timestamp <C>t</C> and <C>v1</C>, the hex HMAC-SHA256 of
          {" "}<C>{"<t>.<raw request body>"}</C> made with your endpoint's signing secret (it starts with <C>whsec_</C>
          {" "}and is shown when you add the endpoint). Recompute it over the body exactly as received, compare in constant
          time, and refuse timestamps more than five minutes old.
        </p>
        <CodeTabs samples={S.VERIFY} title="Verify a webhook" />
        <H3>Retries</H3>
        <p>
          Answer with any <C>2xx</C> within 10 seconds, and do slow work afterwards. Anything else (or no answer) is
          retried with growing gaps for about 4 hours. The same event can arrive more than once, so use its <C>id</C>
          {" "}(also in the <C>KitoMail-Event-Id</C> header) to skip repeats. An endpoint that keeps failing is turned off,
          and you can turn it back on from the dashboard.
        </p>
      </Section>

      <Section id="suppressions" title="Suppression list">
        <p>
          Addresses that bounce permanently (the mailbox or domain does not exist) or report your email as spam are
          added to your suppression list, and later emails skip them. Mailing dead addresses again and again is what gets
          a domain's mail sent to spam, so this protects your domain's reputation. You can add addresses yourself too,
          for example when someone asks not to be emailed.
        </p>
        <CodeTabs samples={S.SUPPRESSIONS} title="Manage the list" />
        <p>
          If every recipient of an email is suppressed, it is refused with <C>422 all_recipients_suppressed</C>.
          Remove an address only once you know it works again.
        </p>
        <Note>
          If too much of an account's API email bounces (more than 10% over 7 days) or is reported as spam, API sending is
          paused with <C>403 sending_paused</C> and we get in touch. Your mailboxes keep working as normal.
        </Note>
      </Section>

      <Section id="idempotency" title="Retries and idempotency">
        <p>
          Networks fail. If a request times out you cannot tell whether the email was accepted, so send an
          {" "}<C>Idempotency-Key</C> header with a value unique to that email, such as your order id. A request repeated
          with the same key returns the email from the first request instead of sending it again.
        </p>
        <p>
          Retry on network errors, <C>429</C> and <C>5xx</C>, waiting a little longer each time. Do not retry
          {" "}<C>400</C>, <C>401</C>, <C>403</C> or <C>422</C> without changing something first.
        </p>
      </Section>

      <Section id="limits" title="Limits">
        <Table mono={[]} head={["Limit", "Value"]} rows={[
          ["Emails a month", "Included in your plan: 1,000 on the free trial, more on paid plans. Each recipient in to, cc and bcc counts once. Starts again on the 1st (UTC)."],
          ["More emails", "Buy them in the dashboard under Email API: US$1 for 1,000, paid by card. They never expire and are used once the month's included emails run out."],
          ["Request rate", "10 requests a second per key."],
          ["Recipients", "50 per email across to, cc and bcc."],
          ["Size", "10 MB per email with attachments; up to 10 attachments."],
          ["Tags", "Up to 10 per email."],
          ["Scheduling", "Up to 72 hours ahead."],
          ["Templates", "Up to 100 per account; up to 100 variables per email."],
          ["Webhooks", "Up to 5 endpoints per account."],
        ]} />
        <p><C>GET /v1/usage</C> returns this month's count, the emails your plan includes, bought emails left, when the included ones start again, and whether sending is paused.</p>
      </Section>

      <Section id="errors" title="Errors">
        <p>Every error has the same shape, with a stable <C>code</C> to act on and a <C>message</C> written for people:</p>
        <Code title="Error response">{S.ERROR_BODY}</Code>
        <Table head={["Status", "Code", "Meaning"]} mono={[0, 1]} rows={ERRORS} />
      </Section>

      <Section id="reference" title="Endpoints">
        <p>All paths are under <C>https://api.kitomailer.com/v1</C>. Every endpoint but <C>/ip</C> needs your API key.</p>
        <Table head={["Method", "Path", "What it does"]} mono={[0, 1]} rows={ENDPOINTS} />
        <p>
          The full machine-readable description, with every field and response, is at
          {" "}<a href={`${S.BASE}/openapi.json`}>api.kitomailer.com/v1/openapi.json</a> (OpenAPI 3). Import it into
          Postman or Insomnia, or generate a client from it.
        </p>
      </Section>

      <Section id="acceptable-use" title="Acceptable use">
        <p>
          The Email API is for transactional email: messages a person expects because of something they did, such as an
          order, a sign-up or a password reset. Newsletters, bought or scraped lists and unsolicited mail are not
          allowed, and accounts that send them are paused. For anything else, write to us from the dashboard.
        </p>
      </Section>
    </div>
  );
}

function Footer() {
  return (
    <footer className="bg-navy">
      <div className="mx-auto flex w-full max-w-[1280px] flex-col gap-3 px-5 py-8 text-[13.5px] text-navy-muted sm:flex-row sm:items-center sm:justify-between sm:px-8">
        <span>© {new Date().getFullYear()} Blackie Networks. Business email hosting in Kenya.</span>
        <span className="flex gap-5">
          <Link to="/" className="text-navy-text no-underline hover:text-white">Home</Link>
          <Link to="/register" className="text-navy-text no-underline hover:text-white">Start free trial</Link>
          <Link to="/login" className="text-navy-text no-underline hover:text-white">Sign in</Link>
        </span>
      </div>
    </footer>
  );
}

/** kitomailer.com/docs */
export function DocsPage() {
  return (
    <LangProvider>
      <div className="min-h-screen bg-white">
        <Header />
        <Intro />
        <main className="mx-auto grid w-full max-w-[1280px] gap-12 px-5 py-12 sm:px-8 md:py-16 lg:grid-cols-[230px_minmax(0,1fr)]">
          <Sidebar />
          <div className="min-w-0 max-w-[820px] [&_a:not([class])]:font-semibold [&_a:not([class])]:text-primary">
            <Content />
          </div>
        </main>
        <Footer />
      </div>
    </LangProvider>
  );
}
