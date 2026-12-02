import "./styles.css";

import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { App } from "./App";
import { connectDuckDb } from "./data/duckdb";
import { DemoDataSource } from "./data/demo";

const source = new DemoDataSource("/demo", connectDuckDb);

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App source={source} />
  </StrictMode>,
);
