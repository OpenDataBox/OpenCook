---
name: duckdb-builtin-function
description: Implement or repair DuckDB built-in SQL functions in this repository. Use when the task asks to add, expose, restore, port, or debug a DuckDB numeric, date/time, interval, array, list, text, bitstring, blob, utility, ScalarFunction, ScalarFunctionSet, generated metadata, or SQL-callable built-in function.
---

# DuckDB Built-in Function

Follow this corpus-derived workflow for DuckDB built-in function work.

1. Read `references/entrypoints.md` first.
2. Infer one function family from the task wording, SQL name, and any prompt file path.
3. Load exactly one family reference before repository inspection: `math-and-numeric.md`, `date-part-and-interval.md`, `array-and-list.md`, or `text-and-misc.md`.
4. Inspect the live repository before editing. Treat all generation and registration guidance as observed corpus patterns that must be confirmed against the current source tree.
5. Search for the exact SQL name, the neighboring operator struct, and the neighboring `ScalarFunction` or `ScalarFunctionSet` factory before writing code.
6. Prefer repairing the existing operator and factory path. Successful repairs usually changed one kernel, one factory, or one missing include before considering generated metadata.
7. If the live repository already contains the operator or alias, the factory/declaration path, and the local macro-list or metadata registration marker, run the smallest relevant SQL or unit verification. If it passes, finish without making a duplicate change.
8. Load `references/failure-patterns.md` when compilation reports missing includes, unknown function types, incomplete metadata, empty tests, or a kernel that is implemented but still not SQL-visible.
