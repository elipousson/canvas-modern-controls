# Studio paste and validation errors

Errors seen when pasting YAML into Studio or validating a screen, with the fix.
The checker (`scripts/check_canvas_yaml.py`) flags the ones marked ✔.

| Error / symptom | Cause | Fix |
|---|---|---|
| PA1001 "found invalid mapping" ✔ | A plain `Key: =...` value contains `: ` (every record literal like `{Value: "x"}`) | Use a `\|-` block scalar. Scan for `^\s*\w+: =.*(: \| #)` |
| Formula silently truncated ✔ | A plain scalar contains ` #`, which YAML reads as a comment | `\|-` block scalar |
| PA2108 unknown property ✔ | `HintText` on `ModernTextInput` (use `Placeholder`; `ModernNumberInput` does use `HintText`); `Tooltip` on `ModernText`; `Layout*` on a `ManualLayout` container; `AccessibleLabel` on `Timer` | Use the right property, or switch the container to `Variant: AutoLayout`. `FillPortions` and `LayoutMin/Max*` are fine on any child of an AutoLayout parent |
| PA2231 "Custom input property of kind 'Input' requires a non-empty 'Default' formula" ✔ | Custom `Input`/`Event` property with `Default: =` | `Event`: `=false`. `Input`: `=0`, `=""`, `=false` or `=Blank()`. A record/table property needs the real columns, not `Table()` |
| "Name isn't valid. 'locX' isn't recognized" ✔ | `UpdateContext` or `loc*` variable inside a component | `Set(varX, ...)` or a custom property |
| "Expected a value compatible with 'Items'" ✔ | `ModernTabList`/`ModernDropdown` `Default` is a string | A record from `Items`: `={Value: "Details"}` |
| Circular reference ✔ | `Height: =Self.Height` (direct self-reference; Studio shows the error) | Compute from children whose heights are set explicitly: `child1.Height + child2.Height + gaps + Self.PaddingTop + Self.PaddingBottom` |
| Container `Height` is `0`, no error | The `Height` sums child `.Height` values while the container's layout also sizes those children (`FillPortions`, `Stretch`, `AutoHeight` text): an indirect cycle Studio doesn't report | Give those children fixed heights and compute the parent from the same constants; see "Don't read descendant `.Height`" in `layout-pitfalls.md` |
| "Unknown type Table" | A user-defined function returns a bare `Table` | Declare `Rows := Type([ Row ])` and return `: Rows`, return a scalar, or inline the expression |
| Column `Text` rejects the formula | `ModernDataGridColumn` `Text` can't use `CountRows`, `Filter`, `LookUp`, `Sum` | Add the value to the grid's `Items` with `AddColumns`, use `ThisItem.Column` |
| `'Content' isn't recognized` | Reading `Self.Content` on `ModernBadge` | Repeat the expression or use a variable |
| `.Max` on a progress bar is gone | `ModernProgressBar` hides `Max` from other controls | Put the rule in a UDF; see `progress-bar.md` |
| Pasted gallery row is stacked at the left edge, no error | Studio saved `X` as `0` for the row's controls, whether the pasted `X` was a plain number or a formula, and even inside a `ManualLayout` row container (seen in an app export 2026-12-29; cause unknown, and one gallery with plain-number `X` values pasted correctly). A plain-number `Width` as wide as the row was saved as `1` | Build the row from AutoLayout containers so nothing depends on `X`; see "Galleries" in `layout-pitfalls.md`. To confirm, export the app and read the saved `X` values |
| Icon doesn't render ✔ | Name isn't a FluentIcon | `fluent-icons.md` |
| Enum not found ✔ | `TabListAlignment.*` (docs only) or a wrong `TabListAppearance` value | `updates-2026.md`; use plain text for alignment |

Note: Studio's own export writes `Default: =` for `Event` properties with `ReturnType: None` (seen in a public sample app), so the checker reports that case as a warning rather than a problem. `Input` properties and Events without `ReturnType: None` stay problems.
