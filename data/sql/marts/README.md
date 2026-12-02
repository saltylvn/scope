# Marts

Small summary tables the web app downloads whole (each under 5 MB). The runner
(`services/pipeline/scope_pipeline/transform.py`) runs these files in name order; the
`NN_` prefix sets the order and is dropped from the table name. Each file is one `SELECT`
over the curated tables and earlier marts.

Every mart is computed as of `meta.as_of` (the build date). "Now" is the end of that day, UTC.

Marts are created in the `marts` schema, so a mart may share a curated table's name
(`marts.deals` is not `deals`). The search path is `main, marts`: an unqualified name finds a
curated table first, then a mart.

Money in marts is `DOUBLE`, not `DECIMAL`: the browser reads marts through Apache Arrow, where
doubles arrive as plain numbers. Curated tables keep exact decimals.
