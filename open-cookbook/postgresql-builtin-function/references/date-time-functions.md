# PostgreSQL Date and Time Functions

## Observed Owner Neighborhood

- High-frequency observed pattern: timestamp and current-time behavior clusters in `src/backend/utils/adt/timestamp.c`.
- Medium-frequency observed signal: date-only behavior can involve `src/backend/utils/adt/date.c`.
- Weak signal: older or specialized time files appear only for narrow compatibility paths and should be inspected after the common timestamp/date owners.

## Implementation Playbook

1. Search `timestamp.c` for the SQL name and related wrapper family.
2. For current-time functions such as statement, transaction, or clock timestamp behavior, reuse the existing current-time wrapper style.
3. For interval normalization or `make_*` functions, search nearby constructors and interval helpers before writing new parsing code.
4. For date-only functions, inspect `date.c` after confirming that `timestamp.c` does not own the helper.
5. Treat catalog or `builtins.h` markers as follow-up signals after the helper symbol and result type are settled.
6. For already implemented current-time wrappers, confirm the wrapper, declaration, and catalog entry, then run the smallest relevant regression or SQL check before finishing.
7. When a current-time helper exists but the SQL-callable catalog entry is missing, add only the missing local catalog line; preserve neighboring spacing and do not rewrite the catalog file.

## Repeated Successful Edit Shapes

- Current-statement timestamp repairs reused the current-statement provider and returned the existing timestamp type through the local wrapper convention.
- `date_trunc`, `date_part`, and interval repairs stayed near timestamp or interval helper families rather than creating standalone SQL bodies.
- `make_date`, `make_time`, and related constructors required matching local range checks and result construction patterns.

## Minimal Edit Unit

- Usually edit together: one wrapper or helper body in `timestamp.c` or `date.c`.
- Sometimes edit together: function-manager or catalog exposure if the helper exists but SQL lookup remains unresolved.
- For catalog-only current-time repairs: a one-line catalog insertion next to neighboring timestamp functions is the preferred semantic patch shape.
- Avoid moving wrappers or reformatting large file sections when a local semantic repair is sufficient.

## Avoid

- Do not implement current-time functions as independent clock logic when an existing timestamp provider is already used nearby.
- Do not edit catalog files before checking whether the backend helper is already present.
- Do not ignore interval and timestamp range checks copied by neighboring functions.
- Prefer validation against the live owner file, catalog entry, and current tests over unrelated historical diffs.
