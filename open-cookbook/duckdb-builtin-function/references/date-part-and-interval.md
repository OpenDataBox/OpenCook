# DuckDB Date, Time, and Interval Functions

## Observed Owner Neighborhood

- High-frequency observed pattern: date-part tasks cluster in `extension/core_functions/scalar/date/date_part.cpp`.
- Medium-frequency observed signal: date-part behavior may require checking `date_diff.cpp` or `date_trunc.cpp` after the owner dispatcher is understood.
- High-frequency observed pattern: interval constructors cluster in `extension/core_functions/scalar/date/to_interval.cpp`.
- Medium-frequency observed signal: interval constructor declarations can appear in `src/include/duckdb/function/to_interval.hpp` or related date-function headers.
- High-frequency observed pattern: date and interval factories use `ScalarFunctionSet`, and throwing interval/date kernels often use `BaseScalarFunction::SetReturnsError`.

## Implementation Playbook

1. For date-part tasks, extend or repair the existing date-part dispatcher and validation path.
2. For interval-constructor tasks, add or repair the operator that constructs `interval_t`, then connect it to the existing interval factory.
3. Keep overload registration in the same `ScalarFunctionSet` style as neighboring date or interval functions.
4. For SQL-callability repairs, confirm that the function is present in the core function list or equivalent extension entry after the operator, factory, and declaration are found.
5. Check related `date_diff.cpp` or `date_trunc.cpp` only when the same date part appears in those families.
6. Add `SetReturnsError` when the local family throws for invalid ranges and neighboring functions mark that behavior.
7. If the interval operator, factory, declaration, and SQL-visible function-list entry already exist, run a targeted SQL or unit check and finish without modifying unrelated generated files when it passes.

## Repeated Successful Edit Shapes

- Calendar-field and date-part repairs stayed near the date-part dispatcher.
- Interval-constructor repairs stayed in `to_interval.cpp`, filled the correct `interval_t` field, and reconnected the existing factory.
- Interval constructor repairs paired the `to_interval.cpp` operator/factory with the local declaration and a short SQL-visible function-list check when callability was in question.
- Timestamp extraction repairs reused the date-part path rather than adding unrelated string or numeric logic.

## Minimal Edit Unit

- Usually edit together: one date-part or interval operator plus one factory/dispatcher entry.
- For callability-only repairs: one missing function-list or extension-entry line may be the only semantic edit after the operator and declaration are confirmed.
- Sometimes edit together: a related `date_diff` or `date_trunc` mapping if the same part must be recognized there.
- Rarely edit together: generated metadata unless the live subtree proves the function is generated.

## Avoid

- Do not split a date-part task into unrelated files when the existing dispatcher already owns the behavior.
- Do not add an interval operator without reconnecting the factory path.
- Do not call an interval constructor complete until the SQL-visible function-list or extension entry has also been checked.
- Do not widen into generated metadata before the owner implementation is correct.
- Do not keep searching after the operator, factory, declaration, and SQL-visible function-list entry all exist for the requested interval constructor.
