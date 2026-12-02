import { createContext, type ReactNode, useContext } from "react";

import type { DataSource } from "./types";

const Context = createContext<DataSource | null>(null);

export function DataSourceProvider({ source, children }: { source: DataSource; children: ReactNode }) {
  return <Context.Provider value={source}>{children}</Context.Provider>;
}

export function useDataSource(): DataSource {
  const source = useContext(Context);
  if (!source) throw new Error("useDataSource outside DataSourceProvider");
  return source;
}
