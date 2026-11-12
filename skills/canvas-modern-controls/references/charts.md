# Charts: line, pie and column/bar

Not a modern control. Microsoft's page covers the classic chart controls (Insert >
Charts), and there is no `Modern*` chart in the sources this skill uses, so this file is
a place to collect what is known. Nothing here has been checked in a Studio session, and
no YAML `Control:` name or version is pinned: get it from `list_controls` /
`describe_control`, or copy an existing chart from the app. Don't guess one.

Sources: Microsoft Learn, "Show data in a line, pie, or bar chart in canvas apps"
(`use-line-pie-bar-chart`, `ms.date` 2025-05-21, updated 2026-10-13, checked 2026-11-12;
a short page, about 450 words); the Microsoft `canvas-apps` plugin's `ControlGuide.md`
(3.1.1). The docs win; the plugin points are marked.

## Shape the data first

Charts read a table in a fixed shape (docs):

- **Series are columns, one per series**, named in the first row (the header).
- **Labels are in the leftmost column.**

| Product | Revenue2012 | Revenue2013 | Revenue2014 |
|---|---|---|---|
| Europa | 21000 | 26000 | 28000 |
| Ganymede | 15000 | 17000 | 21000 |
| Callisto | 14000 | 19000 | 23000 |

If the data is not in this shape (a long table with one row per product and year, or
records from a data source), reshape it in `Items` or a named formula rather than hoping
the chart pivots it.

## Properties (docs)

| Property | Notes |
|---|---|
| `Items` | The table. For the column chart the docs bind the whole collection (`=ProductRevenue`), which shows the first series (2012) |
| `Items` (pie) | A single series column: `=ProductRevenue.Revenue2014` |
| Number of series | Set on the Chart tab or in the formula bar (docs example: **3**, so each product shows three years). Check `describe_control` for the property name; the docs don't give it |

## From the Microsoft plugin (not confirmed here)

- `ItemColorSet` takes a **single-column table of colors**, not records with custom field
  names: `ItemColorSet: =[RGBA(0,102,204,1), RGBA(16,124,65,1)]`. Prefer theme colors
  (`App.Theme.Colors.<slot>`) in the list where they work; see `theming.md`.
- Property names are per control. `PieChart` text styling uses `Color` and `Size` (like
  `ModernText`), unlike `ModernCard`'s `TitleColor` / `TitleSize`. Check `describe_control`
  for the rest, and don't carry properties over from another chart type.
- A screen with a named chart must render bound data, not an empty placeholder.

## Limits and cautions

- The docs' sample data comes from the **Import** control, which fills a collection in
  authoring and preview but not in a published app. Use a data source, or a collection
  filled in `App.OnStart` / a named formula, for anything that ships.
- Classic charts aren't supported inside layout containers (`responsive-layout.md`). Put a
  chart in a `ManualLayout` container, or on the screen directly, and give it explicit
  `X`, `Y`, `Width` and `Height`. Test this in Studio; it is unconfirmed for the current
  chart controls.
- Give the chart an `AccessibleLabel` that says what it shows, and show the same numbers
  somewhere a screen reader can reach them (a table or `ModernDataGrid`), since a chart's
  marks may not be readable. Run Studio's accessibility checker on the screen.
- The checker (`check_canvas_yaml.py`) has no chart rules, and it doesn't flag charts as
  classic.

## Unverified / to fill in

Add confirmed items here after trying them in Studio: the YAML `Control:` names for line,
pie and column charts, the property for the number of series, label and legend
properties, axis settings, and whether any modern or newer chart control now exists.
