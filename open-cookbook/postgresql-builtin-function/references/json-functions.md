# PostgreSQL JSON Functions

## Observed Owner Neighborhood

- High-frequency observed pattern: JSON iteration, extraction, population, and set-returning behavior clusters in `src/backend/utils/adt/jsonfuncs.c`.
- High-frequency observed pattern: JSON construction, conversion, and type inspection behavior clusters in `src/backend/utils/adt/json.c`.
- Medium-frequency observed signal: `jsonb.c` appears only for JSONB-specific owner paths and should not be the first target for every JSON task.
- Medium-frequency observed signal: `fmgr`, `pg_proc.h`, `DATA(insert)`, and `PG_FUNCTION_INFO_V1` appeared in JSON patches, but formatting-heavy patches made catalog evidence noisy.

## Implementation Playbook

1. Search `jsonfuncs.c` and `json.c` for the exact SQL name and for related worker, iterator, or construction helpers.
2. For object-key, array-element, each, populate, and recordset functions, start in `jsonfuncs.c` and reuse the existing worker or set-returning function pattern.
3. For `to_json`, `row_to_json`, `array_to_json`, `json_build_array`, `json_build_object`, `json_object`, or `json_typeof`, start in `json.c` and reuse the construction or conversion family.
4. Repair the backend helper first. Inspect catalog or function-manager wiring only when the symbol exists but is not SQL-visible in the live repository.
5. Collapse any formatting-heavy diff into the smallest local semantic edit before validation.
6. For an already implemented JSON set-returning function, it is sufficient to confirm the owner helper, SRF callbacks, header declaration, and catalog entry. Do not require `PG_FUNCTION_INFO_V1` when the live JSON owner file does not use that marker.

## Repeated Successful Edit Shapes

- JSON set-returning repairs belonged in `jsonfuncs.c` and reused existing worker or set-returning flow.
- JSON set-returning completion should stop after confirming the SRF helper, semantic callbacks, relevant header declaration, and catalog entry when all are already present.
- JSON construction repairs belonged in `json.c` and stayed near existing datum-to-JSON and builder helpers.
- JSONB-specific repairs checked the JSONB owner path only after the SQL name and neighboring functions indicated that JSONB, not JSON text, owned the behavior.

## Minimal Edit Unit

- Usually edit together: one backend helper repair and any local worker state or callback already used by the neighboring function.
- Sometimes edit together: catalog or function-manager wiring after the implementation symbol is correct.
- Do not accept full-file reindentation as part of the semantic patch.

## Avoid

- Do not draft a new JSON parser path when the owner file already has lexer, worker, and result helpers.
- Do not lead with `pg_proc.h` or `DATA(insert)` before identifying the implementation symbol.
- Do not loop on `PG_FUNCTION_INFO_V1` for JSON built-ins when `jsonfuncs.c` has no such local markers; use the repository's existing catalog/header style.
- Do not treat formatting-heavy successful patches as a style model; only the owner-file and helper-family choice is reliable guidance.
