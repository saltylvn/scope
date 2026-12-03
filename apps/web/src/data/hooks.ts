import { useQuery } from "@tanstack/react-query";

import { useDataSource } from "./context";
import type { DataSource, Goal, MetricDef, Snapshot } from "./types";

/**
 * The one way screens read data (build plan 2.3). Headline numbers come from the snapshot, so
 * they paint at once; tables and drill-downs run SQL in DuckDB-Wasm.
 */

export function useCompanies() {
  const source = useDataSource();
  return useQuery({ queryKey: ["companies"], queryFn: () => source.companies(), staleTime: Infinity });
}

export function useMetricDefs() {
  const source = useDataSource();
  return useQuery({
    queryKey: ["metrics"],
    queryFn: async () => new Map((await source.metrics()).map((m) => [m.id, m] as const)),
    staleTime: Infinity,
  });
}

const goalKey = (goals: Goal[]) =>
  JSON.stringify(goals.map((g) => [g.period, g.metric, g.owner_id, g.target]).sort());

/** The snapshot, with the goal-dependent numbers recomputed when a goal was saved after the
 * build (task 4.1). With no saved change this is the snapshot as built, and no SQL runs. */
export async function snapshotWithGoals(source: DataSource, org: string): Promise<Snapshot> {
  const snapshot = await source.snapshot(org);
  if (!snapshot.goals) return snapshot;
  const { goals } = await source.settings(org);
  if (goalKey(goals) === goalKey(snapshot.goals)) return snapshot;
  const metrics = { ...snapshot.metrics, ...(await source.withGoals(org, goals)) };
  // `goals` stays the built goals, so Settings can offer to go back to them.
  return { ...snapshot, metrics };
}

export function useSnapshot(org: string) {
  const source = useDataSource();
  return useQuery({ queryKey: ["snapshot", org], queryFn: () => snapshotWithGoals(source, org), staleTime: Infinity });
}

export function useSettings(org: string) {
  const source = useDataSource();
  return useQuery({ queryKey: ["settings", org], queryFn: () => source.settings(org), staleTime: Infinity });
}

export interface MetricState {
  def: MetricDef | undefined;
  value: number | null | undefined;
  loading: boolean;
}

export function useMetric(org: string, id: string): MetricState {
  const defs = useMetricDefs();
  const snapshot = useSnapshot(org);
  return {
    def: defs.data?.get(id),
    value: snapshot.data ? (snapshot.data.metrics[id] ?? null) : undefined,
    loading: defs.isPending || snapshot.isPending,
  };
}

/** Rows from SQL over one company's marts. Pass null to wait. */
export function useSql(org: string, sql: string | null) {
  const source = useDataSource();
  return useQuery({
    queryKey: ["sql", org, sql],
    queryFn: () => source.query(org, sql as string),
    enabled: sql !== null,
    staleTime: Infinity,
  });
}

export function useRecords(org: string, metricId: string | null) {
  const defs = useMetricDefs();
  const sql = metricId ? (defs.data?.get(metricId)?.records ?? null) : null;
  return useSql(org, sql);
}

export interface OrgMeta {
  time_zone: string;
  lead_target_minutes: number;
  business_days: number[];
  day_start_minute: number;
  day_end_minute: number;
  quarter_label: string;
}

/** The build's facts and the org settings it used (meta mart, tasks 4.1 and 4.3). */
export function useOrgMeta(org: string) {
  const rows = useSql(
    org,
    "SELECT time_zone, lead_target_minutes, business_days, day_start_minute, day_end_minute, quarter_label FROM meta",
  );
  const row = rows.data?.[0];
  return {
    ...rows,
    data: row
      ? ({
          time_zone: String(row.time_zone),
          lead_target_minutes: Number(row.lead_target_minutes),
          business_days: (row.business_days as number[]).map(Number),
          day_start_minute: Number(row.day_start_minute),
          day_end_minute: Number(row.day_end_minute),
          quarter_label: String(row.quarter_label),
        } satisfies OrgMeta)
      : undefined,
  };
}
