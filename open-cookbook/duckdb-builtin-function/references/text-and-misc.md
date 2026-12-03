# DuckDB Text and Miscellaneous Functions

## Observed Owner Neighborhood

- Medium-frequency observed signal: string behavior appears in both `extension/core_functions/scalar/string/...` and `src/function/scalar/string/...`; use the prompt file and SQL-name search to decide the owner.
- Medium-frequency observed signal: `src/function/scalar/string/...` owner files appear for generated or source-tree string predicates and string transformations.
- Medium-frequency observed signal: `extension/core_functions/scalar/string/pad.cpp`, `hex.cpp`, `unicode.cpp`, `chr.cpp`, and `starts_with.cpp` appear for core string functions.
- Medium-frequency observed signal: bitstring behavior clusters in `extension/core_functions/scalar/bit/bitstring.cpp`; utility and UUID behavior can cluster in `extension/core_functions/scalar/random/random.cpp` or sequence files.

## Implementation Playbook

1. Search the prompt file or likely owner for the exact SQL name and neighboring operator or executor.
2. Repair missing includes or type visibility first when the compiler cannot see `ScalarFunction`, `StringVector`, bit helpers, or function classes.
3. Keep validation and result construction inside the operator or executor path already used by neighboring functions.
4. Use `BaseScalarFunction::SetReturnsError` when the local function throws and neighboring factories mark that behavior.
5. If the owner is under `src/function/scalar/...`, inspect `functions.json`, `function_list.cpp`, or generation scripts only after the implementation file is understood.

## Repeated Successful Edit Shapes

- String predicate repairs started in the local string owner file; some successful runs also checked string metadata in the same subtree.
- Padding-style string repairs stayed in the local padding owner and followed local string helper flow.
- Bitstring repairs stayed in `bitstring.cpp`, fixed includes or range checks, and reused the local `ScalarFunctionSet` path.
- UUID or random-utility repairs stayed self-contained in their local owner and reused existing validation and conversion logic.

## Minimal Edit Unit

- Usually edit together: one operator or executor and one local factory entry.
- Sometimes edit together: one missing include or metadata entry when the owner subtree requires it.
- Rarely edit together: unrelated generated metadata when the owner is clearly under `extension/core_functions`.

## Avoid

- Do not assume every `src/function/scalar/...` implementation needs the same metadata follow-up; confirm from neighboring files.
- Do not move string or bitstring logic into unrelated generated files when the prompt file already owns the kernel.
- Do not treat empty test output as a successful validation signal.
