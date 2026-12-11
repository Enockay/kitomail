// Code shown on kitomailer.com/docs. Each one is meant to run as written once the API key (and, for webhooks, the
// signing secret) is in the environment.

export const BASE = "https://api.kitomailer.com/v1";

export const MY_IP = {
  curl: `curl ${BASE}/ip
# {"ip": "203.0.113.7"}`,
};

export const SEND = {
  curl: `curl ${BASE}/emails \\
  -H "Authorization: Bearer $KITOMAIL_API_KEY" \\
  -H "Content-Type: application/json" \\
  -H "Idempotency-Key: order-1042" \\
  -d '{
    "from": "Acme Orders <orders@acme.co.ke>",
    "to": ["jane@example.com"],
    "subject": "Your order #1042 is confirmed",
    "html": "<p>Hi Jane, thank you for your order.</p>",
    "text": "Hi Jane, thank you for your order.",
    "tags": ["order-confirmation"]
  }'`,
  node: `// Node.js 18 or newer: fetch is built in
const res = await fetch("${BASE}/emails", {
  method: "POST",
  headers: {
    Authorization: \`Bearer \${process.env.KITOMAIL_API_KEY}\`,
    "Content-Type": "application/json",
    "Idempotency-Key": "order-1042",
  },
  body: JSON.stringify({
    from: "Acme Orders <orders@acme.co.ke>",
    to: ["jane@example.com"],
    subject: "Your order #1042 is confirmed",
    html: "<p>Hi Jane, thank you for your order.</p>",
    text: "Hi Jane, thank you for your order.",
    tags: ["order-confirmation"],
  }),
});
const body = await res.json();
if (!res.ok) throw new Error(\`\${body.code}: \${body.message}\`);
console.log(body.id); // keep it to look the email up later`,
  python: `# pip install requests
import os
import requests

r = requests.post(
    "${BASE}/emails",
    headers={
        "Authorization": f"Bearer {os.environ['KITOMAIL_API_KEY']}",
        "Idempotency-Key": "order-1042",
    },
    json={
        "from": "Acme Orders <orders@acme.co.ke>",
        "to": ["jane@example.com"],
        "subject": "Your order #1042 is confirmed",
        "html": "<p>Hi Jane, thank you for your order.</p>",
        "text": "Hi Jane, thank you for your order.",
        "tags": ["order-confirmation"],
    },
    timeout=15,
)
body = r.json()
if not r.ok:
    raise RuntimeError(f"{body['code']}: {body['message']}")
print(body["id"])  # keep it to look the email up later`,
  php: `<?php
$ch = curl_init("${BASE}/emails");
curl_setopt_array($ch, [
    CURLOPT_POST => true,
    CURLOPT_RETURNTRANSFER => true,
    CURLOPT_TIMEOUT => 15,
    CURLOPT_HTTPHEADER => [
        "Authorization: Bearer " . getenv("KITOMAIL_API_KEY"),
        "Content-Type: application/json",
        "Idempotency-Key: order-1042",
    ],
    CURLOPT_POSTFIELDS => json_encode([
        "from" => "Acme Orders <orders@acme.co.ke>",
        "to" => ["jane@example.com"],
        "subject" => "Your order #1042 is confirmed",
        "html" => "<p>Hi Jane, thank you for your order.</p>",
        "text" => "Hi Jane, thank you for your order.",
        "tags" => ["order-confirmation"],
    ]),
]);
$body = json_decode(curl_exec($ch), true);
$status = curl_getinfo($ch, CURLINFO_HTTP_CODE);
curl_close($ch);

if ($status !== 202) {
    throw new RuntimeException($body["code"] . ": " . $body["message"]);
}
echo $body["id"]; // keep it to look the email up later`,
};

export const ACCEPTED = `HTTP/1.1 202 Accepted

{
  "id": "0193b2a4-7c1e-7d4a-9f3e-2b8c1d0e5f6a",
  "status": "queued",
  "scheduled_at": null,
  "suppressed": []
}`;

