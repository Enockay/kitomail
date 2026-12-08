import type { Config } from "tailwindcss";

const v = (name: string) => `var(--${name})`;

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: v("bg"), surface: v("surface"), border: v("border"), "border-strong": v("border-strong"),
        text: v("text"), muted: v("muted"),
        navy: v("navy"), "navy-muted": v("navy-muted"), "navy-text": v("navy-text"),
        primary: v("primary"), "primary-ink": v("primary-ink"), "primary-soft": v("primary-soft"),
        ok: v("ok"), "ok-soft": v("ok-soft"),
        danger: v("danger"), "danger-soft": v("danger-soft"), "danger-border": v("danger-border"),
        warn: v("warn"), "warn-strong": v("warn-strong"), "warn-soft": v("warn-soft"),
        neutral: v("neutral"), "neutral-soft": v("neutral-soft"),
        accent: v("primary"),
      },
      fontFamily: {
        sans: ["Manrope", "system-ui", "sans-serif"],
        mono: ["'IBM Plex Mono'", "ui-monospace", "monospace"],
      },
    },
  },
  plugins: [],
} satisfies Config;
