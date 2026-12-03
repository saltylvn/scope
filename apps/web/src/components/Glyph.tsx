/** Scope's own pixel-glyph mark: four rounded squares in the brand and Amplify-palette colours. */
export function Glyph({ size = 20 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true">
      <rect x="2" y="2" width="13" height="13" rx="3" fill="#FF9900" />
      <rect x="17" y="2" width="13" height="13" rx="3" fill="#5C95EE" />
      <rect x="2" y="17" width="13" height="13" rx="3" fill="#D27FE3" />
      <rect x="17" y="17" width="13" height="13" rx="3" fill="#FFD940" />
    </svg>
  );
}
