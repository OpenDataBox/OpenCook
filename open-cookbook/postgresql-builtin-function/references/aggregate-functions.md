# PostgreSQL Aggregate Functions

## Observed Owner Neighborhood

- High-frequency observed pattern: aggregate execution repairs cluster in `src/backend/executor/nodeAgg.c`.
- Medium-frequency observed signal: window-style aggregate behavior can involve `src/backend/utils/adt/windowfuncs.c`.
- Medium-frequency observed signal: specific aggregate transition or final functions can involve ADT owners such as `float.c`, `arrayfuncs.c`, `array_userfuncs.c`, `bool.c`, `orderedsetaggs.c`, `json.c`, or `jsonfuncs.c` after the aggregate path is understood.
- Weak signal: `pg_aggregate.h` appeared in only a small number of successful patches; do not assume it is always required.

## Implementation Playbook

1. Determine whether the task asks for aggregate execution behavior, a transition/final helper, an ordered-set aggregate, a JSON aggregate, or a window-rank helper.
2. For executor behavior, start in `nodeAgg.c` and inspect the existing aggregate evaluation path before editing ADT functions.
3. For rank and distribution behavior, inspect `windowfuncs.c` and then any related executor state only if necessary.
4. For type-specific aggregate helpers, inspect the owning ADT file after the execution path clarifies what helper is missing.
5. Inspect `pg_proc.h`, `DATA(insert)`, and `pg_aggregate.h` only after the implementation symbol or aggregate path is clear.
6. For array-producing aggregate tasks, check the executor path and the existing array transition/final helper owner together; if both sides are already present and no concrete failing symptom is supplied, stop instead of synthesizing a new aggregate body.

## Repeated Successful Edit Shapes

- Regression aggregate repairs often made small local edits in `nodeAgg.c` rather than adding a new SQL-callable body.
- Rank and distribution repairs checked both `windowfuncs.c` and aggregate execution behavior.
- JSON or array aggregate repairs required checking the type-specific ADT owner only after confirming the aggregate path.
- Array-producing aggregate repairs could pair `nodeAgg.c` evidence with the local array aggregate helper owner; the useful pattern is the small semantic path, not a catalog-first rewrite.

## Minimal Edit Unit

- Usually edit together: the smallest execution-path or helper repair that matches the existing aggregate flow.
- Sometimes edit together: window helper plus executor state interaction.
- Rarely edit together: catalog aggregate definitions; require live-repository evidence before changing them.

## Avoid

- Do not implement an aggregate as a brand-new top-level scalar function when the task concerns executor or transition behavior.
- Do not edit `pg_aggregate.h` first.
- Do not accept broad regression diffs as proof of correctness; failed runs often surfaced `arrays`, `strings`, or `window` tests when an aggregate patch disturbed shared behavior.
- Do not continue scanning unrelated aggregate infrastructure after the owner execution path and type-specific helper path are both identified.
