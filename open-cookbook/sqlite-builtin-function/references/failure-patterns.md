# SQLite Failure Patterns

## Repeated Wrong Moves

- Registering a helper before the symbol exists caused undeclared-symbol compile errors in generated amalgamation output.
- Duplicating existing local helper names caused redefinition errors, especially in date/time code.
- Editing generated artifacts, including `sqlite3.c`, build outputs, and unrelated `ext/lsm1` files, produced noisy patches without improving the source implementation.
- Treating generated source copies or amalgamation output as authoritative made agents miss the real root `src/...` registration gap.
- Guessing SQLite registration macro fields made a function SQL-visible with the wrong behavior. Function-private arguments and flags must be preserved from the macro definition and neighboring entry.
- Running only broad test suites after a one-line registration repair obscured the most relevant validation signal.
- Routing JSON functions to the generic core table missed the `src/json.c` owner-file pattern and the `JFUNCTION` registration path.
- Routing date/time functions to `src/func.c` missed the `src/date.c` owner-file pattern and the `sqlite3RegisterDateTimeFunctions` path.
- Adding aggregate registration without the matching step/finalize and window-support shape left the SQL-visible entry incomplete.
- Continuing unrelated build-artifact exploration after helper and registration evidence was already present added noise without validating behavior.

## Repeated Diagnostic Symptoms

- `undeclared` helper diagnostics usually mean the registration entry points to the wrong symbol or the helper was added in the wrong file.
- `redefinition` diagnostics usually mean the helper already exists; inspect the live owner file before adding a second implementation.
- Broad `func` test failures after scalar edits usually indicate NULL, arity, UTF-8 character counting, or error-result policy drift.
- Date/time failures often indicate that the patch bypassed the local `DateTime` parse-and-compute flow.

## Recovery Checklist

1. Reopen the owner file selected by `entrypoints.md`.
2. Confirm the exact SQL name is present or absent in the tracked root owner path, not in generated source copies.
3. Confirm the helper symbol used by the registration row exists in the same owner family.
4. For registration-only repairs, confirm that the macro arguments match the intended helper-private argument and flag semantics.
5. Remove edits to generated artifacts from the reasoning path.
6. Re-run only the smallest relevant SQLite verification available in the live repository before widening the patch.
7. For registration-only repairs, a focused owner-row check plus helper evidence is usually sufficient when no compiler or runtime diagnostic remains.
8. When the targeted verification passes, finish without making duplicate changes or exploring unrelated subsystems.
