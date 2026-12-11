// After `vite build`: render the landing page into dist/home.html and the API docs into dist/docs.html, each with
// its structured data.
import { readFile, writeFile, rm } from "node:fs/promises";
import { pathToFileURL } from "node:url";
import path from "node:path";

const root = path.resolve(import.meta.dirname, "..");
const ssr = path.join(root, "dist-ssr", "prerender.js");
const { render, structuredData, docsStructuredData } = await import(pathToFileURL(ssr).href);

const pages = [
  { file: "home.html", url: "/", data: structuredData },
  { file: "docs.html", url: "/docs", data: docsStructuredData },
];
for (const p of pages) {
  const file = path.join(root, "dist", p.file);
  const html = await readFile(file, "utf8");
  const json = JSON.stringify(p.data()).replace(/</g, "\\u003c");
  // Functions, not strings: the code samples are full of "$" (shell variables), which a replacement string would
  // read as patterns like $' and $&.
  const out = html
    .replace("<!--landing-->", () => render(p.url))
    .replace("<!--structured-data-->", () => `<script type="application/ld+json">${json}</script>`);
  if (out.includes("<!--landing-->") || out.includes("<!--structured-data-->")) throw new Error(`prerender: placeholder not filled in ${p.file}`);
  await writeFile(file, out);
  console.log(`prerendered dist/${p.file} (${Math.round(out.length / 1024)} KB)`);
}
await rm(path.join(root, "dist-ssr"), { recursive: true, force: true });
