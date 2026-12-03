# Phase 2 review — Public demo, version 1 (code complete, not yet live)

**Dates:** 2026-12-02 → 2026-12-02 · **Pull requests:** [saltylvn/scope#13](https://github.com/saltylvn/scope/pull/13) (Phases 0–2 together, because this build session could push to one branch only)

## What was built

The public demo app in React, querying the Phase 1 marts in the visitor's browser with DuckDB-Wasm, and the infrastructure and workflow to host it on S3 and CloudFront. The code is finished and tested. **It is not deployed:** hosting waits on owner tasks 0.1 and 0.2 (the AWS account and budgets), then `cdk deploy ScopeWeb`, the switch to CloudFront's flat-rate Free plan, and the GitHub deploy role (0.6). Steps: [`docs/runbooks/web.md`](../runbooks/web.md).

- **Screens:** Overview (pace against goal and the insight headlines), Pipeline, Leads, Clients, Architecture.
- **Layout familiar to AWS users, styled like Atlas:** dark top bar with a company switcher, side menu (tabs on phones), breadcrumbs, a help panel with each metric's definition and SQL, and a split panel listing the records behind any number.
- **Apple first** (owner): built and tested for Safari on iPhone, iPad and Mac, and also for Chrome, Android and Firefox. Follows the device's light or dark setting.

## Acceptance checks

| Task | Check | Evidence |
|---|---|---|
| 2.1 App shell | Loads in under 3 seconds on a cold cache | **Partly.** App shell is ~124 KB gzipped; headline numbers paint from `snapshot.json` before the database loads. Measure on CloudFront once deployed |
| 2.2 DataSource + DuckDB-Wasm | Works in Chrome, Safari, and Firefox | CI `e2e` job: Playwright on iPhone, iPad and Mac (WebKit), Chrome, Android Chrome, Firefox, all green. Check on a real iPhone once live |
| 2.3 Screens | Numbers match the Phase 1 tests | `src/data/duckdb.node.test.ts`: all 14 metrics, all three companies, DuckDB-Wasm vs the Python snapshot; `e2e` checks drill-down counts in every browser |
| 2.4 Drill-down | Clicking a figure lists its rows | `src/App.test.tsx`, `e2e/demo.spec.ts` |
| 2.5 CDK web stack | Site reachable over HTTPS; bucket not publicly readable | **Code only.** `infra/test/web-stack.test.ts` checks the private bucket, OAC, HTTPS redirect, SPA fallback, approved services. Reachability after deploy |
| 2.6 Deploy workflow | Push to `main` updates the demo | **Code only.** `.github/workflows/deploy.yml` runs once `AWS_DEPLOY_ROLE_ARN` is set |
| 2.7 Architecture page | Page renders | `src/App.test.tsx`, `e2e/demo.spec.ts` |

Every text colour is checked against WCAG AA in both themes by `src/lib/contrast.test.ts`, which reads the stylesheet.

## What was verified

- **DuckDB-Wasm 1.33.1-dev57.0 bundles neither the Parquet nor the ICU extension;** it downloads them from extensions.duckdb.org at run time. Found by running the engine in Node, where the download hung.
- CloudFront's flat-rate plans are chosen in the console (for a new distribution or by switching an existing one), not in CloudFormation (AWS docs, 2026-12-02).
- The engine is 36 MB (8 MB gzipped). CloudFront compresses only files under 10 MB.

## What surprised us

- **The browser database could not read Parquet.** Rather than depend on a third-party host at run time, the pipeline now also writes each mart as an Arrow IPC file, which the core engine reads, and stores timestamps as plain UTC so no time-zone extension is needed. Extension downloads are switched off. The lake keeps Parquet.
- **Money differed by a cent** between DuckDB-Wasm and Python on one company: the two engines add floating-point amounts in a different order. The parity test allows one cent for money and nothing for counts or rates.
- **iPad Safari zooms into small form fields too.** The first WebKit run in CI caught that the 16 px rule applied only to narrow screens; it now applies to every touch screen.
- **Styling moved three times in one session**, which is the point of keeping colours in tokens: the Nitro UI influence and the return to Atlas's fonts were each one stylesheet change plus the brand guide.

## Cost

$0. Nothing was deployed. GitHub Actions minutes are free for a public repository.

## What I built and why (owner's note)

*To be written by the owner.*

## Looking ahead

- **First paint is fast by design:** headline numbers come from a snapshot made by the same metric catalogue; DuckDB loads only for tables and drill-downs. Keep this when the client `DataSource` arrives (3.8).
- **A content security policy is not set yet.** The managed security-headers policy adds HSTS, nosniff and frame-deny. A CSP needs a custom response-headers policy (a new resource type, so the owner's approval) and must allow `wasm-unsafe-eval` and the theme script's hash.
- **Old hashed assets stay in the bucket** after each deploy so open pages keep working. A few MB per deploy; prune if it ever matters.
- **Risks moved:** R7 (DuckDB-Wasm) is now about engine size and extensions, both handled. New watch item: Playwright's WebKit is close to Safari but not identical, so each release gets a real-iPhone check.

## Next

Phase 3: the backend core, as code and local tests only until the owner's account exists.
