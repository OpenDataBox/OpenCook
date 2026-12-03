# SQLite Date and Time Functions

## Observed Owner Neighborhood

- High-frequency observed pattern: date and time built-ins are implemented in `src/date.c`.
- High-frequency observed pattern: SQL visibility is repaired through `sqlite3RegisterDateTimeFunctions` after the helper is correct.
- Observed date/time registration signal: date/time registration may use `PURE_DATE` or another specialized macro form already present in the local registration table; match the neighboring style.

## Implementation Playbook

1. Search `src/date.c` for the exact SQL name and for related helpers such as date parsing, Julian-day computation, calendar-field computation, or string formatting.
2. Reuse the existing `DateTime` flow and local parse/compute helpers. Treat these as the owner-file API.
3. Repair or add the SQL helper in the same section as related date/time functions.
4. After the helper symbol is correct, repair the matching registration entry in `sqlite3RegisterDateTimeFunctions`.
5. Test both normal inputs and NULL or invalid date inputs, because failed date/time runs often compiled but drifted on behavior.
6. If the helper and registration already exist, run a targeted SQL check; when it confirms the required behavior, finish without changing the implementation.

## Repeated Successful Edit Shapes

- Date-difference tasks stayed in `src/date.c`, parsed inputs through the local date parser, computed using local date state, formatted a SQLite text result, and checked registration afterward.
- Formatting and epoch-conversion repairs reused the existing date computation path rather than adding a second parser.
- Calendar-name or calendar-field helpers stayed near the existing date/time result-formatting code.

## Minimal Edit Unit

- Usually edit together: one helper block in `src/date.c` and one registration entry in `sqlite3RegisterDateTimeFunctions`.
- Sometimes edit together: local formatting helper updates if the requested SQL output follows an existing date/time formatter.
- Rarely edit together: `src/func.c`; only use it when the live repository already routes the specific date/time function through the general built-in table.

## Avoid

- Do not duplicate core helper names such as date parsers or computation helpers. Failed runs produced redefinition errors from adding another local helper with an existing name.
- Do not implement date/time parsing from scratch when `src/date.c` already provides parse and compute primitives.
- Do not register a date/time helper before confirming the helper signature and arity.
- Do not keep searching after `src/date.c` already proves both the helper and the registration row are present.
