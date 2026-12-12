export function timeAgo(iso: string | null | undefined): string {
  if (!iso) return "Never";
  const d = new Date(iso);
  const s = (Date.now() - d.getTime()) / 1000;
  if (s < 60) return "Just now";
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  if (s < 172800) return "Yesterday";
  if (s < 7 * 86400) return `${Math.floor(s / 86400)} days ago`;
  return d.toLocaleDateString(undefined, { day: "numeric", month: "short" });
}

export function formatDate(iso: string | null | undefined): string {
  return iso ? new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" }) : "";
}

export function greeting(now = new Date()): string {
  const h = now.getHours();
  return h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening";
}

/** Plain sentences for audit actions shown in Recent activity. */
export function describeAction(action: string, meta: Record<string, unknown>): string {
  const what = (meta.address ?? meta.name ?? "") as string;
  const map: Record<string, string> = {
    "user.register": "Account created",
    "user.login": "Signed in",
    "user.email_verified": "Email address confirmed",
    "user.password_reset": "Your password was reset",
    "domain.create": `Domain ${what} added`,
    "dns.plan_approve": "DNS plan approved",
    "dns_connection.create": "DNS connection added",
    "dns_connection.delete": "DNS connection removed",
    "mailbox.create": `Mailbox ${what} created`,
    "mailbox.password_reset": "Mailbox password changed",
    "mailbox.update": "Mailbox settings changed",
    "mailbox.delete": `Mailbox ${what} deleted`,
    "mailbox.restore": "Mailbox restored",
    "mailbox.read_email": `Read an email in ${what}${meta.subject ? `: “${meta.subject}”` : ""}`,
    "mailbox.download_attachment": `Downloaded ${meta.filename ?? "an attachment"} from ${what}`,
    "setup_link.create": "Setup link created",
    "setup_link.revoke": "Setup link revoked",
  };
  return map[action] ?? action.replace(/[._]/g, " ");
}
