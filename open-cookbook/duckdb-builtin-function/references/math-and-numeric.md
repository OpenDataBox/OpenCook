# DuckDB Math and Numeric Functions

## Observed Owner Neighborhood

- High-frequency observed pattern: numeric kernels are implemented in `extension/core_functions/scalar/math/numeric.cpp`.
- Medium-frequency observed signal: arithmetic operator behavior can be owned by `src/function/scalar/operator/arithmetic.cpp` or a neighboring operator file.
- High-frequency observed pattern: `ScalarFunctionSet` wiring appears with numeric SQL visibility.
- High-frequency observed pattern: functions that throw on invalid input often use `BaseScalarFunction::SetReturnsError` when the neighboring family does so.

## Implementation Playbook

1. Search the owner file for the SQL name, related aliases, and the nearest operator struct.
2. Repair or add the operator struct or templated executor in the owner file.
3. Wire the operator into the existing `ScalarFunction` or `ScalarFunctionSet` factory used by neighboring functions.
4. Mirror neighboring domain checks for NaN, infinity, overflow, and invalid numeric input.
5. Apply `BaseScalarFunction::SetReturnsError` only when the function can throw and the local factory uses that convention.
6. For callability repairs, confirm the matching macro-family entry in `src/function/function_list.cpp` or `extension/core_functions/function_list.cpp`; a correct numeric factory alone does not prove SQL visibility.
7. After restoring a missing callability macro entry, confirm the existing operator and factory and run the smallest relevant verification; widen the patch only when a concrete failing diagnostic requires it.
8. Inspect metadata only after confirming that the numeric owner is in a generated-function subtree.

## Repeated Successful Edit Shapes

- Arithmetic operator repairs stayed in the arithmetic dispatch path and reused the existing overload structure.
- Trigonometric and logarithmic repairs stayed in `numeric.cpp` and repaired the operator/factory pair.
- Invalid-input repairs succeeded when the throwing kernel and `SetReturnsError` behavior matched the local family.

## Minimal Edit Unit

- Usually edit together: one operator or executor plus one factory entry.
- For callability-only repairs: one `DUCKDB_SCALAR_FUNCTION*` or function-set macro entry may be the whole semantic patch when the operator and factory already exist.
- Sometimes edit together: a missing include needed by the owner file.
- Rarely edit together: generation metadata; require live subtree evidence first.

## Avoid

- Do not create a second dispatch layer when the owner file already has an overload factory.
- Do not conclude that a numeric function is SQL-callable from `functions.json` or a factory method alone; verify the live function-list macro entry.
- Do not leave a throwing numeric kernel unmarked when the neighboring factory marks throwing functions.
- Do not treat empty or mismatched test output as proof that the implementation is complete.
- Do not continue broad source searches after a callability-only patch has restored the macro entry and the owner factory already exists.
