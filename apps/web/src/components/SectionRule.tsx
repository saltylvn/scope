/**
 * A hairline across the page with a small orange mono label in the middle and tick marks at
 * both ends (influenced by nitro-ui.com). Used to open a section.
 */
export function SectionRule({ children }: { children: string }) {
  return (
    <div className="flex items-center gap-3 pt-2" role="heading" aria-level={2}>
      <span aria-hidden="true" className="h-2 w-px self-end bg-brand-solid" />
      <span aria-hidden="true" className="h-px flex-1 bg-brand-border" />
      <span className="label text-brand">{children}</span>
      <span aria-hidden="true" className="h-px flex-1 bg-brand-border" />
      <span aria-hidden="true" className="h-2 w-px self-end bg-brand-solid" />
    </div>
  );
}
