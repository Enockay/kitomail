const PALETTE = [
  "bg-primary-soft text-primary-ink", "bg-ok-soft text-ok", "bg-warn-soft text-warn",
  "bg-[#F1E8FF] text-[#6B3FC4]", "bg-danger-soft text-danger",
];

export function initials(name: string): string {
  const words = name.replace(/@.*/, "").split(/[\s._-]+/).filter(Boolean);
  return ((words[0]?.[0] ?? "?") + (words[1]?.[0] ?? words[0]?.[1] ?? "")).toUpperCase();
}

function paletteFor(key: string) {
  let h = 0;
  for (const c of key) h = (h * 31 + c.charCodeAt(0)) >>> 0;
  return PALETTE[h % PALETTE.length];
}

export function Avatar({ name, size = 38, keyFor }: { name: string; size?: number; keyFor?: string }) {
  return (
    <span aria-hidden className={`grid flex-none place-items-center rounded-full font-extrabold ${paletteFor(keyFor ?? name)}`}
      style={{ width: size, height: size, fontSize: size * 0.34 }}>
      {initials(name)}
    </span>
  );
}
