// After `vite build`: render the landing page into dist/home.html and add its structured data.
import { readFile, writeFile, rm } from "node:fs/promises";
import { pathToFileURL } from "node:url";
import path from "node:path";

const root = path.resolve(import.meta.dirname, "..");
const ssr = path.join(root, "dist-ssr", "prerender.js");
const { render, structuredData } = await import(pathToFileURL(ssr).href);

const file = path.join(root, "dist", "home.html");
const html = await readFile(file, "utf8");
const json = JSON.stringify(structuredData()).replace(/</g, "\\u003c");
const out = html
  .replace("<!--landing-->", render())
  .replace("<!--structured-data-->", `<script type="application/ld+json">${json}</script>`);
if (out.includes("<!--landing-->") || out.includes("<!--structured-data-->")) throw new Error("prerender: placeholder not filled");
await writeFile(file, out);
await rm(path.join(root, "dist-ssr"), { recursive: true, force: true });
console.log(`prerendered dist/home.html (${Math.round(out.length / 1024)} KB)`);
