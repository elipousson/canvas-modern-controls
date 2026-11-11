## Formulas, user-defined functions and types, and components

Rules for the Power Fx and component side of Canvas YAML. Summarized from
Microsoft Learn (checked 2026-10-30):

- Canvas component overview:
  <https://learn.microsoft.com/en-us/power-apps/maker/canvas-apps/create-component>
- Canvas component properties:
  <https://learn.microsoft.com/en-us/power-apps/maker/canvas-apps/component-properties>
- `RecordOf` and `Type` functions:
  <https://learn.microsoft.com/en-us/power-platform/power-fx/reference/function-type>
- Data types: <https://learn.microsoft.com/en-us/power-platform/power-fx/data-types>
- The Microsoft Power Platform blog post on user defined types and functions
  (<https://www.microsoft.com/en-us/power-platform/blog/?p=134147>)

The Learn page for user-defined functions themselves returned 404 when
fetched, so the function rules below come from the `Type` page and the blog.
Behavior vs. non-behavior functions and detailed return-type restrictions are
not confirmed here; check Studio.

## User-defined types and functions (`App Formulas.fx`)

Defined in `App.Formulas`. Enabled by default for new apps in Studio
3.26044 and later; for older apps turn on Settings > Updates > New >
User-defined types.

```
Book := Type( { Title: Text, Author: Text, Pages: Number, Published: Date } );
Books := Type( [ Book ] );          // a table type: square brackets, one record
Book2 := Type( RecordOf( Books ) ); // RecordOf only works inside Type()

FastReads(): Books = Filter( Library, Pages < 20 );
AddBook( newBook: Book ): Void = { Collect( Library, newBook ) }
```

- A UDF must declare its parameter and return types. Simple types (`Text`,
  `Number`, `Boolean`, `Date`, ...) are predefined. **`Table` and `Record` are
  not type names**: write `: Table =` and Studio says "Unknown type Table".
  Define a named type with `Type(...)` and use its name.
- Behavior functions use `{ ... }` and `: Void` (no return value). A function
  that calls a behavior function such as `Trace` also needs `{ ... }`, even if
  it returns a value (`: Boolean`).
- A table type can be written inline with a record literal:
  `tpGalleryInputTable := Type( [ { title: Text } ] );` and used as a parameter
  type (example: `udf-trace` in the PnP snippets,
  <https://github.com/pnp/powerplatform-snippets/tree/main/power-apps/udf-trace>).
- The `Type` specification replaces values with type names: `{ Name: "Jane" }`
  is `Type( { Name: Text } )`; `[1,2,3]` is `Type( [Number] )`.
- `Type()` doesn't support `Currency`, `Image`, `Media`, record references or
  `Void` columns. Choice and Yes/No fields are supported by field name.
- Name the type like the app's existing ones (a `typ` prefix, e.g. `typLogEntry`).
- If a type can't be written reliably (many columns, unknown types), inline
  the expression or use a named formula instead of guessing.

## Components

- **No `UpdateContext`.** Components don't support it (and `loc*` context
  variables don't exist there). `Set()` works. With **Access app scope** on
  (`AccessAppScope: true`), a component sees global variables, collections,
  screen controls and tabular data sources; with it off, `Set` / `Collect`
  variables are scoped to the component instance and not shared.
- **Property kinds.** `Input` and `Output` data properties take part in app
  data flow. `Function` properties can't use variables or other component
  values (pass everything as arguments). `Action` properties are output
  behavior functions (side effects allowed). `Event` properties are input
  behavior functions: the host app defines the logic, the component calls
  `Component.OnSomething()`. Event properties need a non-empty `Default`
  (`=false`).
- **Names** have no spaces; refer to a property as `ComponentName.Property`.
  Inside the component, `Self.Property` also works.
- **Default for a record or table property sets its expected schema.**
  `Default: =Table()` has no columns, so formulas that read `Status` or
  `Priority` error. Give the default a real row or a typed empty table so the
  columns exist.
- **Limitations:** a component instance can't be inserted into a gallery or a
  form; wiring an input property to an output property across two instances of
  the same component gives a circular-reference warning (workaround: a copy of
  the component); component libraries can't use app scope; Power Automate flows
  aren't supported in libraries.

## Formula rules that came up

- A grid that shows nothing with no errors usually has every column hidden or
  every row filtered out. Context variables set in `OnVisible` are blank until
  the screen is navigated to, so filters must treat blank as "all"
  (`IsBlank(locStatus) || locStatus = "All" || Status = locStatus`). Don't
  drive `ModernDataGridColumn` `Visible` from `Self.FieldName` (not populated
  on hand-written columns); use the literal field name.

- `Sort( table, formula, order )` takes one column and one order. For several
  columns use `SortByColumns( table, "Col1", SortOrder.Ascending, "Col2",
  SortOrder.Descending )` with quoted column names. (Extra `Sort` arguments
  give "received 5, expected 2-3" plus a bogus "'ID' isn't recognized".)

- A context variable's type is inferred from every `UpdateContext` that sets
  it. If one call assigns a different shape (e.g. a gallery's `Self.Selected`
  while the others assign `First(source)` / `Index(source, n)`), the variable
  can become an Error type and every `locVar.Field` fails with "The '.'
  operator cannot be used on Error values". Assign the same source shape
  everywhere: `LookUp(source, 'ID' = Self.Selected.'ID')`. (Unconfirmed fix as
  of 2026-10-30.)

- A property can't reference itself (`Height: =Self.Height`): "circular
  reference". Size a container from its children instead.
- Text values can't be compared with `<` / `<=`: "Expecting one of: Number,
  Date, Time, DateTime". Compare numbers, or the numeric part of an ID.
- Choice labels can't be compared to text (`Status = "Active"` fails); use the
  choice enum (`Status = OrderStatus.Active`).
- `Number` in canvas apps is a floating-point number (`Decimal` support is
  limited); `Value(...)` converts text.
- Don't add or subtract dates directly; use `DateAdd` and `DateDiff`.
- `Dynamic` is the new name for `UntypedObject` (`ParseJSON` results).
- Some control properties don't allow aggregate or table functions (a
  `ModernDataGridColumn` `Text`): compute the value in the grid's `Items` with
  `AddColumns`.
- **Performance** (Studio's app checker flags both):
  - Count a gallery with `Gallery.AllItemsCount`, not
    `CountRows(Gallery.AllItems)`. It only replaces a bare count: a filtered
    count (`CountRows(Filter(gal.AllItems, ...))`) still needs the table. Don't
    read `Self.AllItemsCount` for a gallery's own row sizing (see
    `layout-pitfalls.md`); another control reading it is fine.
  - Don't mutate inside `ForAll` (`Patch`, `Collect`, `Remove`, `UpdateIf`,
    `Set`...): every dependent property re-evaluates per row. Put `ForAll` inside
    one call: `Patch(source, ForAll(rows, {ID: ThisRecord.ID, Field: value}))`
    (a table of records is matched on the key) or `Collect(c, ForAll(rows, {...}))`.
    For simple per-row updates or deletes use `UpdateIf` / `RemoveIf` once,
    outside the loop. A `ForAll` that only calls a flow or connector (no
    collection or data source mutation) isn't flagged.
