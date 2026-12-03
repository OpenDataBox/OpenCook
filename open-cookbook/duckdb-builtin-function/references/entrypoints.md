# DuckDB Built-in Function Entrypoints

## Route the Task

- Use `references/math-and-numeric.md` for arithmetic, trigonometric, logarithmic, rounding, numeric conversion, and operator arithmetic behavior.
- Use `references/date-part-and-interval.md` for date parts, `date_diff`, `date_trunc`, interval constructors, timestamp extraction, and calendar-name behavior.
- Use `references/array-and-list.md` for array kernels, list kernels, vector similarity, dot product, distance, and nested-list behavior.
- Use `references/text-and-misc.md` for string, bitstring, blob, sequence, random, UUID, generic, and utility behavior.

## Implementation Entrypoints

- High-frequency observed pattern: numeric functions cluster in `extension/core_functions/scalar/math/numeric.cpp`.
- Medium-frequency observed signal: arithmetic operators can involve `src/function/scalar/operator/arithmetic.cpp` or related operator files.
- High-frequency observed pattern: date-part behavior clusters in `extension/core_functions/scalar/date/date_part.cpp`, with related checks in `date_diff.cpp` or `date_trunc.cpp`.
- High-frequency observed pattern: interval constructors cluster in `extension/core_functions/scalar/date/to_interval.cpp`.
- Medium-frequency observed signal: interval constructor declarations can appear in `src/include/duckdb/function/to_interval.hpp` or related date-function headers after the owner implementation is understood.
- High-frequency observed pattern: array functions cluster in `extension/core_functions/scalar/array/array_functions.cpp`.
- High-frequency observed pattern: list distance and dot-product behavior clusters in `extension/core_functions/scalar/list/list_distance.cpp`.
- Medium-frequency observed signal: list function declarations or alias-only SQL names can appear in `extension/core_functions/include/core_functions/scalar/list_functions.hpp`; use this as a companion signal after checking the owner kernel.
- Medium-frequency observed signal: string and utility behavior appears in `src/function/scalar/string/...`, `extension/core_functions/scalar/string/...`, `extension/core_functions/scalar/bit/bitstring.cpp`, `extension/core_functions/scalar/random/random.cpp`, and sequence files.

## Registration and Generation Signals

- High-frequency observed pattern: `ScalarFunctionSet` and `ScalarFunction` factory wiring are the usual SQL-visible path.
- High-frequency observed pattern: exception-throwing scalar functions often require `BaseScalarFunction::SetReturnsError` when neighboring functions use it.
- Medium-frequency observed signal: `functions.json`, `src/function/function_list.cpp`, `extension/core_functions/function_list.cpp`, and `scripts/generate_functions.py` appear for generated-function paths.
- Medium-frequency observed signal: macro-family traces such as `DUCKDB_SCALAR_FUNCTION` and `DUCKDB_AGGREGATE_FUNCTION` appear in generated registration paths.
- For callability repairs, do not stop at the kernel, factory method, or `functions.json`. Confirm the corresponding macro-family entry in the live `function_list.cpp` owner before deciding that the SQL-visible path is complete.

## File Selection Procedure

1. Start from the prompt file path if provided.
2. Decide whether the owner lives under `extension/core_functions/...` or `src/function/scalar/...`.
3. Search the owner file for the exact SQL name and neighboring factory.
4. Implement or repair the operator/kernel first.
5. Repair the local `ScalarFunction` or `ScalarFunctionSet` factory next.
6. When the task is a callability or SQL-visibility repair, inspect `src/function/function_list.cpp` and `extension/core_functions/function_list.cpp` for the matching `DUCKDB_SCALAR_FUNCTION*` or aggregate macro entry.
7. If the kernel, factory or alias target, and macro-list entry are all present after a callability repair, run the smallest relevant verification; inspect other metadata or tests when a concrete compiler or runtime error points there.
8. Inspect metadata or generation files only when the owner subtree is generated or neighboring successful cases in the same subtree require it.
9. If the function is already implemented as an alias or existing factory entry, stop only after confirming the alias target and the SQL-visible macro-list path.
