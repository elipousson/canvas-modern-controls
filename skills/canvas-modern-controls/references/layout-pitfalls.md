# Layout pitfalls (clipping, sizing, scrolling)

Adapted from the Microsoft `canvas-apps` plugin 3.1.1
(`references/LayoutGuide.md` and `GridLayoutGuide.md`, MIT,
github.com/microsoft/power-platform-skills), checked 2026-11-05. **Not yet
confirmed in Studio**: the rules come from a generator's
guidance and its quoted Studio errors. Where a rule conflicts with what
Studio does, Studio wins; update this file. The sections below apply to every
target device unless marked otherwise. Rules that only matter on touch devices
are collected under "Phone and tablet only" at the end (see "Target device" in
`SKILL.md`). A visible label on every required input is an accessibility rule,
not a phone rule, and applies everywhere (see `accessibility.md`). For
breakpoints and responsive galleries see `responsive-layout.md`.

These problems compile cleanly and show up only as clipped, overlapping or
unreachable content, so check them by reading the YAML.

## AutoLayout containers

- **Set `LayoutMinWidth` and `LayoutMinHeight` on every container.** The
  defaults are 250 and 100 and silently push containers wider or taller than
  intended. Use `0` (or a small number, as the reference screens do with `16`).
- **A child with a fixed `Width` or `Height` needs `FillPortions: =0`.** In an
  AutoLayout parent, without it the container overrides the size you set.
  Symptom: a fixed size is ignored.
- **Don't mix `ManualLayout` inside an `AutoLayout` container.**
- **A vertical AutoLayout with `LayoutAlignItems.Start` (or `Center`/`End`)
  sizes children to their intrinsic width**, which can cut a heading off
  horizontally while its `Text` is complete. Use
  `LayoutAlignItems: =LayoutAlignItems.Stretch` on the container, or
  `AlignInContainer: =AlignInContainer.Stretch` on the child.
- **Bare layout properties are not names in formulas.** A bare `LayoutGap`,
  `PaddingTop`, `PaddingBottom`, `PaddingLeft` or `PaddingRight` in a
  `Height`, `Width`, `X` or `Y` formula fails with `Name isn't recognized:
  'LayoutGap'`, and there is no `Self.LayoutGap`. Write the literal number the
  container sets (this applies to the `GridLayout` `Height` formula too).
  **Qualified padding is fine:** `Parent.PaddingLeft`, `Parent.PaddingRight`,
  `Self.PaddingTop` and `Self.PaddingBottom` compile in Studio (for example
  `Width: =Parent.Width - (Parent.PaddingLeft + Parent.PaddingRight)` and a
  panel `Height` that sums `Self.PaddingTop` and `Self.PaddingBottom`;
  confirmed with `compile_canvas` on 2026-11-12). Only
  the unqualified names and `Self.LayoutGap` are rejected. Prefer the
  qualified form over repeating a literal that can drift from the container's
  padding.
- **Don't read descendant `.Height` values in a parent `Height` when those
  descendants size from the parent** (circular). Compute from constants or
  collection counts. `AutoHeight` on a child doesn't grow a fixed-height
  parent.
  - **Symptom:** the parent's `Height` is `0` and Studio shows no error,
    though each child shows a real height when inspected (seen in Studio,
    2026-11-12). The cycle is indirect, so unlike `Height: =Self.Height` it
    gets no circular-reference error.
  - **Children that size from the parent:** `FillPortions` or
    `LayoutAlignItems.Stretch` in the height direction (including a row that
    turns vertical at a breakpoint), and `AutoHeight` text whose width the
    parent sets. Summing children with explicit `Height` values is fine.
  - **Fix:** give those children fixed heights and build the parent's height
    from the same constants and conditions, such as
    `Height: =If(wide, rowHeight, 2 * rowHeight + gap)`.

## Scrolling

A canvas screen doesn't scroll by itself; content taller than the screen is
unreachable. Put one root AutoLayout container on the screen, hold every
visible section in it, and let it scroll:

```yaml
- Root:
    Control: GroupContainer@1.5.0
    Variant: AutoLayout
    Properties:
      LayoutDirection: =LayoutDirection.Vertical
      LayoutOverflowY: =LayoutOverflow.Scroll
      LayoutMinWidth: =0
      LayoutMinHeight: =0
      Width: =Parent.Width
      Height: =Parent.Height
```

- A **direct** child of a scroll container needs `FillPortions: =0`, or it is
  pinned to the viewport height and clipped instead of scrolled. Give stacked
  sections explicit heights or let them size to content.
- A header or panel placed beside the root rather than inside it is outside
  the AutoLayout and can overlap the rest.
- Avoid nested scrollbars. In a full-width scroll container that holds a
  narrower, centered content column (a form or detail page), the **full-width container** owns the scrollbar and the column has
  none: no `LayoutOverflowY` on the column, `FillPortions: =0`, an explicit
  `Height` (sum of its visible children plus `Self.PaddingTop` and
  `Self.PaddingBottom`; without it a `FillPortions: =0` column collapses),
  `Width: =Min(Parent.Width, 640)`, `AlignInContainer: =AlignInContainer.Center`,
  and `LayoutMaxWidth: =` cleared. A column left at the default `FillPortions`
  is pinned to the viewport height, so its own overflow shows a scrollbar
  beside the content instead of at the window edge.

