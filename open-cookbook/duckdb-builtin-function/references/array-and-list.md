# DuckDB Array and List Functions

## Observed Owner Neighborhood

- High-frequency observed pattern: array kernels cluster in `extension/core_functions/scalar/array/array_functions.cpp`.
- High-frequency observed pattern: list distance and dot-product behavior clusters in `extension/core_functions/scalar/list/list_distance.cpp`.
- Medium-frequency observed signal: list declarations and alias-style SQL names can appear in `extension/core_functions/include/core_functions/scalar/list_functions.hpp`.
- Medium-frequency observed signal: generated list or array paths may involve `src/function/scalar/list/functions.json`, `src/function/scalar/array/...`, or `src/function/function_list.cpp` after the owner implementation is understood.
- High-frequency observed pattern: `ScalarFunctionSet` and `BaseScalarFunction::SetReturnsError` appear in successful array/list repairs.

## Implementation Playbook

1. Search the owner file for the exact SQL name and neighboring vector, distance, dot-product, or similarity operator.
2. Repair the kernel first. For vector-style functions, follow the local pattern for element iteration, empty-input policy, and shape validation.
3. Wire the kernel through the existing `ScalarFunctionSet` factory.
4. Apply `SetReturnsError` when the family throws on incompatible lengths, invalid shapes, or invalid inputs and neighboring factories mark it.
5. Inspect metadata or generated lists only when the owner lives under `src/function/scalar/...` or neighboring successful cases in that subtree required metadata.
6. If the requested SQL name is an alias of an already implemented list function, confirm the alias declaration and the alias target's factory, then stop instead of inventing a second registration path.

## Repeated Successful Edit Shapes

- Array vector-operation repairs focused on bind or dispatch checks before widening the patch.
- Array dot-product-family repairs stayed in the array kernel file and then checked SQL visibility.
- List distance or dot-product repairs reused the local kernel plus `ScalarFunctionSet` path in `list_distance.cpp`.
- Alias-style list functions reused the existing target function rather than duplicating the kernel.
- Some generated list or array-similarity repairs required both implementation and metadata follow-up, but only after the source owner was clear.

## Minimal Edit Unit

- Usually edit together: one kernel or operator plus one factory entry.
- Sometimes edit together: metadata and function-list files when the live owner is generated.
- Rarely edit together: unrelated string or numeric helpers.

## Avoid

- Do not add a kernel without updating the local factory.
- Do not update metadata without confirming that the implementation subtree is generated.
- Do not skip shape, length, or empty-input checks when neighboring kernels perform them.
- Do not duplicate an alias-only function when the local declaration already points to a complete target function.
