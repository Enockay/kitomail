import { useEffect, useState } from "react";
import { isRouteErrorResponse, useRouteError } from "react-router-dom";
import { isOutdated } from "@/lib/appVersion";

const RELOADED = "kitomail-reloaded-for-update";

/** Shown instead of a page that crashed. If a newer version is live (the usual cause right after a deploy), it
 * reloads once by itself; otherwise it offers a reload and a way home. */
export function RouteError() {
  const error = useRouteError();
  const [checking, setChecking] = useState(true);
  useEffect(() => {
    let cancelled = false;
    void isOutdated().then((outdated) => {
      if (cancelled) return;
      const last = Number(sessionStorage.getItem(RELOADED) ?? 0);
      if (outdated && Date.now() - last > 60_000) {
        sessionStorage.setItem(RELOADED, String(Date.now()));
        location.reload();
        return;
      }
      setChecking(false);
    });
    return () => { cancelled = true; };
  }, []);
  const notFound = isRouteErrorResponse(error) && error.status === 404;
  const detail = error instanceof Error ? error.message : isRouteErrorResponse(error) ? `${error.status} ${error.statusText}` : String(error);
  if (checking && !notFound) {
    return <div className="grid min-h-screen place-items-center bg-bg text-[15px] text-muted">Loading the latest version…</div>;
  }
  return (
    <div className="grid min-h-screen place-items-center bg-bg p-6">
      <div className="card w-full max-w-[480px] text-center">
        <h1 className="mb-2 mt-0 text-[22px] font-extrabold">{notFound ? "Page not found" : "Something went wrong"}</h1>
        <p className="mb-5 mt-0 text-[15px] text-muted">
          {notFound ? "That page doesn't exist." : "This page hit a problem. Reloading usually fixes it; if it keeps happening, tell us what you were doing."}
        </p>
        <div className="flex flex-wrap justify-center gap-2">
          {!notFound && <button type="button" onClick={() => location.reload()} className="rounded-[10px] bg-primary px-5 py-2.5 font-bold text-white hover:brightness-110">Reload</button>}
          <a href="/" className="rounded-[10px] border border-border-strong bg-surface px-5 py-2.5 font-bold text-text no-underline hover:bg-bg">Go to the dashboard</a>
        </div>
        {!notFound && <p className="mb-0 mt-4 break-words font-mono text-[12px] text-muted">{detail}</p>}
      </div>
    </div>
  );
}
