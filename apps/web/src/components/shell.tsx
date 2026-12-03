import { createContext, type ReactNode, useCallback, useContext, useMemo, useState } from "react";

/** A drill-down: rows from a metric's `records` query or from any SQL a screen hands over. */
export type Drill = { title: string; description?: string } & ({ metricId: string } | { sql: string });

interface Shell {
  help: string | null;
  openHelp(metricId: string): void;
  closeHelp(): void;
  drill: Drill | null;
  openDrill(d: Drill): void;
  closeDrill(): void;
}

const Context = createContext<Shell | null>(null);

/** The console-style side panel (help) and bottom split panel (drill-down), shared by all screens. */
export function ShellProvider({ children }: { children: ReactNode }) {
  const [help, setHelp] = useState<string | null>(null);
  const [drill, setDrill] = useState<Drill | null>(null);
  const openHelp = useCallback((id: string) => setHelp(id), []);
  const closeHelp = useCallback(() => setHelp(null), []);
  const openDrill = useCallback((d: Drill) => setDrill(d), []);
  const closeDrill = useCallback(() => setDrill(null), []);
  const value = useMemo(
    () => ({ help, openHelp, closeHelp, drill, openDrill, closeDrill }),
    [help, openHelp, closeHelp, drill, openDrill, closeDrill],
  );
  return <Context.Provider value={value}>{children}</Context.Provider>;
}

export function useShell(): Shell {
  const shell = useContext(Context);
  if (!shell) throw new Error("useShell outside ShellProvider");
  return shell;
}
