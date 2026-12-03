/**
 * A section heading in Atlas's style: a small mono caps label, no rule or ornament.
 */
export function SectionRule({ children }: { children: string }) {
  return (
    <h2 className="label pt-2 text-ink-3">{children}</h2>
  );
}
