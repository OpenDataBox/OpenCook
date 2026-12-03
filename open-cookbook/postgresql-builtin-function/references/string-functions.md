# PostgreSQL String Functions

## Observed Owner Neighborhood

- High-frequency observed pattern: `src/backend/utils/adt/varlena.c` owns many text and varlena helpers such as concatenation, substring, length, and encoding-sensitive behavior.
- High-frequency observed pattern: `src/backend/utils/adt/oracle_compat.c` owns compatibility-style string helpers such as padding, trimming, case conversion, and character helpers.
- Medium-frequency observed signal: regexp, quote, varbit, varchar, range, and multibyte utility files appear for specialized string behavior.

## Implementation Playbook

1. Search the likely owner file for the SQL name and a nearby C function with the same argument and result shape.
2. Reuse the local `PG_FUNCTION_ARGS` wrapper style, text or varlena access pattern, memory-allocation convention, and error policy already used nearby.
3. For compatibility helpers, prefer the existing `oracle_compat.c` family before adding new code in `varlena.c`.
4. For regexp or quote functions, move to the specialized owner only when the SQL name or neighboring functions clearly point there.
5. Defer catalog or `builtins.h` edits until the helper symbol is stable.

## Repeated Successful Edit Shapes

- Concatenation-style repairs stayed in `varlena.c` and made small local semantic edits.
- Padding, trimming, case conversion, ASCII, and character repairs stayed in `oracle_compat.c` and reused local helper flow.
- Regex functions stayed near existing regexp helpers instead of adding general-purpose string code.

## Minimal Edit Unit

- Usually edit together: one backend helper body and any immediately adjacent local helper it requires.
- Sometimes edit together: symbol exposure or catalog wiring, but only after confirming the implementation symbol.
- Avoid full-file formatting changes; PostgreSQL corpus patches were frequently contaminated by formatting-only diffs.

## Avoid

- Do not rewrite an entire ADT file to change one string helper.
- Do not edit catalog entries before confirming the exact C symbol and argument convention.
- Do not implement text behavior without checking neighboring multibyte or varlena semantics.
