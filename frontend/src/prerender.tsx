import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderToString } from "react-dom/server";
import { StaticRouter } from "react-router-dom/server";
import { DocsPage, TOC } from "@/features/docs/DocsPage";
import { FAQ, LandingPage } from "@/features/landing/LandingPage";

/** Build-time render of a kitomailer.com page ("/" or "/docs"), so search engines and link previews get the full
 *  text without running JavaScript. */
export function render(url: "/" | "/docs"): string {
  return renderToString(
    <QueryClientProvider client={new QueryClient()}>
      <StaticRouter location={url}>{url === "/docs" ? <DocsPage /> : <LandingPage />}</StaticRouter>
    </QueryClientProvider>,
  );
}

const SITE = "https://kitomailer.com";

/** schema.org data for /docs: a technical article inside the site, with its breadcrumb trail. */
export function docsStructuredData(): object {
  return {
    "@context": "https://schema.org",
    "@graph": [
      {
        "@type": "TechArticle", "@id": `${SITE}/docs#article`, url: `${SITE}/docs`, inLanguage: "en-KE",
        headline: "KitoMail Email API documentation",
        description: "Send transactional email from your own domain with the KitoMail Email API: authentication, allowed IPs, sending, attachments, delivery tracking, webhooks, suppressions, limits and errors, with cURL, Node.js, Python and PHP examples.",
        about: "Transactional email API", proficiencyLevel: "Beginner",
        publisher: { "@type": "Organization", "@id": `${SITE}/#org`, name: "KitoMail", url: `${SITE}/` },
        isPartOf: { "@type": "WebSite", "@id": `${SITE}/#site`, url: `${SITE}/`, name: "KitoMail" },
        hasPart: TOC.map((t) => ({ "@type": "WebPageElement", name: t.label, url: `${SITE}/docs#${t.id}` })),
      },
      {
        "@type": "BreadcrumbList",
        itemListElement: [
          { "@type": "ListItem", position: 1, name: "KitoMail", item: `${SITE}/` },
          { "@type": "ListItem", position: 2, name: "Email API docs", item: `${SITE}/docs` },
        ],
      },
    ],
  };
}

/** schema.org data describing the business, the site, the product and the FAQ shown on the page. */
export function structuredData(): object {
  return {
    "@context": "https://schema.org",
    "@graph": [
      {
        "@type": "Organization", "@id": `${SITE}/#org`, name: "KitoMail", legalName: "Blackie Networks",
        url: `${SITE}/`, logo: `${SITE}/icon-512.png`, areaServed: "KE",
      },
      { "@type": "WebSite", "@id": `${SITE}/#site`, url: `${SITE}/`, name: "KitoMail", publisher: { "@id": `${SITE}/#org` }, inLanguage: "en-KE" },
      {
        "@type": "SoftwareApplication", name: "KitoMail", applicationCategory: "BusinessApplication",
        operatingSystem: "Web, iOS, Android, Windows, macOS", url: `${SITE}/`, publisher: { "@id": `${SITE}/#org` },
        description: "Business email hosting on your own domain, with DNS records, mailboxes and phone setup done for you.",
        offers: { "@type": "Offer", name: "Free trial", price: "0", priceCurrency: "KES", description: "One month free, no card needed" },
      },
      {
        "@type": "FAQPage",
        mainEntity: FAQ.map((f) => ({ "@type": "Question", name: f.q, acceptedAnswer: { "@type": "Answer", text: f.a } })),
      },
    ],
  };
}
