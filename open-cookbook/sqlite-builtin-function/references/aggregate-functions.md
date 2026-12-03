# SQLite Aggregate Functions

## Observed Owner Neighborhood

- High-frequency observed pattern: general aggregate behavior is implemented in `src/func.c`.
- High-frequency observed pattern: SQL visibility uses `WAGGREGATE` in `sqlite3RegisterBuiltinFunctions` for aggregate or window-aware aggregate entries.
- Weak signal: `src/sqliteInt.h` appears only when shared aggregate state or declarations must be visible beyond the owner file.

## Implementation Playbook

1. Search `src/func.c` for the aggregate SQL name and for a related aggregate family such as `group_concat`, `sum`, `avg`, `count`, or statistical aggregates.
2. Identify the state structure, step function, finalize function, and any window support functions used by the neighboring aggregate.
3. If the requested aggregate is an alias or close relative, repair the existing helper family rather than creating a second implementation.
4. If the aggregate needs state, keep the state struct and step/finalize helpers local unless the live code requires broader visibility.
5. Add or repair the `WAGGREGATE` entry only after step and finalize symbols are stable.
6. For window-aware aggregates, verify inverse and value functions when the neighboring family provides them.

## Repeated Successful Edit Shapes

- Compatibility aggregate repairs reused the closest existing aggregate helper family and preserved the window-support shape instead of adding a duplicate aggregate stack.
- Statistical aggregate repairs added a local aggregate state struct, a step function that skips NULL rows, a finalize function that returns NULL for insufficient state, and a matching `WAGGREGATE` row.
- Existing aggregate repairs kept implementation and registration in `src/func.c` rather than widening into unrelated files.

## Minimal Edit Unit

- Usually edit together: local state struct, step helper, finalize helper, and one `WAGGREGATE` row.
- Sometimes edit together: inverse and value helpers when the aggregate is window-aware.
- Rarely edit together: shared headers; require live-repository proof before adding declarations.

## Avoid

- Do not add an aggregate SQL entry that points to scalar helper signatures.
- Do not implement a compatibility aggregate separately when a local aggregate family already owns the same behavior.
- Do not omit inverse or value support when the neighboring aggregate family is explicitly window-aware.
