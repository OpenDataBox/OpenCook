---
name: postgresql-builtin-function
description: Implement or repair PostgreSQL built-in SQL functions in this repository. Use when the task asks to add, expose, restore, port, or debug a PostgreSQL string, math, JSON, date/time, aggregate, window, or SQL-callable backend function, especially when edits may involve src/backend/utils/adt, src/backend/executor/nodeAgg.c, builtins.h, pg_proc.h, DATA(insert), PG_FUNCTION_INFO_V1, fmgr, or pg_aggregate.h.
---

# PostgreSQL Built-in Function

Follow this corpus-derived workflow for PostgreSQL built-in function work.

1. Read `references/entrypoints.md` first.
2. Infer one function family from the task wording, SQL name, and any prompt file path.
3. Load exactly one family reference before repository inspection: `string-functions.md`, `math-functions.md`, `json-functions.md`, `date-time-functions.md`, or `aggregate-functions.md`.
4. Inspect the live repository before editing. Treat all registration markers as observed signals, not universal PostgreSQL rules.
5. Start with the implementation-file cluster for the family. Search the exact SQL name, the likely C symbol, and the nearest existing helper before touching catalog or header files.
6. Only inspect `builtins.h`, `pg_proc.h`, `DATA(insert)`, `PG_FUNCTION_INFO_V1`, `fmgr`, or `pg_aggregate.h` after the implementation symbol and owner file are understood.
7. If the live repository already contains the backend helper, required declaration, and SQL-visible catalog entry for the requested function, run the smallest relevant verification. If it passes, finish without making a duplicate change.
8. Load `references/failure-patterns.md` when a patch becomes formatting-heavy, when catalog wiring is attempted before implementation, or when compile/test output reports undefined symbols or regression diffs.