export const ATTACH = {
  curl: `# base64 -w0 on Linux; on macOS use: base64 -i invoice-1042.pdf
PDF=$(base64 -w0 invoice-1042.pdf)

curl ${BASE}/emails \\
  -H "Authorization: Bearer $KITOMAIL_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{
    "from": "Acme Billing <billing@acme.co.ke>",
    "to": "jane@example.com",
    "subject": "Invoice 1042",
    "text": "Your invoice is attached.",
    "attachments": [
      {"filename": "invoice-1042.pdf", "content": "'"$PDF"'"}
    ]
  }'`,
  node: `import { readFile } from "node:fs/promises";

const pdf = await readFile("invoice-1042.pdf");
const email = {
  from: "Acme Billing <billing@acme.co.ke>",
  to: "jane@example.com",
  subject: "Invoice 1042",
  text: "Your invoice is attached.",
  attachments: [
    { filename: "invoice-1042.pdf", content: pdf.toString("base64") },
  ],
};
// POST it to ${BASE}/emails as in the example above`,
  python: `import base64

with open("invoice-1042.pdf", "rb") as f:
    pdf = base64.b64encode(f.read()).decode()

email = {
    "from": "Acme Billing <billing@acme.co.ke>",
    "to": "jane@example.com",
    "subject": "Invoice 1042",
    "text": "Your invoice is attached.",
    "attachments": [
        {"filename": "invoice-1042.pdf", "content": pdf},
    ],
}
# POST it to ${BASE}/emails as in the example above`,
  php: `<?php
$email = [
    "from" => "Acme Billing <billing@acme.co.ke>",
    "to" => "jane@example.com",
    "subject" => "Invoice 1042",
    "text" => "Your invoice is attached.",
    "attachments" => [
        [
            "filename" => "invoice-1042.pdf",
            "content" => base64_encode(file_get_contents("invoice-1042.pdf")),
        ],
    ],
];
// POST json_encode($email) to ${BASE}/emails as in the example above`,
};

export const GET_EMAIL = {
  curl: `curl ${BASE}/emails/0193b2a4-7c1e-7d4a-9f3e-2b8c1d0e5f6a \\
  -H "Authorization: Bearer $KITOMAIL_API_KEY"`,
  node: `const id = "0193b2a4-7c1e-7d4a-9f3e-2b8c1d0e5f6a";
const res = await fetch(\`${BASE}/emails/\${id}\`, {
  headers: { Authorization: \`Bearer \${process.env.KITOMAIL_API_KEY}\` },
});
const email = await res.json();
for (const e of email.events) console.log(e.recipient, e.type, e.status_code ?? "");`,
  python: `email_id = "0193b2a4-7c1e-7d4a-9f3e-2b8c1d0e5f6a"
r = requests.get(
    f"${BASE}/emails/{email_id}",
    headers={"Authorization": f"Bearer {os.environ['KITOMAIL_API_KEY']}"},
    timeout=15,
)
for e in r.json()["events"]:
    print(e["recipient"], e["type"], e["status_code"] or "")`,
  php: `<?php
$id = "0193b2a4-7c1e-7d4a-9f3e-2b8c1d0e5f6a";
$ch = curl_init("${BASE}/emails/" . $id);
curl_setopt_array($ch, [
    CURLOPT_RETURNTRANSFER => true,
    CURLOPT_HTTPHEADER => ["Authorization: Bearer " . getenv("KITOMAIL_API_KEY")],
]);
$email = json_decode(curl_exec($ch), true);
curl_close($ch);
foreach ($email["events"] as $e) {
    echo $e["recipient"], " ", $e["type"], " ", $e["status_code"] ?? "", "\\n";
}`,
};

export const EMAIL_DETAIL = `{
  "id": "0193b2a4-7c1e-7d4a-9f3e-2b8c1d0e5f6a",
  "status": "sent",
  "from_email": "orders@acme.co.ke",
  "from_name": "Acme Orders",
  "to": ["jane@example.com", "john@example.org"],
  "cc": [],
  "bcc": [],
  "reply_to": null,
  "subject": "Your order #1042 is confirmed",
  "tags": ["order-confirmation"],
  "template": null,
  "scheduled_at": null,
  "recipients": 2,
  "size_bytes": 2318,
  "error": null,
  "created_at": "2026-12-12T09:59:58Z",
  "sent_at": "2026-12-12T09:59:59Z",
  "delivered": 1,
  "bounced": 1,
  "complained": 0,
  "suppressed": [],
  "events": [
    {"recipient": "jane@example.com", "type": "delivered", "status_code": "2.0.0",
     "detail": "250 2.0.0 OK", "created_at": "2026-12-12T10:00:01Z"},
    {"recipient": "john@example.org", "type": "bounced", "status_code": "5.1.1",
     "detail": "550 5.1.1 The email account that you tried to reach does not exist",
     "created_at": "2026-12-12T10:00:02Z"}
  ]
}`;

