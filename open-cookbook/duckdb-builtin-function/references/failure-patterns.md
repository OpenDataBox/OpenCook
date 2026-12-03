# DuckDB Failure Patterns

## Repeated Wrong Moves

- Editing only the kernel and not the `ScalarFunction` or `ScalarFunctionSet` factory left functions implemented but not SQL-visible.
- Treating an existing operator, factory method, or `functions.json` entry as sufficient evidence of SQL visibility missed cases where the live `function_list.cpp` macro entry was absent.
- Updating metadata before understanding the owner source file produced noisy generated-path edits.
- Continuing broad implementation searches after a one-line callability repair consumed steps without improving the patch.
- Omitting `BaseScalarFunction::SetReturnsError` for throwing functions caused behavior mismatches when neighboring functions marked errors.
- Missing includes or type visibility caused compile failures even when the kernel logic was close.
- Treating `No tests ran` or a mismatched test filter as validation hid incomplete implementation work.
- Continuing unrelated generated-metadata searches after an alias, operator, and factory were already evidenced did not improve validation of the implementation.

## Repeated Diagnostic Symptoms

- Unknown `ScalarFunction`, `ScalarFunctionSet`, or function-class diagnostics usually indicate a missing include or owner-file visibility issue.
- Test failures in numeric suites often indicate domain, NaN, infinity, or error-return behavior drift.
- Test failures in date-part or interval suites often indicate an incomplete dispatcher/factory pair.
- Array/list failures often indicate missing shape validation, incomplete factory registration, or metadata mismatch in generated subtrees.
- Empty test output means the selected filter did not exercise the function; it is not evidence of correctness.

## Recovery Checklist

1. Reopen the owner file selected by `entrypoints.md`.
2. Confirm the exact SQL name, neighboring operator, and local factory path.
3. Repair includes or type visibility before widening the patch.
4. For SQL-callability repairs, confirm the matching `DUCKDB_SCALAR_FUNCTION*` or aggregate macro entry in the live function-list file before calling the task complete.
5. If the callability macro entry was the only missing element and the owner factory already exists, run the smallest relevant verification before finishing.
6. Confirm whether the owner subtree is generated before editing `functions.json`, `function_list.cpp`, or `generate_functions.py`.
7. Re-run the smallest relevant DuckDB test target with a filter that actually matches a test.
8. If the live owner and the function-list entry already prove the alias or factory is complete, verify the behavior with the smallest relevant SQL or unit check before finishing.
