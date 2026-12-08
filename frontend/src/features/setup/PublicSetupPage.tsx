import { useQuery } from "@tanstack/react-query";
import { useParams } from "react-router-dom";
import { errorMessage } from "@/api/client";
import { publicSetupApi } from "@/api/mailboxes";
import { CopyRow } from "@/components/ui/CopyField";
import { Icon } from "@/components/ui/Icon";
import { settingRows, type Settings } from "./DeviceSetupPanel";

/** Phone-first page opened from a magic link (PublicSetup screen). */
export function PublicSetupPage() {
  const { token = "" } = useParams();
  const q = useQuery({ queryKey: ["public-setup", token], queryFn: () => publicSetupApi.get(token), retry: false, staleTime: Infinity });
  const s = q.data?.settings as unknown as Settings | undefined;
  const apple = q.data && ["ios", "macos"].includes(q.data.detected_platform);

  return (
    <div className="mx-auto flex min-h-screen max-w-[520px] flex-col bg-bg">
      <div className="flex flex-col gap-[18px] bg-navy px-5 pb-14 pt-[22px]">
        <div className="flex items-center gap-2.5">
          <div className="grid h-[34px] w-[34px] place-items-center rounded-[10px] bg-primary text-white"><Icon name="mail" size={20} strokeWidth={1.8} /></div>
          <span className="text-[17px] font-extrabold text-white">KitoMail</span>
        </div>
        <div>
          <h1 className="m-0 text-[26px] font-extrabold leading-tight tracking-[-0.02em] text-white">
            {apple ? "Add your mailbox to this phone" : "Set up your mailbox"}
          </h1>
          {s && <div className="mt-2.5 break-all font-mono text-[13.5px] text-[#A9BCFF]">{s.address}</div>}
        </div>
      </div>

      <div className="-mt-8 flex flex-col gap-4 px-4 pb-7">
        {q.isLoading && <section className="rounded-2xl border border-border bg-surface p-[18px] text-muted">Loading…</section>}
        {q.isError && (
          <section className="rounded-2xl border border-danger-border bg-surface p-[18px]">
            <div className="font-extrabold">This link does not work</div>
            <div className="text-[14.5px] text-muted">{errorMessage(q.error)}</div>
          </section>
        )}
        {s && (
          <>
            {apple && (
              <section className="rounded-2xl border border-border bg-surface p-[18px]">
                <a href={publicSetupApi.profileUrl(token)}
                  className="flex min-h-[52px] items-center justify-center gap-2.5 rounded-xl bg-primary text-[16.5px] font-extrabold text-white no-underline">
                  <Icon name="download" size={20} strokeWidth={2} />Download {q.data?.detected_platform === "macos" ? "Mac" : "iPhone"} profile
                </a>
                <div className="mt-3 text-[13.5px] text-muted">You type your password on the device. It is never stored here.</div>
              </section>
            )}
            <section className="overflow-hidden rounded-2xl border border-border bg-surface">
              <div className="px-[18px] pb-2.5 pt-4">
                <h2 className="m-0 text-base font-extrabold">{apple ? "Or enter the settings yourself" : "Enter these settings in your mail app"}</h2>
              </div>
              {settingRows(s).map(([label, value]) => <CopyRow key={label} label={label} value={value} stacked />)}
            </section>
            <div className="text-center text-[13.5px] text-muted">
              Ask the person who sent this link for a new one if it stops working.
            </div>
          </>
        )}
      </div>
    </div>
  );
}
