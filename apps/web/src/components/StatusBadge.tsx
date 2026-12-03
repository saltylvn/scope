export type Tone = "good" | "bad" | "warn" | "caution" | "info" | "neutral";

const STYLES: Record<Tone, { cls: string; icon: string }> = {
  good: { cls: "text-good", icon: "●" },
  bad: { cls: "text-bad", icon: "▲" },
  warn: { cls: "text-warn", icon: "◆" },
  caution: { cls: "text-caution", icon: "■" },
  info: { cls: "text-info", icon: "●" },
  neutral: { cls: "text-ink-3", icon: "○" },
};

/** Status is always an icon plus a word, never colour alone (brand guide §4). */
export function StatusBadge({ tone, children }: { tone: Tone; children: React.ReactNode }) {
  const s = STYLES[tone];
  return (
    <span className="inline-flex items-center gap-1.5 text-sm font-medium whitespace-nowrap text-ink">
      <span aria-hidden="true" className={`status-icon text-[0.8em] ${s.cls}`}>
        {s.icon}
      </span>
      {children}
    </span>
  );
}
