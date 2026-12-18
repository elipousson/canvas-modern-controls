# Card gallery: `ModernCardGallery@1.1.0` (preview)

A responsive grid of fixed-layout cards (title, subtitle, description, main
image, header image) with selection and optional collapsible groups. It's the
only modern gallery, but it has **no template**: you can't add child controls.
Use it for a simple tile view of records; use `Gallery@2.15.0` with a modern
template (`gallery.md`) when rows need badges, buttons, inputs, per-row height
or a custom layout. Preview: not for production apps without testing.

Sources: Microsoft Learn, `modern-control-card-gallery` (checked 2026-12-18).
The `@1.1.0` YAML pasted into Studio and worked (2026-12-18); the per-property
notes below are still from the docs. If Studio inserts a newer version, use it.

## Content (per-record expressions)

| Property | Notes |
|---|---|
| `Items` | Table of records. Prepare search and sort in the formula; the control has none. Virtualization doesn't fix delegation |
| `Title`, `Subtitle`, `Description` | **Defaults are `ThisItem.Title`, `ThisItem.Subtitle`, `ThisItem.Body`**: remap them to your columns. Use `=ThisItem.Column`, not `="Column"` |
| `Image`, `HeaderImage` | Defaults `ThisItem.Image` / `ThisItem.HeaderImage`. Set `=Blank()` when the table has no image column |
| `GroupBy` | Text expression per record (`=ThisItem.Team`). Default `""` = ungrouped. Every record needs a non-blank value when grouping: a mix of blank and named groups is an invalid state. Case-insensitive; groups appear in first-seen order |

## Selection and state

| Property | Notes |
|---|---|
| `Default` | A record from `Items`, not a table. Blank = nothing selected (it doesn't pick the first row) |
| `Selectable` | Default `true`; turns selection off |
| `SelectMultiple`, `ShowSelector` | Defaults `false` / `true`. Hiding the selector doesn't stop selection |
| `OnChange`, `OnSelect` | `Selected`/`SelectedItems` update, then `OnChange`, then `OnSelect`. Clicking the selected card again runs only `OnSelect` |
| `DisplayMode` | `View` allows keyboard navigation without changing selection |
| `LoadingStateText`, `EmptyStateText` | Messages while `Items` loads and when it's empty |
| `ShowScrollbar` | Default `true` |

Outputs: `Selected` (in multi-select, the last record in the selection, not
necessarily the last one clicked), `SelectedItems` (full source records),
`IsLoading` (only `Items` loading). `Reset(ctl)` restores `Default`; there's no
`DefaultSelectedItems`.

## Layout and style

| Property | Notes |
|---|---|
| `Width`, `Height` | Default 680 × 600 |
| `MinCardWidth` (240), `MaxColumns` (0 = no cap), `Gap` (16) | Column count comes from width; `MaxColumns` caps it but can't force more |
| `CardHeight` | Default 200, the same for every card. Size it for the longest content |
| `Padding*` | Blank = 8 at runtime; `0` removes it |
| `Fill`, `CardFill`, `SelectedCardFill`, `SelectedCardBorderColor`, `SelectedCardBorderThickness` (2) | Use `App.Theme.Colors` slots |
| `CardLayoutDirection` | `=LayoutDirection.Vertical` (default) / `Horizontal`: layout inside a card, not a horizontal list |
| `CardImagePlacement`, `CardImagePosition`, `CardImageRatio` | `=ImagePlacement.BeforeHeader` / `AfterHeader`; `=ImagePosition.Fill` etc.; ratio 0-1 of the card given to the image (0 hides it) |
| `CardBorderRadius` (16), `CardDropShadow` (`DropShadow.Regular`) | A single radius, like `ModernCard` |
| `TitleColor` / `SubtitleColor` / `DescriptionColor`, `TitleSize` (16) / `SubtitleSize` (14) / `DescriptionSize` (12) | Per slot |

## Accessibility

Set `AccessibleLabel` (the gallery), `ItemAccessibleLabel` (per card, e.g.
`=ThisItem.Title`), and `ImageAccessibleLabel` / `HeaderImageAccessibleLabel`
when images are shown. Arrow keys, Home and End move between cards.

## Example

```yaml
- gal_Projects_ProjectList:
    Control: ModernCardGallery@1.1.0
    Properties:
      Items: =SortByColumns(Filter(Projects, Status <> "Closed"), "Title")
      Title: =ThisItem.Title
      Subtitle: =ThisItem.Status
      Description: =ThisItem.Summary
      Image: =Blank()
      HeaderImage: =Blank()
      GroupBy: =Coalesce(ThisItem.Agency, "No agency")
      AccessibleLabel: ="Projects"
      ItemAccessibleLabel: =ThisItem.Title
      EmptyStateText: ="No open projects"
      CardHeight: =160
      MaxColumns: =3
      OnSelect: =Navigate('Project Details Screen')
```

Read the selection elsewhere as `gal_Projects_ProjectList.Selected.Title`.
