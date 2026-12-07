import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useState } from "react";
import { createBrowserRouter, Navigate, RouterProvider, useRouteError } from "react-router";

import { Layout } from "./components/Layout";
import { ShellProvider } from "./components/shell";
import { DataSourceProvider } from "./data/context";
import { useCompanies } from "./data/hooks";
import type { DataSource } from "./data/types";
import { Architecture } from "./pages/Architecture";
import { Clients } from "./pages/Clients";
import { Leads } from "./pages/Leads";
import { Overview } from "./pages/Overview";
import { Pipeline } from "./pages/Pipeline";
import { Settings } from "./pages/Settings";
import { Readiness } from "./pages/Readiness";
import { Approvals } from "./pages/Approvals";
import { Agents } from "./pages/Agents";
import { WeeklyReview } from "./pages/WeeklyReview";
import { Ask } from "./pages/Ask";
import { HowAiHelps } from "./pages/HowAiHelps";
import { Slack } from "./pages/Slack";

function Home() {
  const companies = useCompanies();
  if (companies.isError) return <p className="text-bad-ink">Could not load the company list.</p>;
  const first = companies.data?.[0];
  return first ? <Navigate to={`/${first.org_id}/overview`} replace /> : null;
}

function RouteError() {
  const error = useRouteError();
  return (
    <div className="flex flex-col gap-2">
      <h1 className="font-display text-2xl font-bold tracking-[-0.015em] sm:text-3xl">Something went wrong</h1>
      <p className="text-ink-2">{error instanceof Error ? error.message : "This page could not be shown."}</p>
    </div>
  );
}

export const routes = [
  {
    element: <Layout />,
    errorElement: <RouteError />,
    children: [
      { index: true, element: <Home /> },
      { path: "architecture", element: <Architecture /> },
      { path: ":org", element: <Navigate to="overview" replace /> },
      { path: ":org/overview", element: <Overview /> },
      { path: ":org/pipeline", element: <Pipeline /> },
      { path: ":org/leads", element: <Leads /> },
      { path: ":org/clients", element: <Clients /> },
      { path: ":org/review", element: <WeeklyReview /> },
      { path: ":org/readiness", element: <Readiness /> },
      { path: ":org/approvals", element: <Approvals /> },
      { path: ":org/agents", element: <Agents /> },
      { path: ":org/ask", element: <Ask /> },
      { path: ":org/how-ai-helps", element: <HowAiHelps /> },
      { path: ":org/slack", element: <Slack /> },
      { path: ":org/settings", element: <Settings /> },
      { path: "*", element: <Navigate to="/" replace /> },
    ],
  },
];

export function Providers({ source, children }: { source: DataSource; children: React.ReactNode }) {
  const [client] = useState(
    () => new QueryClient({ defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } } }),
  );
  return (
    <QueryClientProvider client={client}>
      <DataSourceProvider source={source}>
        <ShellProvider>{children}</ShellProvider>
      </DataSourceProvider>
    </QueryClientProvider>
  );
}

export function App({ source }: { source: DataSource }) {
  const [router] = useState(() => createBrowserRouter(routes));
  return (
    <Providers source={source}>
      <RouterProvider router={router} />
    </Providers>
  );
}
