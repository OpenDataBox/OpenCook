# SQLite Built-in Function Entrypoints

## Route the Task

- Use `references/core-functions.md` for scalar built-ins, string helpers, numeric helpers, formatting helpers, and general SQL functions. High-frequency observed pattern: `src/func.c`.
- Use `references/json-functions.md` for names beginning with `json`, `jsonb`, or JSON aggregate behavior. High-frequency observed pattern: `src/json.c`.
- Use `references/date-time-functions.md` for `date`, `time`, `datetime`, `strftime`, `julianday`, `unixepoch`, `timediff`, calendrical extraction, or named month/day behavior. High-frequency observed pattern: `src/date.c`.
- Use `references/aggregate-functions.md` for `avg`, `count`, `sum`, `total`, concatenation aggregates, statistical aggregates, or window-aware aggregate behavior. High-frequency observed pattern: `src/func.c`.

## Implementation Entrypoints

- High-frequency observed pattern: `src/func.c` owns most core scalar functions and aggregate helpers.
- High-frequency observed pattern: `src/json.c` owns JSON scalar functions, JSONB variants, and JSON aggregate behavior observed in the corpus.
- High-frequency observed pattern: `src/date.c` owns date and time parsing, computation, formatting, and registration behavior.
- Weak signal: `src/sqliteInt.h` appears only when shared declarations or state structures are truly needed. Do not edit it as a first step.
- Excluded noise: generated SQLite build outputs such as `tsrc/`, `sqlite3.c`, generated headers, compiled binaries, and unrelated `ext/lsm1` artifacts were repeatedly observed as misleading surfaces and should not become skill guidance.

## Registration Signals

- High-frequency observed pattern: `sqlite3RegisterBuiltinFunctions` plus `FUNCTION` for ordinary scalar functions in `src/func.c`.
- Medium-frequency observed signal: `MFUNCTION`, `VFUNCTION`, and `DFUNCTION` appear for specialized scalar variants; choose the macro style already used by neighboring entries.
- High-frequency observed pattern: `WAGGREGATE` appears for aggregate and window-aware aggregate registration.
- High-frequency observed pattern: `JFUNCTION` appears for JSON functions in `src/json.c`.
- High-frequency observed pattern: `sqlite3RegisterDateTimeFunctions` appears for date/time functions in `src/date.c`.
- Observed date/time registration signal: `PURE_DATE` can appear in that registration table; match the neighboring macro style in the live file instead of forcing a generic scalar macro.
- For registration-only repairs, confirm the live macro definition and preserve argument semantics. A SQL name can become visible while still behaving incorrectly if the macro fields are reordered or guessed.

## File Selection Procedure

1. Start from the prompt file path if one is provided.
2. If no prompt file is provided, route from the SQL name and family using the table above.
3. Search the tracked root owner file for the exact SQL name. Prefer direct paths such as `src/func.c`, `src/json.c`, and `src/date.c`, or `git ls-files`, over repository-wide grep output that may include generated build outputs.
4. Search the owner file for neighboring helpers with the same arity, return type, NULL policy, and registration macro.
5. Add or repair the helper close to the neighboring family, then repair the registration entry in the same source family.
6. Before calling the task complete, re-check the restored registration row against the macro definition and the nearest working neighbor.
7. For registration-only callability repairs, run a targeted verification after the root owner row and helper evidence are restored; broaden verification when a concrete diagnostic requires it.
