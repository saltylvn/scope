export type Tone = "good" | "bad" | "warn" | "caution" | "info" | "neutral";

const STYLES: Record<Tone, { cls: string; icon: string }> = {
  good: { cls: "text-good-ink", icon: "●" },
  bad: { cls: "text-bad-ink", icon: "▲" },
  warn: { cls: "text-warn-ink", icon: "◆" },
  caution: { cls: "text-caution-ink", icon: "■" },
  info: { cls: "text-info-ink", icon: "ℹ" },
  neutral: { cls: "text-ink-2", icon: "○" },
};

/** Status is always an icon plus a word, never colour alone (brand guide §4). */
export function StatusBadge({ tone, children }: { tone: Tone; children: React.ReactNode }) {
  const s = STYLES[tone];
  return (
    <span className={`inline-flex items-center gap-1.5 text-sm font-medium whitespace-nowrap ${s.cls}`}>
      <span aria-hidden="true" className="text-[0.7em]">
        {s.icon}
      </span>
      {children}
    </span>
  );
}
