---
name: sqlite-builtin-function
description: Implement or repair SQLite built-in SQL functions in this repository. Use when the task asks to add, expose, restore, port, or debug a SQLite core, JSON, date/time, aggregate, or SQL-callable built-in function, especially when edits may involve src/func.c, src/json.c, src/date.c, sqlite3RegisterBuiltinFunctions, sqlite3RegisterDateTimeFunctions, FUNCTION, JFUNCTION, MFUNCTION, VFUNCTION, DFUNCTION, or WAGGREGATE.
---

# SQLite Built-in Function

Follow this corpus-derived workflow for SQLite built-in function work.

1. Read `references/entrypoints.md` first.
2. Infer one function family from the task wording, the requested SQL name, and any prompt file path.
3. Load exactly one family reference before repository inspection: `core-functions.md`, `json-functions.md`, `date-time-functions.md`, or `aggregate-functions.md`.
4. Inspect the live repository before editing. Treat all file and registration guidance as observed corpus patterns that must be confirmed against the current source tree.
5. Search for the exact SQL function name, the likely C helper symbol, and the neighboring registration macro before writing code.
6. Implement the owner-file helper and the SQL-visible registration as one unit of work; do not leave either side half-complete.
7. If the live repository already contains the owner helper, the SQL-visible registration, and any required companion functions for the selected family, run the smallest relevant verification. If it passes, finish without making a duplicate change.
8. Load `references/failure-patterns.md` when the task is ambiguous, when a compiler error mentions an undeclared function, when a duplicate symbol appears, or when a patch starts touching generated files or build artifacts.
