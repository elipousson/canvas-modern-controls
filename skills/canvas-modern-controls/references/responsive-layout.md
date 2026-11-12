# Responsive layout, including responsive galleries

**Applies to:** tablet, phone and mixed-device apps. For a fixed-width desktop app, use only the sections on
wrapping and scrolling content (see "Target device" in `SKILL.md`).

Sources: Microsoft Learn, "Create responsive layouts in canvas apps"
(`create-responsive-layout`, updated 2026-10-14) and "Building responsive
canvas apps" (`build-responsive-apps`), both checked 2026-10-30; the layouts
in `references/screens/*.yml`; and a YouTube walkthrough (The Power Apps Guy,
"Power Apps Responsive Gallery Design", 2025). The docs win. Both docs pages
and the video were written around the older `Horizontal container` /
`Vertical container` controls, which are now `GroupContainer@1.5.0` with
`Variant: AutoLayout` and `LayoutDirection`. Video-only points are marked.

## App setup (docs)

- **Settings > Display:** turn off **Scale to fit**, **Lock aspect ratio**
  and **Lock orientation**. Without this the whole layout scales and none of
  the below has any effect.
- A screen's default `Width` is `Max(App.Width, App.MinScreenWidth)` and
  `Height` is `Max(App.Height, App.MinScreenHeight)`. Set `MinScreenWidth` /
  `MinScreenHeight` on `App` (Advanced) to the smallest size you design for;
  below it the user scrolls. You rarely need to change the screen formulas.
- `App.Width` / `App.Height` follow the device or browser window and
  re-evaluate on resize or rotation.
- **Studio's canvas doesn't respond to sizing formulas.** Test by playing
  (F5) or publishing and resizing the window.
- Typing a formula into `X`, `Y`, `Width` or `Height` and then dragging or
  resizing the control on the canvas overwrites it with constants. Auto-layout
  children can't be dragged at all; reorder them in the tree view.

## Choosing a width test

Two ways to branch on size; both work.

- **`Parent.Size` / `App.ActiveScreen.Size`** with the named constants
  (docs): `ScreenSize.Small` (1, phone), `Medium` (2, tablet portrait),
  `Large` (3, tablet landscape), `ExtraLarge` (4, desktop).
  `Parent.Size >= ScreenSize.Medium` hides something on phones. Breakpoints
  come from `App.SizeBreakpoints`: default `[600, 900, 1200]` for tablet/web
  apps, `[1200, 1800, 2400]` for phone apps. Edit the list for custom
  breakpoints; sizes past 4 are numeric only. The video writes
  `App.ActiveScreen.Size > 1` and `= 1` for the same idea.
- **`App.Width < 640`**: what the reference screens in this skill do
  (`ListPage.yml`, `HeaderAndForm.yml`, `GridAndForm.yml`). Match the
  surrounding file; don't mix both in one screen.

Orientation (docs): `Parent.Orientation = Layout.Vertical` on a screen.

## Layout rules (docs)

- Prefer auto-layout containers (`Variant: AutoLayout`) to formula-placed
  `X`/`Y`. They need no `X`/`Y` on children, share space with `FillPortions`
  and align with the `Layout*` properties.
- A control filling a screen: `X = 0`, `Y = 0`, `Width = Parent.Width`,
  `Height = Parent.Height`. For manual layout, write a control in terms of a
  sibling (`Y: =Upper.Y + Upper.Height`, `Height: =Parent.Height - Self.Y`) so
  changing one size moves the rest. (Never `Self.Height` inside `Height`; see
  SKILL.md.)
- **Inside a gallery template use `Parent.TemplateWidth` and
  `Parent.TemplateHeight`**, never `Parent.Width` / `Parent.Height` (those
  are the whole gallery). Components and containers base their children on
  their own `Parent.Width` / `Parent.Height`.
- Known container issues (docs):
  - With `LayoutWrap` on, children's `AlignInContainer` is ignored.
  - With wrap off and overflow set to scroll on the main axis, use
    `LayoutJustifyContent.Start` or `SpaceBetween`; `Center` and `End` can
    leave children unreachable when the content is too wide.
  - Some container properties are hidden on children and ignored even when
    set in the formula bar.
  - The classic Data table, Charts and Add picture controls aren't supported
    in layout containers (the modern grid is used inside them in
    `ListPage.yml`). See `charts.md`.

## Card grids (`Variant: GridLayout`)

`GroupContainer@1.5.0` also has a `GridLayout` variant, used for a responsive
grid of cards. It appears three times in the reference screens
(`ListPage.yml` `EventsCardGrid1`; `FeatureLandingPage.yml` `QuickCardGrid1`
and `EventsCardGrid2`), each with `ModernCard@1.3.0` children that carry no
layout properties of their own. Other skills claim `GridLayout` is invalid on
`GroupContainer`; these screens show it isn't. The schema leaves `Variant` an
open string, so Studio is the authority.

Own properties, as the reference screens set them (N = number of cards, 3 in
the samples; `cols` = `If(App.Width < 640, 1, If(App.Width < 1024, 2, 3))`):

