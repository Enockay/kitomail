/** Spots a newer build of the app. A tab left open keeps running the code it loaded, while a deploy can change
 * what the API returns; comparing the main script in the live index.html with ours tells us to reload. */

const SCRIPT = /<script[^>]+src="([^"]*\/assets\/index-[^"]+\.js)"/;

export function runningScript(): string | null {
  const el = document.querySelector<HTMLScriptElement>('script[type="module"][src*="/assets/index-"]');
  return el ? new URL(el.src, location.origin).pathname : null;
}

export async function latestScript(): Promise<string | null> {
  try {
    const r = await fetch("/", { cache: "no-store", headers: { Accept: "text/html" } });
    if (!r.ok) return null;
    const m = SCRIPT.exec(await r.text());
    return m ? new URL(m[1], location.origin).pathname : null;
  } catch {
    return null;
  }
}

/** True when the server has a different build than the one running here (never in development). */
export async function isOutdated(): Promise<boolean> {
  const mine = runningScript();
  if (!mine) return false;
  const live = await latestScript();
  return !!live && live !== mine;
}