export const SUPPRESSIONS = {
  curl: `# List (filter with ?reason=bounce, complaint or manual, or search with ?q=)
curl "${BASE}/suppressions?reason=bounce" \\
  -H "Authorization: Bearer $KITOMAIL_API_KEY"

# Add: someone asked not to be emailed
curl ${BASE}/suppressions \\
  -H "Authorization: Bearer $KITOMAIL_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"email": "old.customer@example.com"}'

# Remove: only once you know the address works again
curl -X DELETE ${BASE}/suppressions/old.customer@example.com \\
  -H "Authorization: Bearer $KITOMAIL_API_KEY"`,
  node: `const api = (path, init = {}) => fetch(\`${BASE}\${path}\`, {
  ...init,
  headers: {
    Authorization: \`Bearer \${process.env.KITOMAIL_API_KEY}\`,
    "Content-Type": "application/json",
  },
});

const { items } = await (await api("/suppressions?reason=bounce")).json();
await api("/suppressions", { method: "POST", body: JSON.stringify({ email: "old.customer@example.com" }) });
await api(\`/suppressions/\${encodeURIComponent("old.customer@example.com")}\`, { method: "DELETE" });`,
  python: `from urllib.parse import quote

s = requests.Session()
s.headers["Authorization"] = f"Bearer {os.environ['KITOMAIL_API_KEY']}"

items = s.get("${BASE}/suppressions", params={"reason": "bounce"}).json()["items"]
s.post("${BASE}/suppressions", json={"email": "old.customer@example.com"})
s.delete(f"${BASE}/suppressions/{quote('old.customer@example.com')}")`,
  php: `<?php
function kitomail(string $method, string $path, ?array $json = null): ?array {
    $ch = curl_init("${BASE}" . $path);
    curl_setopt_array($ch, [
        CURLOPT_CUSTOMREQUEST => $method,
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_HTTPHEADER => [
            "Authorization: Bearer " . getenv("KITOMAIL_API_KEY"),
            "Content-Type: application/json",
        ],
        CURLOPT_POSTFIELDS => $json === null ? null : json_encode($json),
    ]);
    $body = curl_exec($ch);
    curl_close($ch);
    return $body === "" ? null : json_decode($body, true);
}

$items = kitomail("GET", "/suppressions?reason=bounce")["items"];
kitomail("POST", "/suppressions", ["email" => "old.customer@example.com"]);
kitomail("DELETE", "/suppressions/" . rawurlencode("old.customer@example.com"));`,
};

export const WEBHOOK_PAYLOAD = `POST /hooks/kitomail HTTP/1.1
Content-Type: application/json
KitoMail-Event-Id: 6c1f0a7e-3d52-4b8e-9a61-0f2d7c4e9b13
KitoMail-Signature: t=1765533602,v1=5f2b0c...e91a

{
  "id": "6c1f0a7e-3d52-4b8e-9a61-0f2d7c4e9b13",
  "type": "email.bounced",
  "created_at": "2026-12-12T10:00:02Z",
  "data": {
    "email_id": "0193b2a4-7c1e-7d4a-9f3e-2b8c1d0e5f6a",
    "from": "orders@acme.co.ke",
    "to": ["john@example.org"],
    "cc": [],
    "subject": "Your order #1042 is confirmed",
    "tags": ["order-confirmation"],
    "template": null,
    "recipient": "john@example.org",
    "status_code": "5.1.1",
    "detail": "550 5.1.1 The email account that you tried to reach does not exist"
  }
}`;

