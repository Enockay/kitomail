import { useEffect, useState } from "react";
import { isOutdated } from "@/lib/appVersion";

const EVERY = 5 * 60_000;

/** Offers a reload once a newer version of KitoMail has been deployed. */
export function UpdateBanner() {
  const [outdated, setOutdated] = useState(false);
  useEffect(() => {
    let stop = false;
    const check = () => { if (!stop && document.visibilityState === "visible") void isOutdated().then((o) => !stop && o && setOutdated(true)); };
    const timer = window.setInterval(check, EVERY);
    document.addEventListener("visibilitychange", check);
    return () => { stop = true; window.clearInterval(timer); document.removeEventListener("visibilitychange", check); };
  }, []);
  if (!outdated) return null;
  return (
    <div role="status" className="fixed left-1/2 top-4 z-[60] flex -translate-x-1/2 items-center gap-3 rounded-full bg-navy py-2 pl-5 pr-2 text-[14px] text-white shadow-xl">
      KitoMail has been updated.
      <button type="button" onClick={() => location.reload()}
        className="rounded-full bg-primary px-4 py-1.5 font-bold text-white hover:brightness-110">Reload</button>
    </div>
  );
}
