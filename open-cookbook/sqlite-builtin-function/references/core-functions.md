# SQLite Core Functions

## Observed Owner Neighborhood

- High-frequency observed pattern: core scalar helpers are implemented in `src/func.c`.
- High-frequency observed pattern: SQL visibility is completed through `sqlite3RegisterBuiltinFunctions` and a neighboring macro entry such as `FUNCTION`, `MFUNCTION`, `VFUNCTION`, or `DFUNCTION`.
- Weak signal: shared declarations outside `src/func.c` should be added only after the live repository proves that the helper must be referenced from another translation unit.

## Implementation Playbook

1. Search `src/func.c` for the exact SQL name and for the likely C helper name that follows the local convention ending in `Func`.
2. Identify the nearest implemented function with matching behavior: string slicing, string concatenation, numeric conversion, formatting, or miscellaneous scalar behavior.
3. Write the helper in the same C function shape used nearby: `sqlite3_context *`, `int argc`, and `sqlite3_value **argv`.
4. Follow the neighboring NULL, text encoding, numeric conversion, overflow, and error-result conventions before inventing new policy.
5. Add or repair the registration entry only after the helper symbol is settled.
6. Verify the registration macro argument order from the live macro definition before editing. In `FUNCTION`, the macro fields after arity are not interchangeable; preserve the neighboring `iArg` and flag semantics rather than guessing from the SQL name.
7. Verify all arities that the SQL function exposes; corpus repairs often required more than one registration row for related behavior.
8. If repository-wide search returns generated copies such as `tsrc/func.c` or amalgamation output, do not treat those matches as authoritative; confirm the tracked root `src/func.c` entry, using `git ls-files` when needed.
9. For registration-only repairs, confirm the root registration row and helper behavior, then run the smallest relevant build or SQL check before finishing.

## Repeated Successful Edit Shapes

- String helpers stayed in `src/func.c`, used SQLite value accessors, and registered with a scalar macro in `sqlite3RegisterBuiltinFunctions`.
- Numeric helpers stayed near existing math helpers, handled NULL inputs explicitly, and registered one SQL-visible helper after the implementation block.
- Compatibility-style helpers reused nearby local conventions instead of introducing a new dispatch table.
- Registration-only repairs succeeded when they restored the same macro style and argument semantics used by the neighboring helper, not merely a same-named SQL entry.

## Minimal Edit Unit

- Usually edit together: one helper block in `src/func.c` and one matching entry in `sqlite3RegisterBuiltinFunctions`.
- Sometimes edit together: additional local helper routines in `src/func.c` when the neighboring family already separates parsing, computation, and result formatting.
- Rarely edit together: shared headers; require live-repository proof before widening the patch.

## Avoid

- Do not edit `sqlite3.c` directly for source-tree tasks; it appeared as build or amalgamation noise.
- Do not use generated source copies as completion evidence.
- Do not register a symbol before the helper exists under that exact name.
- Do not swap macro parameters such as function-private arguments and function flags; inspect the macro definition and neighboring entry first.
- Start with the smallest relevant build or test after a registration-only repair, and broaden it when a concrete diagnostic requires that check.
- Do not move a JSON or date/time task into `src/func.c` merely because `src/func.c` is frequent overall.
