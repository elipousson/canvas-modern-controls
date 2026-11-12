# Data Grid: `ModernDataGrid@1.5.2` + `ModernDataGridColumn@1.2.0`

Microsoft's recommended control for tabular data instead of the modern Table
(`Table@` / `TableDataField@`, a separate control that is still valid). See also `references/updates-2026.md` for the
February 2026 renames.

Sources: Microsoft Learn, `modern-control-data-grid` (page updated
2026-11-04, checked 2026-11-05), plus two YouTube walkthroughs: a
preview-period one (The Power Apps Guy, "The NEW Data Grid Control in Power
Apps!") and Reza Dorrani's "NEW Power Apps Modern Data Grid: Pagination, Row
Virtualization & Delegation" (2026-10-19, `ISGNYx1_Mxg`), which the docs now
confirm for pagination. The docs win. Anything only the video says is under "Unverified (video only)" at the
end; confirm it with `describe_control` or Studio before relying on it, then
move it up or delete it. The docs' YAML examples now use `ModernDataGrid@1.8.0`
(with `ModernDataGridColumn@1.2.0`); the reference screens here still use
`@1.5.2`. Pagination, `PageSize` and `DelegateSearch` come from the newer
grid; the video says they need a recent enough app authoring version. If
Studio doesn't offer them on a `@1.5.2` grid, update the grid and use the
version Studio shows.

## Grid properties (docs)

| Property | Notes |
|---|---|
| `Items` | Dataverse table, collection, or inline table. Switching the source refreshes the columns. |
| `Searchable` | Default `false`. Shows a search bar that filters visible rows; `SearchText` is the output. Turning it off clears the filter. |
| `Sortable` | Default `true` (docs 2026-11-04; the earlier docs and this file said `false`, and the video shows it on by default). Sorts when a header is clicked; whether it sorts at the source depends on the source and column. See Pagination. |
| `SelectMultiple` | Default `false`. |
| `ShowSelector` | Default `false`. Checkbox at the start of each row. |
| `ShowHeaders` | Default `true`. |
| `Required` | Must select at least one row. |
| `DisplayMode` | `Edit`, `View`, or `Disabled`. |
| `ShowAIRowSummary` | Default `false`. Summary icon per row, only for a Dataverse table with a configured row summary and the admin setting "Summary in canvas data grid". Not for collections or inline tables. |
| `Font`, `Size` (default 14), `Color`, `BasePaletteColor` | Whole-grid styling. |
| `Width` (792), `Height` (475), `X`, `Y`, `Visible` | |

Outputs: `Selected` (record, the most recently selected row), `SelectedItems`
(table, use with `SelectMultiple`), `SearchText` (only when `Searchable`),
and the paging outputs `CurrentPage`, `ItemsCount`, `AllItemsLoaded` (see
Pagination).

Reset the grid and its selection with `Reset(DataGrid1)`.

`Searchable`, `SelectMultiple` and `ShowSelector` default to `false` and
`Sortable` to `true`; set each explicitly when the screen depends on it.

Two traps (from the Microsoft plugin's guide; not confirmed here):

- **Don't add a second search box.** `Searchable` draws the grid's own search input. If the
  screen already has a search field or filter bar, leave `Searchable` off and filter in
  `Items`, as `ListPage.yml` does.
- **No fields, no columns.** A grid whose columns can't be configured (for example one
  bound to a local collection with no `ModernDataGridColumn` children) can compile and
  still show "There are no fields in this data table." In that case use a header row
  plus a `Gallery` row shell and sort in the gallery's `Items` formula.

## Pagination and large data (docs, confirmed by the 2026-10 video)

Properties (set with `Items`, `Searchable`, `Sortable`):

| Property | Notes |
|---|---|
| `Pagination` | `Pagination.None` (default), `Pagination.Auto`, `Pagination.Number`. |
| `PageSize` | Records per fetch or numbered page. Blank, zero, negative or invalid falls back to 100 (fractions round down). Use `Pagination`, not a blank `PageSize`, to turn paging off. |
| `DelegateSearch` | Default `false`. When `true` the grid only exposes `SearchText` and applies **no** filter of its own; the `Items` formula must do the filtering. |

Outputs (read-only; never assign formulas to them):

- `CurrentPage`: 1-based; follows the pager in `Number` mode, the visible row
  range in `Auto` mode.
- `ItemsCount`: records **loaded so far**, not a server total and not just the
  visible page.
- `AllItemsLoaded`: with paging on, true when the paging source is exhausted.
  With `Pagination.None` it is true once the single fetch ends, **even if the
  app's data row limit truncated it**, so don't use it as proof that every
  remote row is present.

Modes:

- `None`: one fetch capped by the app's data row limit (default 500, max
  2,000, in Settings > General). No pager, no loading on scroll, and
  `PageSize` does nothing. The video demo with a limit of 5 showed 5 rows from
  a 10,000-row list.
