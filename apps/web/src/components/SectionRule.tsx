/**
 * A section heading in Atlas's style: a small mono caps label, no rule or ornament.
 */
export function SectionRule({ children }: { children: string }) {
  return (
    <h2 className="label flex items-center gap-2 pt-2 text-ink-3">
      <span aria-hidden="true" className="px h-2 w-2 rounded-[2px] bg-warn" />
      {children}
    </h2>
  );
}
