# Breadcrumb: `ModernBreadcrumb@1.7.1` (preview)

A trail such as Home > Projects > Project details. Use it instead of a row of
buttons or links separated by chevrons. The control doesn't navigate and
doesn't know the screen history: you supply the trail and the `Navigate()`.
Preview: not for production apps without testing.

Sources: Microsoft Learn, `modern-control-breadcrumb` (checked 2026-12-18);
Studio's YAML for a newly inserted control (2026-12-18, same `@1.7.1` as the
docs). Not yet tested in Studio beyond insertion.

## Properties

| Property | Notes |
|---|---|
| `Items` | Ordered table; **the last record is the current location** (`ActiveItem`). Suggested shape `{Key, Value, Icon}` |
| `ItemDisplayText` | Per-row expression, default `=ThisItem.Value` |
| `ItemIcon` | Per-row Fluent icon name, default `=ThisItem.Icon`. Set `=""` when the table has no `Icon` column; don't leave a reference to a missing column |
| `OnSelect` | Runs on every click, including the current item and items in the overflow menu. Put navigation here |
| `OnChange` | Runs only when `SelectedItem` changes, before `OnSelect`. Leave empty when `OnSelect` navigates, or it navigates twice |
| `DisplayMode` | `View` / `Disabled` fire no events |
| `Font`, `Size`, `Color`, `FontWeight`, `Italic`, `Underline`, `Strikethrough` | Trail text. `Size` is a number (default 14) |
| `ActiveItemColor`, `ActiveItemSize`, `ActiveItemFontWeight` (default `Semibold`), `ActiveItemItalic` / `Underline` / `Strikethrough` | Style of the last record only. The Booleans don't inherit from the trail's |
| `BasePaletteColor` | Palette override |
| `AccessibleLabel` | Name of the navigation region, e.g. `="Project navigation"`. Set it; the default is generic |
| `Width`, `Height` | Default 300 × 48. Leading items move into an overflow menu when the trail doesn't fit |

Outputs: `SelectedItem` (the source record, all columns) and `ActiveItem` (the
last record). Selecting an earlier item changes `SelectedItem` only; the active
styling stays on the last record until `Items` changes. `Reset(ctl)` sets
`SelectedItem` back to the last record without firing `OnChange`.

Don't write the older names: `Selected`, `FontSize`, `CurrentItem*`,
`SelectedItem*` typography. `Default` exists but does nothing; there's no
`ItemKey`, per-item URL or max-items property.

## Example

Each screen gets its own trail ending at itself. Navigate on a stable `Key`,
not the display text.

```yaml
- nav_Breadcrumb_ProjectDetails:
    Control: ModernBreadcrumb@1.7.1
    Properties:
      Items: |-
        =Table(
          {Key: "home", Value: "Home", Icon: "Home"},
          {Key: "projects", Value: "Projects", Icon: ""},
          {Key: "details", Value: gblProject.Title, Icon: ""}
        )
      AccessibleLabel: ="Project navigation"
      OnSelect: |-
        =Switch(
          Self.SelectedItem.Key,
          "home", Navigate('Home Screen'),
          "projects", Navigate('Project List Screen')
        )
      Width: =480
```

For a deep or data-driven hierarchy, build `Items` in a named formula or UDF
and reuse it across screens.
