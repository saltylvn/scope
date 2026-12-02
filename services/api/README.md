# API function (build plan 3.7)

One Lambda function behind a function URL, reached only through CloudFront (origin access
control). It checks the Cognito access token sent in the `X-Scope-Token` header, reads the
person's role from their Cognito group, and serves small JSON files and short-lived links to the
marts. The browser then loads the marts into DuckDB-Wasm itself, so the API stays tiny.

| Route | Who | Returns |
|---|---|---|
| `GET /api/config` | anyone | sign-in settings (pool, client id, sign-in domain) |
| `GET /api/me` | signed in | id, email, role |
| `GET /api/companies`, `/api/metrics`, `/api/snapshot` | signed in | the app's JSON files |
| `GET /api/marts` | signed in | a pre-signed link per mart, valid 5 minutes |
| `GET /api/health` | owner, lead | latest run of each pipeline step, this month's runs |
| `GET /api/admin/users` | owner | people and roles |

Why `X-Scope-Token` and not `Authorization`: CloudFront's origin access control signs each
request to the function with its own `Authorization` header.
