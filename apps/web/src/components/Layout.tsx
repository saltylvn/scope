import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate, useParams } from "react-router";

import { useDataSource } from "../data/context";
import { useCompanies, useSnapshot } from "../data/hooks";
import { formatDate } from "../lib/format";
import { DrillPanel } from "./DrillPanel";
import { Glyph } from "./Glyph";
import { HelpPanel } from "./HelpPanel";
import { useShell } from "./shell";

export const SCREENS = [
  { path: "overview", label: "Overview" },
  { path: "pipeline", label: "Pipeline" },
  { path: "leads", label: "Leads" },
  { path: "clients", label: "Clients" },
  { path: "review", label: "Weekly review" },
  { path: "ask", label: "Ask" },
  { path: "readiness", label: "Readiness" },
  { path: "approvals", label: "Approvals" },
  { path: "agents", label: "Agents" },
  { path: "slack", label: "Slack" },
  { path: "how-ai-helps", label: "How AI helps" },
  { path: "settings", label: "Settings" },
] as const;

/** Screens in the design that later phases build. Shown so visitors see where Scope is going. */
const LATER = [
  { label: "MCP server", phase: 8 },
];

export const REPO_URL = "https://github.com/saltylvn/scope";

type Theme = "system" | "light" | "dark";
const THEME_LABEL: Record<Theme, string> = { system: "Theme: System", light: "Theme: Light", dark: "Theme: Dark" };

/** Follows the device's light or dark setting unless pinned (owner's choice); index.html applies
 * a saved choice before first paint. */
function readTheme(): Theme {
  const saved = localStorage.getItem("scope-theme");
  return saved === "light" || saved === "dark" ? saved : "system";
}

function useTheme(): [Theme, () => void] {
  const [theme, setTheme] = useState<Theme>(() => readTheme());
  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("scope-theme", theme);
  }, [theme]);
  const next: Record<Theme, Theme> = { system: "light", light: "dark", dark: "system" };
  return [theme, () => setTheme(next[theme])];
}

function CompanySwitcher() {
  const { org } = useParams();
  const companies = useCompanies();
  const navigate = useNavigate();
  const location = useLocation();
  const screen = location.pathname.split("/")[2] ?? "overview";
  return (
    <label className="flex items-center gap-2 text-sm">
      <span className="sr-only">Company</span>
      <select
        value={org ?? ""}
        onChange={(e) => navigate(`/${e.target.value}/${screen}`)}
        className="max-w-[11rem] truncate rounded-md border border-white/20 bg-white/5 px-2 py-1 text-topbar-ink sm:max-w-none"
      >
        {!org && <option value="">Choose a company</option>}
        {companies.data?.map((c) => (
          <option key={c.org_id} value={c.org_id} className="text-black">
            {c.company_name} · {c.source_system === "hubspot" ? "HubSpot" : "Pipedrive"}
          </option>
        ))}
      </select>
    </label>
  );
}

function TopBar() {
  const [theme, cycle] = useTheme();
  const source = useDataSource();
  const demo = source.kind === "demo";
  return (
    <header className="safe-top shrink-0 border-b border-white/10 bg-topbar px-3 text-topbar-ink sm:px-4">
      <div className="flex h-12 w-full items-center gap-3 sm:gap-4">
      <Link to="/" className="flex items-center gap-2 font-display text-base font-bold">
        <Glyph />
        Scope
      </Link>
      <CompanySwitcher />
      <div className="ml-auto flex items-center gap-3 text-sm">
        {demo && <span className="tag border-[#ff9900]/60 text-[#ff9900]">Demo</span>}
        <button type="button" onClick={cycle} className="hidden text-white/80 hover:text-white sm:inline" aria-label="Change theme">
          {THEME_LABEL[theme]}
        </button>
        {demo ? (
          <a href={REPO_URL} className="hidden text-white/80 hover:text-white sm:inline">
            GitHub
          </a>
        ) : (
          source.signOut && (
            <button type="button" onClick={() => source.signOut?.()} className="text-white/80 hover:text-white">
              Sign out
            </button>
          )
        )}
      </div>
      </div>
    </header>
  );
}

