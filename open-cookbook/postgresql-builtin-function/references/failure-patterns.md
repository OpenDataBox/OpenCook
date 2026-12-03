# PostgreSQL Failure Patterns

## Repeated Wrong Moves

- Editing catalog or function-manager files before identifying the backend helper caused unresolved symbol and compile failures.
- Chasing every registration marker after the owner helper was already present wasted steps; `PG_FUNCTION_INFO_V1` is an observed signal, not a required marker in every PostgreSQL source style.
- Keeping full-file formatting changes from successful-looking patches obscured the real semantic edit and created unnecessary risk.
- Replacing a large catalog block to restore one missing SQL-visible entry created formatting-only churn; prefer a single-line insertion anchored by neighboring entries.
- Implementing only one overload family for math functions missed sibling float, numeric, integer, or int8 variants.
- Treating JSON catalog markers as universal rules led to catalog-first patches while the real owner file was `jsonfuncs.c` or `json.c`.
- Treating aggregate tasks as new scalar functions missed the observed `nodeAgg.c` and `windowfuncs.c` execution-path clusters.
- Continuing into unrelated history or infrastructure searches after owner-file, declaration, and catalog evidence were already present did not add semantic validation.

## Repeated Diagnostic Symptoms

- Undefined-symbol diagnostics usually mean the catalog or function-manager entry names a helper that does not exist under the expected signature.
- Regression diffs in `strings` usually indicate text, encoding, or compatibility behavior drift.
- Regression diffs in `arrays` can appear when aggregate or array helper behavior changes outside the intended scope.
- Regression diffs in `window` usually indicate aggregate/window interaction changes rather than a missing SQL wrapper alone.
- Widespread compile output unrelated to the edited family should be separated from the local semantic failure before widening the patch.

## Recovery Checklist

1. Drop formatting-only reasoning and reduce the patch to semantic changes.
2. Reopen the implementation owner file selected by `entrypoints.md`.
3. Confirm that the backend helper exists with the expected PostgreSQL function signature.
4. If only one catalog entry is missing, insert that one line without changing surrounding whitespace.
5. Only then inspect `builtins.h`, `pg_proc.h`, `DATA(insert)`, `PG_FUNCTION_INFO_V1`, `fmgr`, or `pg_aggregate.h`.
6. Run the smallest family-relevant regression target available before escalating to broader tests.
7. If the owner helper, header declaration, and catalog entry are all present, call the task complete instead of continuing marker searches.
8. Do not use git-history exploration as a substitute for live source evidence.
