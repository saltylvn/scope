import { useMutation } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { useParams } from "react-router";

import { Card } from "../components/Card";
import { DataTable } from "../components/DataTable";
import { PageHeader } from "../components/Layout";
import { ASK_DOC, MAX_QUESTION_CHARS } from "../data/ask";
import { useDataSource } from "../data/context";
import type { AskAnswer, Row } from "../data/types";
import { formatMetric } from "../lib/format";

function Answer({ answer }: { answer: AskAnswer }) {
  if (!answer.answered) {
    return (
      <Card title="No answer">
        <p className="text-ink-2">{answer.text}</p>
      </Card>
    );
  }
  const rows: Row[] = (answer.rows ?? []).map((r) =>
    Object.fromEntries((answer.columns ?? []).map((c, i) => [c, r[i] as Row[string]])),
  );
  return (
    <Card
      title={answer.label}
      actions={<span className="tag">{answer.source === "rules" ? "Reviewed · no AI" : "AI · checked"}</span>}
    >
      <div className="flex flex-col gap-4">
        <div className="flex flex-col gap-1">
          <p className="font-display text-4xl font-bold tracking-[-0.015em]" data-testid="ask-figure">
            {formatMetric(answer.unit ?? "count", answer.figure ?? null)}
          </p>
          <p className="text-sm text-ink-2">
            <span className="text-ink-3">Period: </span>
            {answer.period}
          </p>
        </div>
        {rows.length > 0 && <DataTable rows={rows} label={answer.label ?? "Answer"} />}
        <details className="rounded-card border border-line">
          <summary className="cursor-pointer px-3 py-2.5 text-sm font-medium">How this was calculated</summary>
          <pre className="overflow-x-auto border-t border-line bg-surface-2/50 p-3 font-mono text-xs leading-relaxed text-ink-2">
            {answer.sql}
          </pre>
          <p className="border-t border-line px-3 py-2 text-xs text-ink-3">
            Read-only, over the approved views only, with a row limit.
          </p>
        </details>
      </div>
    </Card>
  );
}

/** Ask-your-data (build plan 6.3, design 9.4): a question in plain words, answered with the
 * figure, the period and the query. Reviewed questions answer in the browser with no AI and no
 * cost; the demo has the AI Analyst off, so other questions get the examples. */
export function Ask() {
  const { org = "" } = useParams();
  const source = useDataSource();
  const [question, setQuestion] = useState("");
  const ask = useMutation({ mutationFn: (q: string) => source.ask(org, q) });

  const submit = (q: string) => {
    const text = q.trim();
    if (!text) return;
    setQuestion(text);
    ask.mutate(text);
  };
  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    submit(question);
  };

  return (
    <>
      <PageHeader
        title="Ask"
        description="Ask about your deals, leads and clients in plain words. Every answer shows the number, the period it covers and the query behind it."
      />
      <form onSubmit={onSubmit} className="flex flex-col gap-2 sm:flex-row" role="search">
        <label htmlFor="ask-question" className="sr-only">
          Your question
        </label>
        <input
          id="ask-question"
          type="text"
          value={question}
          maxLength={MAX_QUESTION_CHARS}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="How much have we won this quarter?"
          className="min-h-11 flex-1 rounded-full border border-line bg-surface px-4 text-base text-ink placeholder:text-ink-3 focus:border-brand-border focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-border"
        />
        <button
          type="submit"
          disabled={ask.isPending || !question.trim()}
          className="min-h-11 rounded-full bg-brand-solid px-5 font-semibold text-on-brand hover:bg-brand-solid-hover disabled:opacity-40"
        >
          {ask.isPending ? "Working…" : "Ask"}
        </button>
      </form>
      {ask.isError && <p className="text-sm text-ink-2">That question could not be answered right now.</p>}
      {ask.data && <Answer answer={ask.data} />}
      <div className="flex flex-col gap-2">
        <h2 className="label text-ink-3">Try one of these</h2>
        <div className="flex flex-wrap gap-2">
          {ASK_DOC.examples.map((q) => (
            <button
              key={q}
              type="button"
              onClick={() => submit(q)}
              className="min-h-11 rounded-full border border-line px-3 py-1.5 text-left text-sm text-ink-2 hover:bg-surface-2"
            >
              {q}
            </button>
          ))}
        </div>
      </div>
      <p className="text-xs text-ink-3">
        {source.kind === "demo"
          ? `${ASK_DOC.rules.length} reviewed questions answer here, in your browser, with no AI and no cost. The AI Analyst, which writes its own query for anything else, is off in the public demo.`
          : `${ASK_DOC.rules.length} reviewed questions answer with no AI and no cost.`}
      </p>
    </>
  );
}