function SideNav() {
  const { org } = useParams();
  const item = ({ isActive }: { isActive: boolean }) =>
    `block border-l-2 px-3 py-1.5 text-sm ${isActive ? "border-brand-solid bg-brand-soft font-semibold text-brand" : "border-transparent text-ink-2 hover:bg-surface-2 hover:text-ink"}`;
  return (
    <nav aria-label="Main" className="hidden w-56 shrink-0 flex-col gap-5 overflow-y-auto border-r border-line bg-surface px-0 py-4 md:flex">
      {org && (
        <div>
          <h2 className="label px-3 pb-1 text-ink-3">Insights</h2>
          {SCREENS.map((s) => (
            <NavLink key={s.path} to={`/${org}/${s.path}`} className={item}>
              {s.label}
            </NavLink>
          ))}
        </div>
      )}
      <div>
        <h2 className="label px-3 pb-1 text-ink-3">Coming in later phases</h2>
        {LATER.map((l) => (
          <span key={l.label} className="flex items-center justify-between px-3 py-1.5 text-sm text-ink-3" aria-disabled="true">
            {l.label}
            <span className="tag">Phase {l.phase}</span>
          </span>
        ))}
      </div>
      <div>
        <h2 className="label px-3 pb-1 text-ink-3">About</h2>
        <NavLink to="/architecture" className={item}>
          Architecture
        </NavLink>
      </div>
    </nav>
  );
}

/** On phones the side nav becomes a row of tabs under the top bar (thumb-reachable, scrollable). */
function MobileTabs() {
  const { org } = useParams();
  const tab = ({ isActive }: { isActive: boolean }) =>
    `shrink-0 rounded-full px-3 py-1.5 text-sm ${isActive ? "bg-brand-soft font-semibold text-brand" : "text-ink-2"}`;
  return (
    <nav aria-label="Screens" className="flex gap-1 overflow-x-auto border-b border-line bg-surface px-3 py-2 md:hidden">
      {org && SCREENS.map((s) => (
        <NavLink key={s.path} to={`/${org}/${s.path}`} className={tab}>
          {s.label}
        </NavLink>
      ))}
      <NavLink to="/architecture" className={tab}>
        Architecture
      </NavLink>
    </nav>
  );
}

function DemoBanner() {
  return (
    <div role="note" className="demo-strip flex items-center gap-2 border-b px-4 py-2 text-xs font-medium sm:px-6 sm:text-sm">
      <span aria-hidden="true" className="h-2 w-2 shrink-0 rounded-[2px] bg-[#171717]" />
      This is a demo on generated data for three made-up companies. Nothing here is a real business or person.
    </div>
  );
}

export function PageHeader({ title, description }: { title: string; description: string }) {
  const { org = "" } = useParams();
  const companies = useCompanies();
  const snapshot = useSnapshot(org);
  const company = companies.data?.find((c) => c.org_id === org);
  return (
    <header className="flex flex-col gap-1">
      <nav aria-label="Breadcrumbs" className="text-sm text-ink-3">
        <Link to="/" className="text-frontend-ink hover:underline">
          Scope
        </Link>
        {company && <> › {company.company_name}</>} › {title}
      </nav>
      <h1 className="font-display text-2xl font-bold tracking-[-0.015em] sm:text-3xl">{title}</h1>
      <p className="text-ink-2">
        {description}
        {snapshot.data && <span className="text-ink-3"> · Data as of {formatDate(snapshot.data.as_of)}</span>}
      </p>
    </header>
  );
}

export function Layout() {
  const { closeDrill, closeHelp } = useShell();
  const source = useDataSource();
  const location = useLocation();
  useEffect(() => {
    closeDrill();
    closeHelp();
  }, [location.pathname, closeDrill, closeHelp]);
  return (
    <div className="flex h-dvh flex-col">
      <TopBar />
      <MobileTabs />
      {source.kind === "demo" && <DemoBanner />}
      <div className="flex min-h-0 flex-1">
        <SideNav />
        <div className="flex min-w-0 flex-1 flex-col">
          <main className="flex-1 overflow-y-auto px-4 py-5 sm:px-6">
            <div className="mx-auto flex max-w-6xl flex-col gap-5">
              <Outlet />
            </div>
          </main>
          <DrillPanel />
          <div className="safe-bottom" />
        </div>
        <HelpPanel />
      </div>
    </div>
  );
}