export const VERIFY = {
  node: `// Node.js with Express. Read the body raw: the signature covers the exact bytes we sent.
import crypto from "node:crypto";
import express from "express";

const app = express();

app.post("/hooks/kitomail", express.raw({ type: "application/json" }), (req, res) => {
  const header = req.get("KitoMail-Signature") ?? "";  // t=1765533602,v1=5f2b0c...
  const { t, v1 } = Object.fromEntries(header.split(",").map((p) => p.split("=")));
  const expected = crypto.createHmac("sha256", process.env.KITOMAIL_WEBHOOK_SECRET)
    .update(\`\${t}.\${req.body}\`).digest("hex");
  const fresh = Math.abs(Date.now() / 1000 - Number(t)) < 300;
  const same = v1?.length === expected.length &&
    crypto.timingSafeEqual(Buffer.from(v1), Buffer.from(expected));
  if (!fresh || !same) return res.status(400).end();

  const event = JSON.parse(req.body);
  // ... handle event.type, skipping any event.id you have already seen
  res.status(200).end();  // answer fast; anything but 2xx is retried
});`,
  python: `# Python with Flask. Read the body raw: the signature covers the exact bytes we sent.
import hashlib
import hmac
import os
import time

from flask import Flask, abort, request

app = Flask(__name__)
SECRET = os.environ["KITOMAIL_WEBHOOK_SECRET"].encode()


@app.post("/hooks/kitomail")
def kitomail_hook():
    header = request.headers.get("KitoMail-Signature", "")  # t=1765533602,v1=5f2b0c...
    parts = dict(p.split("=", 1) for p in header.split(",") if "=" in p)
    t, v1 = parts.get("t", ""), parts.get("v1", "")
    expected = hmac.new(SECRET, t.encode() + b"." + request.get_data(), hashlib.sha256).hexdigest()
    if not t.isdigit() or abs(time.time() - int(t)) > 300 or not hmac.compare_digest(v1, expected):
        abort(400)

    event = request.get_json()
    # ... handle event["type"], skipping any event["id"] you have already seen
    return "", 200  # answer fast; anything but 2xx is retried`,
  php: `<?php
// Read the body raw: the signature covers the exact bytes we sent.
$payload = file_get_contents("php://input");
$header = $_SERVER["HTTP_KITOMAIL_SIGNATURE"] ?? "";  // t=1765533602,v1=5f2b0c...
$parts = [];
foreach (explode(",", $header) as $part) {
    [$k, $v] = array_pad(explode("=", $part, 2), 2, "");
    $parts[$k] = $v;
}
$t = $parts["t"] ?? "";
$expected = hash_hmac("sha256", $t . "." . $payload, getenv("KITOMAIL_WEBHOOK_SECRET"));

if (!ctype_digit($t) || abs(time() - (int) $t) > 300 || !hash_equals($expected, $parts["v1"] ?? "")) {
    http_response_code(400);
    exit;
}

$event = json_decode($payload, true);
// ... handle $event["type"], skipping any $event["id"] you have already seen
http_response_code(200);  // answer fast; anything but 2xx is retried`,
};

export const ERROR_BODY = `HTTP/1.1 403 Forbidden

{
  "code": "ip_not_allowed",
  "message": "Requests from 198.51.100.24 may not use this key. Add the address to the key's allowed IPs under Email API in the KitoMail dashboard.",
  "details": {"ip": "198.51.100.24"}
}`;

export const TEMPLATE_BODY = `Subject:  Your order #{{ order_id }} is confirmed

<p>Hi {{ first_name | there }},</p>
<p>Thank you for your order <strong>#{{ order_id }}</strong>.
   It will be delivered to {{ town }} on {{ delivery_date }}.</p>`;

