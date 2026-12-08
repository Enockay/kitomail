/** Progress ring used for domain health. value and total are real counts, never a made-up score. */
export function Ring({ value, total, size = 112, color, label, caption }:
  { value: number; total: number; size?: number; color: string; label: string; caption: string }) {
  const r = size / 2 - 12;
  const c = 2 * Math.PI * r;
  const frac = total ? value / total : 0;
  return (
    <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} role="img" aria-label={label} className="flex-none">
      <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="var(--border)" strokeWidth="12" />
      {frac > 0 && (
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={color} strokeWidth="12" strokeLinecap="round"
          strokeDasharray={`${c * frac} ${c}`} transform={`rotate(-90 ${size / 2} ${size / 2})`} />
      )}
      <text x="50%" y={size / 2 - 2} textAnchor="middle" fontWeight="800" fontSize={size * 0.23} fill="var(--text)">
        {value}/{total}
      </text>
      <text x="50%" y={size / 2 + 17} textAnchor="middle" fontSize="12" fill="var(--muted)">{caption}</text>
    </svg>
  );
}