| Property | Value in the samples |
|---|---|
| `LayoutGridColumns` | `=cols` |
| `LayoutGridRows` | `=RoundUp(N / cols, 0)` |
| `LayoutGridRowMinHeight` | fixed (`140`) or by width (`If(App.Width < 640, 200, 220)`) |
| `LayoutGridColumnMinWidth` | `=(Parent.Width - 2 * <side padding> - (cols - 1) * <gap>) / cols - 4` |
| `LayoutGap` | `16` |
| `Height` | `=rows * rowMinHeight + Max(rows - 1, 0) * gap + <top padding + bottom padding>`, using the literal padding the container sets (see `layout-pitfalls.md`: padding properties aren't names in formulas) |

Also set `FillPortions: =0` (the height is explicit), `LayoutMinWidth` and
`LayoutMinHeight` of `16`, `DropShadow: =DropShadow.None`, and side padding of
`If(App.Width < 640, 16, 40)` (`PaddingTop: 0`, `PaddingBottom: 48`).

From the `canvas-apps` 3.1.1 grid guide (not yet confirmed in Studio):
set all four of `LayoutGridColumns`, `LayoutGridRows`, `LayoutGridColumnMinWidth`
and `LayoutGridRowMinHeight` (a stale or missing row count places cards
wrongly); reuse one column expression everywhere (columns, rows, `Height`);
keep at least 8 px padding on every side so card shadows aren't clipped; use
`ModernCard` for the cells; and if any child sets `LayoutGridColumnStart`,
`LayoutGridColumnEnd`, `LayoutGridRowStart` or `LayoutGridRowEnd`, position
every child, since mixing positioned and auto-flow children is unreliable.
Overlapping or jumping cards usually mean `LayoutGridRows` doesn't match the
row-count expression; a big empty area below means `Height` uses a larger
per-row amount than `LayoutGridRowMinHeight` or adds padding twice.

The container doesn't grow with its rows, so `Height` must be computed from
the row count as above. Two details in the reference screens don't match the
plugin's grid guide: they subtract `4` in `LayoutGridColumnMinWidth` (the
guide doesn't), and their `Height` adds `8 + 8` although they set
`PaddingTop: 0` and `PaddingBottom: 48` (the guide adds the real top and
bottom padding). Both are probably leftovers; confirm in Studio before
copying either form.

## Responsive table-like galleries

For tabular data in a gallery, the video lays out three options, easiest
first. All three use a flexible-height gallery (`Variant: VariableHeight` or
the `BrowseLayout_Flexible_*` name) so each row can have its own height.
Only the flexible-height gallery sizes rows from their content; the others
have a fixed `TemplateHeight`.

Common setup (video): `TemplatePadding: =0`; one `GroupContainer` row in the
template with `X: =0`, `Y: =0`, `Width: =Parent.TemplateWidth`, a small
`LayoutGap`, `ModernText` cells with `AutoHeight: =true` and a little left and
right padding. A header row is a copy of that container placed above the
gallery, not flexible-height, with `Width: =Parent.Width` and literal header
text in place of `ThisItem`.

Row height from the tallest cell (video): set the row container's `Height` to
`Max(cell1.Height, cell2.Height, ...) + 4`. With `LayoutWrap` on, use
`Max(cell1.Y + cell1.Height, cell2.Y + cell2.Height, ...)` instead, so cells
pushed down to a new line count.

1. **Scroll sideways** (simplest, least friendly). Set the screen's content
   container to `LayoutOverflowX: =LayoutOverflow.Scroll`. A scrollbar only
   appears when the content is wider than the container, so also: align the
   gallery to the start instead of stretching, set its `Width` to
   `Max(<last cell>.X + <last cell>.Width, Parent.Width)` (the `Max` keeps it
   filling the screen on desktop), and give the header container the
   gallery's width and start alignment so the headers don't stop short.
2. **Wrap** each row (cheap, but the wrapping can look arbitrary and number-
   heavy tables get hard to read). Turn on `LayoutWrap` on the row container,
   use the `Y + Height` row height above, and hide the now-pointless header on
   phones: `Visible: =Parent.Size > ScreenSize.Small`.
3. **Fork desktop and phone views (video's recommendation).** Put two
   containers in the template and show one at a time:
   - Desktop row (horizontal, the table row): `Visible: =Parent.Size > ScreenSize.Small`.
   - Phone row (vertical, `LayoutAlignItems.Stretch`, wrap off, smaller
     `LayoutGap`, only the key fields, optionally a heading row with an
     information button and a light background so it reads as a card):
     `Visible: =Parent.Size = ScreenSize.Small`.
   - Set the gallery `Width` back to stretch. The flexible-height gallery
     sizes each row to whichever container is visible, which is why this only
     works with that gallery type.
   - For a phone card, a `ModernCard` can replace the vertical container if
     it needs no custom text styling (`references/card.md`).

## Unverified (video only)

- Studio's `AutoHeight` on a text control sometimes doesn't recalculate in
  the editor (toggle it off and on to refresh); the video says the published
  app is correct. The docs do say the editor doesn't evaluate sizing
  formulas, but nothing about `AutoHeight` specifically.
- Row containers need `X` and `Y` set to 0 inside a template. A modern
  `GroupContainer` row is not documented either way; confirm in Studio.
- The layout and overflow property names above are the modern ones used in
  this skill's screens (`LayoutOverflowY` appears in `HeaderAndForm.yml`);
  `LayoutOverflowX` is its horizontal twin, not seen in a reference screen.