## Breakpoints

- **Write breakpoints directly in the layout property**
  (`If(App.Width < 640, ...)`, as the reference screens do). Don't set
  `varIsMobile` or `varColumns` in `OnVisible` and read them from
  `Width`/grid/`Visible`/direction properties: Studio can render before
  `OnVisible` runs and resizing doesn't re-run it. A grid that responds only
  after navigation has this cause.
- `App.Width` can describe the design canvas rather than the rendered width
  when the app is embedded or scales to fit. Keep required content safe if the
  wide branch stays active.
- A horizontal row with more than two substantive children needs a reflow
  plan: `LayoutWrap: =true`, or a direction switched by width in a local
  region. Check both branches: in the horizontal one, minimum widths plus gaps
  and padding must fit; in the vertical one, the container `Height` is the sum
  of children, gaps and padding (not `2 * Max(heights)`), and content-sized
  panels shouldn't be `FillPortions: =1`.

## Galleries

- `Gallery` has no AutoLayout variant, so controls placed directly in its
  template are positioned with fixed `X`/`Y` and don't reflow. Give the
  gallery **one child**, an AutoLayout `GroupContainer`, and build the row in
  it:

  ```yaml
  Children:
    - RowShell:
        Control: GroupContainer@1.5.0
        Variant: AutoLayout
        Properties:
          LayoutDirection: =LayoutDirection.Horizontal
          LayoutGap: =8
          LayoutMinWidth: =0
          LayoutMinHeight: =0
          Width: =Parent.TemplateWidth
          Height: =Parent.TemplateHeight
  ```

- `Parent.TemplateWidth` / `Parent.TemplateHeight` resolve only on a **direct
  child of the gallery** (the shell). Deeper, `Parent` is the shell and Studio
  says `Name isn't recognized: 'TemplateWidth'`. Inside the shell use
  `FillPortions`, or `Parent.Width` / `Parent.Height`. Use `Parent.TemplateWidth`
  once per gallery.
- Give a fixed-row gallery a **bounded numeric `Height`** with explicit
  `TemplateSize` and `TemplatePadding`, and let it scroll. Don't derive its
  height from `CountRows(...)` times `Self.TemplateHeight` or
  `Self.TemplatePadding`: exported apps reportedly rendered zero rows that
  way. Drive an empty-state `Visible` from the source or filter count, not
  `Self.AllItemsCount`.
- `TemplateSize` can be set but not read back; read `Self.TemplateHeight` or
  `Self.TemplateWidth` (from the third-party skill; unconfirmed).

## Clickable areas

`GroupContainer` has no `OnSelect`, so a container-built card can't be clicked. For a
clickable tile use `ModernCard`. Otherwise overlay a `ModernButton` at the same position
and size with `Appearance: =ButtonAppearance.Transparent` (give it an `AccessibleLabel`
that includes the row, as in `accessibility.md`). Don't make `ModernText` clickable.

## Text and badges

- **Set text `Color` wherever you set a container `Fill`.** Text doesn't
  inherit a contrasting color; a dark fill with default text is unreadable.
  Gallery rows are the easiest place to forget.
- Size a `ModernBadge`, status pill or KPI value for its **longest** value, not
  the shortest seed: `FillPortions: =0`, a `Width` or `LayoutMinWidth` that
  fits, and `Wrap: =false` for single-line text.
- Fixed-height text: `PaddingTop: =0`, `PaddingBottom: =0` and a `Height` of at
  least `Size * 1.5`.
- Don't hard-code a layout container's `Width` (`=1120` clips in a narrower
  window). Use `=Parent.Width` or `FillPortions`; reserve fixed sizes for icon
  boxes and avatars.
- Clear `DropShadow` (`=DropShadow.None`) on containers unless the design wants
  a shadow (from the third-party skill; the reference screens do this).

## Phone and tablet only

Skip this section for a fixed desktop app. Source: the `canvas-apps` plugin's
`TouchTarget44` and `HorizontalReflow` policies (not confirmed in Studio).

- **Touch targets are at least 44 px** in each interactive dimension: buttons,
  icon-only buttons, combo boxes, tappable badges and rows. Set `Height: =44`
  explicitly; modern controls default to about 32 px.
- **Rows must reflow at phone width.** Check the narrow branch of every
  horizontal row: minimum widths plus gaps and padding must fit, or the row must
  wrap, stack or scroll. Keep a record's identity, status and required action
  visible in a phone row (`responsive-layout.md`).
- **Content width, not window width.** With a sidebar, compute breakpoints from
  the content container's `Width` (for example `con_Content.Width`), not `App.Width`, or the wide branch stays active
  while the content is already narrow.
