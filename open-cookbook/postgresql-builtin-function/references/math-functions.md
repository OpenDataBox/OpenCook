# PostgreSQL Math Functions

## Observed Owner Neighborhood

- High-frequency observed pattern: floating-point math clusters in `src/backend/utils/adt/float.c`.
- High-frequency observed pattern: exact numeric math clusters in `src/backend/utils/adt/numeric.c`.
- Medium-frequency observed signal: integer variants can require `src/backend/utils/adt/int.c` and `src/backend/utils/adt/int8.c`.
- Weak signal: specialized types may lead to smaller ADT files, but only after the common float/numeric cluster has been checked.

## Implementation Playbook

1. Search `float.c` and `numeric.c` for the SQL name, related aliases, and neighboring functions with the same domain.
2. Determine whether the SQL function has float, numeric, integer, or mixed overloads; corpus repairs often touched more than one numeric owner file.
3. Repair the implementation in each owner file whose overload family already exists.
4. Follow neighboring overflow, domain-error, NaN, infinity, and NULL behavior rather than inventing new policy.
5. Inspect `builtins.h`, `pg_proc.h`, `DATA(insert)`, or `PG_FUNCTION_INFO_V1` only after helper symbols are stable or when neighboring overloads prove catalog wiring is required.

## Repeated Successful Edit Shapes

- Trigonometric and logarithmic repairs stayed in `float.c` for floating-point forms and used neighboring math wrappers.
- Numeric exactness repairs stayed in `numeric.c` and followed existing numeric helper conventions.
- Multi-type functions such as absolute value or rounding required checking float, numeric, integer, and int8 neighborhoods instead of patching only the first file found.

## Minimal Edit Unit

- Usually edit together: one math helper in the owner ADT file and related overload variants in sibling ADT files when the same SQL function already spans those files.
- Sometimes edit together: catalog or function-manager exposure after all overload helper symbols are known.
- Do not use catalog edits as a substitute for missing C implementation.

## Avoid

- Do not implement only the floating-point helper when the live repository exposes numeric or integer overloads for the same SQL name.
- Do not ignore domain checks for functions that can overflow or reject invalid input.
- Do not preserve formatting-heavy patch noise; keep only local semantic changes.
