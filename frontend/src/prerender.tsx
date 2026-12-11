import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderToString } from "react-dom/server";
import { StaticRouter } from "react-router-dom/server";
import { FAQ, LandingPage } from "@/features/landing/LandingPage";

/** Build-time render of the landing page, so search engines and link previews get the full text without running JavaScript. */
export function render(): string {
  return renderToString(
    <QueryClientProvider client={new QueryClient()}>
      <StaticRouter location="/"><LandingPage /></StaticRouter>
    </QueryClientProvider>,
  );
}

const SITE = "https://kitomailer.com";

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
