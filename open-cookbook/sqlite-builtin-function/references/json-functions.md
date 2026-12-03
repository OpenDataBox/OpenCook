# SQLite JSON Functions

## Observed Owner Neighborhood

- High-frequency observed pattern: JSON scalar and JSONB functions are implemented in `src/json.c`.
- High-frequency observed pattern: SQL visibility uses `JFUNCTION` entries in the JSON registration area.
- Medium-frequency observed signal: JSON aggregate behavior can still be owned by `src/json.c`; do not assume all aggregates belong in `src/func.c` when the SQL name is JSON-specific.

## Implementation Playbook

1. Search `src/json.c` for the exact SQL name, the corresponding `json...Func` helper, and nearby JSONB or aggregate variants.
2. Reuse existing JSON parse, render, string, path, subtype, and result helpers in the same file.
3. If the task is a repair, inspect whether the helper already exists but the `JFUNCTION` row is missing, has the wrong arity, or points to the wrong symbol.
4. If the task is new implementation, add the helper beside the nearest JSON family member, then add all required `JFUNCTION` arities beside related entries.
5. For JSON functions with one-argument and two-argument forms, verify that both forms are represented only when the local family uses that split.

## Repeated Successful Edit Shapes

- JSON pretty-printing repairs stayed in the existing pretty-rendering path and repaired one-argument and two-argument registration rows rather than building another parser stack.
- JSON mutation and extraction repairs stayed near existing path, parse, and result helpers in `src/json.c`.
- JSON aggregate repairs checked the local JSON aggregate family before considering the generic aggregate table.

## Minimal Edit Unit

- Usually edit together: one JSON helper or local helper repair plus one or more `JFUNCTION` rows.
- Sometimes edit together: a JSON aggregate step/finalize helper and its local registration row.
- Do not ship raw parser code copied from another file unless the live owner file lacks an equivalent helper and the neighboring JSON family supports the addition.

## Avoid

- Do not invent a separate JSON parser, JSON renderer, or JSONB conversion path before exhausting local helpers.
- Do not register JSON SQL names against helper symbols that are not visible in `src/json.c`; failed runs repeatedly produced undeclared-symbol compile errors from this pattern.
- Do not route JSON tasks to `src/func.c` unless the live repository proves the requested SQL name is not owned by `src/json.c`.