export const SEND_TEMPLATE = {
  curl: `curl ${BASE}/emails \\
  -H "Authorization: Bearer $KITOMAIL_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{
    "from": "Acme Orders <orders@acme.co.ke>",
    "to": "jane@example.com",
    "template": "order-confirmation",
    "variables": {
      "first_name": "Jane",
      "order_id": 1042,
      "town": "Nakuru",
      "delivery_date": "Friday 18 December"
    }
  }'`,
  node: `const res = await fetch("${BASE}/emails", {
  method: "POST",
  headers: {
    Authorization: \`Bearer \${process.env.KITOMAIL_API_KEY}\`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify({
    from: "Acme Orders <orders@acme.co.ke>",
    to: "jane@example.com",
    template: "order-confirmation",
    variables: { first_name: "Jane", order_id: 1042, town: "Nakuru", delivery_date: "Friday 18 December" },
  }),
});`,
  python: `r = requests.post(
    "${BASE}/emails",
    headers={"Authorization": f"Bearer {os.environ['KITOMAIL_API_KEY']}"},
    json={
        "from": "Acme Orders <orders@acme.co.ke>",
        "to": "jane@example.com",
        "template": "order-confirmation",
        "variables": {"first_name": "Jane", "order_id": 1042, "town": "Nakuru",
                      "delivery_date": "Friday 18 December"},
    },
    timeout=15,
)`,
  php: `<?php
$email = [
    "from" => "Acme Orders <orders@acme.co.ke>",
    "to" => "jane@example.com",
    "template" => "order-confirmation",
    "variables" => [
        "first_name" => "Jane",
        "order_id" => 1042,
        "town" => "Nakuru",
        "delivery_date" => "Friday 18 December",
    ],
];
// POST json_encode($email) to ${BASE}/emails as in the first example`,
};

export const SCHEDULE = {
  curl: `# Send at 8:00 tomorrow morning, Nairobi time
curl ${BASE}/emails \\
  -H "Authorization: Bearer $KITOMAIL_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{
    "from": "Acme <hello@acme.co.ke>",
    "to": "jane@example.com",
    "subject": "Your appointment is today at 10:00",
    "text": "See you soon at our Westlands branch.",
    "send_at": "2026-12-18T08:00:00+03:00"
  }'
# {"id": "...", "status": "scheduled", "scheduled_at": "2026-12-18T05:00:00Z", "suppressed": []}

# Changed your mind? Cancel it until it goes:
curl -X POST ${BASE}/emails/0193b2a4-7c1e-7d4a-9f3e-2b8c1d0e5f6a/cancel \\
  -H "Authorization: Bearer $KITOMAIL_API_KEY"`,
  node: `// Two hours before the appointment
const sendAt = new Date(appointment.getTime() - 2 * 60 * 60 * 1000).toISOString();

const res = await fetch("${BASE}/emails", {
  method: "POST",
  headers: {
    Authorization: \`Bearer \${process.env.KITOMAIL_API_KEY}\`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify({
    from: "Acme <hello@acme.co.ke>",
    to: "jane@example.com",
    template: "appointment-reminder",
    variables: { time: "10:00" },
    send_at: sendAt,
  }),
});
const { id } = await res.json();

// Later, if the appointment is called off:
await fetch(\`${BASE}/emails/\${id}/cancel\`, {
  method: "POST",
  headers: { Authorization: \`Bearer \${process.env.KITOMAIL_API_KEY}\` },
});`,
  python: `from datetime import timedelta

send_at = appointment - timedelta(hours=2)   # a timezone-aware datetime

r = requests.post(
    "${BASE}/emails",
    headers={"Authorization": f"Bearer {os.environ['KITOMAIL_API_KEY']}"},
    json={
        "from": "Acme <hello@acme.co.ke>",
        "to": "jane@example.com",
        "template": "appointment-reminder",
        "variables": {"time": "10:00"},
        "send_at": send_at.isoformat(),
    },
    timeout=15,
)
email_id = r.json()["id"]

# Later, if the appointment is called off:
requests.post(f"${BASE}/emails/{email_id}/cancel",
              headers={"Authorization": f"Bearer {os.environ['KITOMAIL_API_KEY']}"}, timeout=15)`,
  php: `<?php
$sendAt = (new DateTimeImmutable("tomorrow 08:00", new DateTimeZone("Africa/Nairobi")))
    ->format(DATE_ATOM);   // 2026-12-18T08:00:00+03:00

$email = [
    "from" => "Acme <hello@acme.co.ke>",
    "to" => "jane@example.com",
    "subject" => "Your appointment is today at 10:00",
    "text" => "See you soon at our Westlands branch.",
    "send_at" => $sendAt,
];
// POST json_encode($email) to ${BASE}/emails as in the first example.
// To call it off: POST ${BASE}/emails/{id}/cancel`,
};