- `Auto`: loads in batches as the user scrolls, like a gallery (100 by
  default), as long as the `Items` formula is delegable. In-memory tables and
  collections just show what they hold.
- `Number`: one page at a time with first, previous and next actions. The
  video's pager text read "showing the first N rows, there's more".
  Tip from the video: drive `PageSize` from a dropdown
  (`Dropdown.Selected.Value`) to let users choose it.

Rules:

- Pagination doesn't make a non-delegable `Items` formula delegable and
  doesn't bypass connector or data-row limits.
- Changing `Pagination` or `PageSize` returns to page 1 and clears the search
  text **and the active sort**; changing `Items` rebuilds the paging source.
  Don't depend on `CurrentPage` surviving either.
- **Sorting** a supported column re-queries a source that supports server-side
  sort (the video showed it sorting all 10,000 rows, not the loaded 25). In
  `Number` mode over a materialized table it sorts all available records before
  picking the page. It can't sort rows an upstream non-delegable formula
  already dropped.
- **Search**: with `DelegateSearch` false, built-in search only checks loaded
  rows (the video found 2 hits in the first 25, then offered "search next 25"),
  so a miss doesn't prove the source has no match. For source-wide search:
  `Searchable: =true`, `DelegateSearch: =true`, and in `Items` use a filter the
  connector can delegate, e.g.
  `Filter(List, StartsWith(Title, DataGrid1.SearchText))`. SharePoint can't
  delegate a contains-style search but can delegate `StartsWith`, so it matches
  the start of the column, not the middle (the video's example). Turning
  `DelegateSearch` on without writing that filter makes search do nothing.
- Wrapping text on a column costs the delegation and virtualization benefits
  (docs: virtualization off; the video: "you lose" both). Keep it off on large
  grids.
- Existing grids need no other change: set `Pagination` (and optionally
  `PageSize`, `DelegateSearch`) and leave the columns alone.

## Columns (docs)

Columns are child controls, `Variant: Textual` for text-like columns in the
docs' YAML. Their properties are locked by default; choose **Unlock** in
Studio (`IsLocked: false` in YAML) to edit them. Column formulas use
`ThisItem`.

- `FieldDisplayName` (shown as Header Text in Studio), `Visible`, `Width`
  (default 150).
- `Text` for text, phone, email, URL and button columns: a per-row Power Fx
  formula, e.g. `ThisItem.'Full Name'`.
- `Image` for image columns (a value or URL), with `AccessibleLabel`.
- `Icon`: a Fluent icon in the cell.
- Column types: text, number, phone, email (shown as a link), URL (hyperlink),
  button.
- Columns bound to multi-select choice fields show the selected values.
- A column's `Text` can't use aggregate or table functions (`CountRows`,
  `Filter`, `LookUp`, `Sum`): add the value to `Items` with `AddColumns` and
  read `ThisItem.Column` (see SKILL.md).

## Performance (docs)

- **Row virtualization is supported** and turns on automatically for large
  datasets (the docs cite 2,000+ rows). Row height is consistent.
- **Text `Wrap` on any column disables virtualization**, and the app checker
  flags it. Leave wrap off on big grids.

## Limitations (docs)

- No attachment columns (Dataverse attachment type).
- No per-column font size or color.
- No alternating row colors.
- No variable row height; all rows share one height.
- No custom search placeholder text.
- Search might not be delegable on every data source, and no delegation
  warning may appear. For a large source, check that search finds what you
  expect.
- Changes to `DefaultSelectedItems` are not reflected after the grid first
  loads.

## Unverified (video only)

From the preview-period video; not in the docs. Some of it is probably
outdated (the video said there was no row virtualization, which the docs now
contradict, and its delegation workaround is superseded by pagination).

- `OnChange` fires when the selection changes, and the grid has no
  `OnSelect`. (Matches `replacements.md`, but neither the docs nor the
  schema list `OnChange`.)
- `DefaultSelectedItems` sets the initial selection; `AllowExternalSelectedItems`
  lets a selected record outside `Items` still appear until the selection
  changes. The docs mention `DefaultSelectedItems` only in a limitation.
- **Button columns** (a field's control type changed to button): `OnSelect`
  with `Set`, `Navigate`, `Notify`; a button click doesn't select the row and
  a row selection doesn't fire the button; `Appearance` values (primary,
  outline, secondary, subtle, transparent) and an `Icon`; icon-only by
  clearing `Text`. The docs list button as a column type but give no
  properties for it.
- Yes/No column with `DisplayType` (text, checkbox, toggle) and separate
  `Text` and `Value`; number column `Value` (sorts numerically); image
  (banner) column; date/time column switchable to text. None of these are in
  the docs' column-type table.
- `Wrap` shows full text in a taller row (conflicts with the virtualization
  note above for large grids), cells show hover tooltips, and cell icons use
  the classic `Icon.Name` set.
- Past the delegation limit (500 in the demo) the grid couldn't load more
  rows. Superseded: pagination and `DelegateSearch` (see above) are the
  supported route now.
