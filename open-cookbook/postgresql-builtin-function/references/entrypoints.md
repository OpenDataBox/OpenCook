# PostgreSQL Built-in Function Entrypoints

## Route the Task

- Use `references/string-functions.md` for text, varlena, character, regexp, quote, bit-string, and compatibility string behavior.
- Use `references/math-functions.md` for floating-point, numeric, integer, random, trigonometric, logarithmic, rounding, and arithmetic behavior.
- Use `references/json-functions.md` for JSON or JSONB construction, iteration, extraction, population, and pretty-printing behavior.
- Use `references/date-time-functions.md` for timestamp, date, interval, current-time, time-zone, and `make_*` behavior.
- Use `references/aggregate-functions.md` for aggregate execution, ordered-set behavior, regression aggregates, window-rank behavior, and aggregate state handling.

## Implementation Entrypoints

- High-frequency observed pattern: math functions cluster in `src/backend/utils/adt/float.c` and `src/backend/utils/adt/numeric.c`; integer variants may also require `src/backend/utils/adt/int.c` or `src/backend/utils/adt/int8.c`.
- High-frequency observed pattern: string functions cluster in `src/backend/utils/adt/varlena.c` and `src/backend/utils/adt/oracle_compat.c`.
- Medium-frequency observed signal: string-adjacent work may involve `src/backend/utils/adt/regexp.c`, `quote.c`, `varbit.c`, `varchar.c`, or multibyte utilities after the owner path is clear.
- High-frequency observed pattern: JSON processing clusters in `src/backend/utils/adt/jsonfuncs.c` and JSON construction or conversion clusters in `src/backend/utils/adt/json.c`.
- High-frequency observed pattern: date/time functions cluster in `src/backend/utils/adt/timestamp.c`; date-only behavior may involve `src/backend/utils/adt/date.c`.
- High-frequency observed pattern: aggregate execution tasks cluster in `src/backend/executor/nodeAgg.c`; window-related aggregate behavior may involve `src/backend/utils/adt/windowfuncs.c`.

## Registration-Related Signals

- Medium-frequency observed signal: `fmgr` appeared with many successful implementation clusters.
- Medium-frequency observed signal: `builtins.h` and `PG_FUNCTION_INFO_V1` appeared as symbol-exposure or function-manager signals in some patches.
- Medium-frequency observed signal: `pg_proc.h` and `DATA(insert)` appeared in catalog-related patches, especially for SQL-visible functions.
- Weak signal: `pg_aggregate.h` appeared only for a small set of aggregate-related patches.
- Important boundary: these markers are corpus-observed signals. They are not a rule to edit catalogs first.
- Stop condition: if the implementation helper, any required header declaration, and the live catalog entry are already present, do not keep searching for every registration marker. In older PostgreSQL-style source trees, a local `PG_FUNCTION_INFO_V1` marker may be absent even when the built-in is already wired correctly.

## File Selection Procedure

1. Start from the prompt file path when provided.
2. If no file is provided, route by family and SQL name using the clusters above.
3. Search the implementation cluster for the exact SQL name and likely C symbol.
4. Reuse the nearest existing backend helper or wrapper pattern.
5. Inspect registration-related files only if the implementation exists but the SQL function remains unresolved, or if the live repository already uses those files for neighboring entries.
6. If a searched registration marker has zero local matches, treat it as absent from this source style and return to the owner-file evidence instead of spending more steps on that marker.
