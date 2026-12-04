import type { ReactNode } from "react";

/** Slack's escapes, undone for display. React escapes again, so nothing here becomes markup. */
const unescape = (s: string) => s.replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&amp;/g, "&");

/** `*bold*` and `` `code` `` inside one line. */
function inline(line: string, key: string): ReactNode[] {
  const out: ReactNode[] = [];
  const re = /\*([^*\n]+)\*|`([^`\n]+)`/g;
  let last = 0;
  let m: RegExpExecArray | null;
  let i = 0;
  while ((m = re.exec(line))) {
    if (m.index > last) out.push(unescape(line.slice(last, m.index)));
    out.push(
      m[1] !== undefined ? (
        <strong key={`${key}-${i++}`}>{unescape(m[1])}</strong>
      ) : (
        <code key={`${key}-${i++}`} className="rounded bg-surface-2 px-1 font-mono text-[0.85em]">
          {unescape(m[2] ?? "")}
        </code>
      ),
    );
    last = re.lastIndex;
  }
  if (last < line.length) out.push(unescape(line.slice(last)));
  return out;
}

/**
 * The subset of Slack's mrkdwn that Scope's messages use (scope_slack/blocks.py): bold, inline
 * code, code blocks, quotes and bullet lines. Links and mentions are never produced by Scope and
 * are shown as plain text.
 */
export function Mrkdwn({ text }: { text: string }) {
  const parts = text.split("```");
  return (
    <>
      {parts.map((part, p) =>
        p % 2 === 1 ? (
          <pre
            key={p}
            className="my-1 overflow-x-auto rounded-lg border border-line bg-surface-2/60 p-2 font-mono text-xs leading-relaxed whitespace-pre-wrap text-ink-2"
          >
            {unescape(part)}
          </pre>
        ) : (
          part
            .split("\n")
            .filter((line, i, all) => line !== "" || (i > 0 && i < all.length - 1))
            .map((line, i) => {
              const key = `${p}-${i}`;
              if (line.startsWith("> "))
                return (
                  <blockquote key={key} className="my-1 border-l-4 border-line pl-3 text-ink-2">
                    {inline(line.slice(2), key)}
                  </blockquote>
                );
              if (line.startsWith("• "))
                return (
                  <p key={key} className="pl-4 -indent-3">
                    {"• "}
                    {inline(line.slice(2), key)}
                  </p>
                );
              return <p key={key}>{inline(line, key)}</p>;
            })
        ),
      )}
    </>
  );
}
