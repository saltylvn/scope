/**
 * Ask-your-data in the browser (build plan 6.3). The same matcher as the pipeline's
 * `scope_pipeline/ask_rules.py`, over the same reviewed questions (`ask.generated.json`, made from
 * `data/ask/questions.yaml` by `python -m scope_pipeline.ask --docs`).
 *
 * The browser runs no SQL a person or a model wrote. DuckDB-Wasm has no SQL parser for the guard
 * (the JSON extension is not bundled and extension downloads are off), so the guard lives on the
 * server; here only the reviewed rule SQL runs, and CI runs every rule through that guard.
 */
import ASK from "./ask.generated.json";
import type { AskAnswer, AskRule, Row } from "./types";

export const ASK_DOC = ASK as unknown as {
  views: { id: string; sql: string }[];
  rules: AskRule[];
  examples: string[];
  benchmark: { question: string; rule: string }[];
};

export const ROW_LIMIT = 200;
export const MAX_QUESTION_CHARS = 300;

export function words(question: string): string[] {
  return question
    .toLowerCase()
    .replace(/'/g, "")
    .replace(/[^a-z0-9 ]+/g, " ")
    .split(/\s+/)
    .filter(Boolean);
}

function has(found: string[], term: string): boolean {
  return term.endsWith("*") ? found.some((w) => w.startsWith(term.slice(0, -1))) : found.includes(term);
}

/** The rule whose matching group has the most words; ties go to the rule listed first. */
export function match(question: string, rules: AskRule[] = ASK_DOC.rules): AskRule | null {
  const found = words(question);
  let best: [number, number] | null = null;
  let chosen: AskRule | null = null;
  rules.forEach((rule, index) => {
    for (const group of rule.match) {
      if (group.every((term) => has(found, String(term)))) {
        const score: [number, number] = [group.length, -index];
        if (!best || score[0] > best[0] || (score[0] === best[0] && score[1] > best[1])) {
          best = score;
          chosen = rule;
        }
      }
    }
  });
  return chosen;
}

export function periodText(rule: AskRule, period: Row): string {
  return rule.period.replace(/\{(\w+)\}/g, (_, key: string) => String(period[key] ?? ""));
}

const numeric = (v: unknown): number | null => (v === null || v === undefined ? null : Number(v));

/** Run a matched rule over one company's database (its views must exist; see `createAskViews`). */
export async function answerRule(
  query: (sql: string) => Promise<Row[]>,
  question: string,
  rule: AskRule,
): Promise<AskAnswer> {
  const sql = rule.sql.trim().replace(/;+\s*$/, "");
  const rows = await query(`SELECT * FROM (${sql}) AS answer LIMIT ${ROW_LIMIT + 1}`);
  const [period] = await query("SELECT * FROM ask_period");
  const first = rows[0];
  const columns = first ? Object.keys(first) : [];
  const kept = rows.slice(0, ROW_LIMIT);
  const figure = rule.kind === "list" && rule.figure === "count" ? kept.length : first ? numeric(first.value) : null;
  return {
    answered: true,
    question,
    source: "rules",
    rule: rule.id,
    label: rule.label,
    unit: rule.kind === "list" && rule.figure === "count" ? "count" : rule.unit,
    figure,
    period: periodText(rule, period ?? {}),
    sql,
    columns,
    rows: rule.kind === "list" ? kept.map((r) => columns.map((c) => r[c] as unknown)) : [],
  };
}

export function noAnswer(question: string, text: string, source: AskAnswer["source"] = "none"): AskAnswer {
  return { answered: false, question, source, text };
}

/** Plain-JS figures for comparison with the Python file (dates and big ints normalised). */
export function sameFigure(a: number | null | undefined, b: number | null | undefined): boolean {
  if (a === null || a === undefined || b === null || b === undefined) return (a ?? null) === (b ?? null);
  return Math.abs(Number(a) - Number(b)) < 0.005;
}

/** The approved views, created in the company's schema so rule SQL uses their plain names. */
export function askViewStatements(org: string): string[] {
  return ASK_DOC.views.map((v) => `CREATE OR REPLACE VIEW "${org}"."${v.id}" AS ${v.sql}`);
}
