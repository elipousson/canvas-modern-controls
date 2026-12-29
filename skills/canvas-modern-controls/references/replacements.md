## Don't use this, use that

Rows whose "Don't use" control is a `0.0.x` version are previous versions of
modern controls, not classic ones (see SKILL.md, "Previous versions of modern
controls"). Use the new control for new work; update existing ones in Studio.
`Label@`, `Form@` without `Variant: Modern`, and `Classic/*` are classic.

| Don't use | Use | Notes |
|---|---|---|
| `Text@0.0.51`, `Label@2.5.1` | `ModernText@1.0.2` | `Color`, `Size`, `FontWeight`, `Fill`, `Padding*`, `Radius*`, `Wrap`, `AutoHeight`, `Align`, `VerticalAlign`, `DisplayMode`. No `Tooltip` (the app template for `@1.0.0` lists `DisplayMode` but not `Tooltip`, `Role` or `Live`). |
| `Button@0.0.45` | `ModernButton@1.0.0` | `Appearance: =ButtonAppearance.Primary` / `Secondary` / `Outline` / `Subtle` / `Transparent`; `Layout: =ButtonLayout.IconOnly` etc.; `Icon` + `IconStyle: =IconStyle.Outline` / `Filled`. |
| `Badge@0.0.24` | `ModernBadge@1.0.0` | `Content` (valid to set; don't read it back with `Self.Content`: Studio says "'Content' isn't recognized"; repeat the expression or use a variable instead. The formula-bar note "This formula uses scope, which is not currently supported for evaluation" on a gallery formula is only the preview skipping `ThisItem`, not an error), `Intent: =BadgeIntent.*`, `Appearance: =BadgeAppearance.Filled` / `Ghost` / `Outline` / `Tint`, `Shape: =BadgeShape.*`. |
| `TextInput@0.0.54` | `ModernTextInput@1.1.4` | `Default`, `Placeholder`, `Type: =TextInputType.SingleLine` / `Multiline` / `Password` / `Search`; output is `Text`; `MaxLength`, `Required`, `ValidationState`. `OnChange` fires on blur only; `TriggerOutput` (default `Keypress`; `Delayed` in forms) controls when `.Text` updates. |
| `NumberInput@2.9.12` | `ModernNumberInput@1.1.2` | `Default`, `Value` (output), `Min`, `Max`, `Step`, `Precision: =DecimalPrecision.'2'`, `HintText`. `TriggerOutput` was removed; `OnChange` fires on blur and step clicks. |
| `DatePicker@0.0.46` | `ModernDatePicker@1.0.2` | `SelectedDate`, `Format`, `StartDate`, `EndDate`, `Required`, `ValidationState`. |
| `ComboBox@0.0.51`, `Dropdown` (classic) | `ModernCombobox@1.1.3` (multi-select, or a long list that needs search), `ModernDropdown@1.0.0` (single pick from a list), `ModernRadio@1.0.0` (a few options that should all be visible). See "Choosing a selection control" below | Combobox: `SelectMultiple` defaults to `true` (set `=false` for single select), `InputTextPlaceholder`, `ItemDisplayText` (replaces `Fields`), `DelayOutput` (replaces `TriggerOutput`), `DefaultSelectedItems`. Dropdown: `Default` (replaces `DefaultSelectedItems`). |
| Classic Checkbox / Toggle / Slider / Rating | `ModernCheckbox`, `ModernToggle`, `ModernSlider@1.0.0`, `ModernRating` | `Checked`, `OnCheck` / `OnUncheck`, `Label`. Slider: `Default` sets the start, `Value` is output. |
| `Attachments@2.3.0` (classic) | `ModernAttachments@1.3.0` | Preview. Stages files; `Items`, `MaxAttachments`, `MaxAttachmentSize` (MB), `AcceptedFileTypes`, `Attachments` / `AttachmentsCount` / `IsUploading` outputs, `OnAddFile` (once per file), `OnRemoveFile`, `OnError`. Works outside a form; save with `Patch` or `SubmitForm`. See `attachments.md`. |
| `Progress@1.1.34` | `ModernProgressBar@1.0.0` | Inputs: `Value` (default 50), `Max` (default 100), `Indeterminate`, `ProgressColor: =ProgressColor.Brand` / `Success` / `Warning` / `Error`, `Thickness: =ProgressThickness.Medium` / `Large`, `Shape: =ProgressShape.Rounded` / `Square`, `Tooltip`. No `ValidationState`, no `OnChange`, no label or percent text (add a `ModernText` or `ModernBadge`). **Don't read `.Max` or `.Value` from other controls** (one app broke when it did): repeat the formula or compute from data. |
| `Header@0.0.44` (modern, keep) | Nothing required. A `GroupContainer@1.5.0` AutoLayout bar only if the screen needs custom colors or navigation | Modern Header: `Title`, `Logo`, `IsLogoVisible`, `IsProfilePictureVisible`, `Style`, `BasePaletteColor`, `OnSelectLogo`. Can't customize colors or navigate; add it to each screen (checked against Microsoft Learn 2026-11-04). |
| `Table@1.0.278` + `TableDataField@1.5.0` (modern, keep) | Optional: `ModernDataGrid@1.5.2` + `ModernDataGridColumn@1.2.0` | The modern Table is read-only with `Items`, `Selected`, `OnSelect`, `ReflowBehavior`, `EnableSorting`, `ShowFooter` and is pre-release; Microsoft recommends the Data Grid for new tabular work. Not a drop-in swap: the grid has no `OnSelect` and its column `Text` can't use aggregates. Migrate one grid at a time and test in Studio. `TableDataField@1.5.0` properties (Studio property list, 2026-11-04): `CanGrow`, `ContentLanguage`, `FieldDisplayName`, `FieldName`, `FieldType`, `HeaderText`, `Order`, `Visible`, `Width`; no `Tooltip`. `FieldType` codes seen on SharePoint sources: `"s"` text and text-calculated, `"n"` currency/number, `"$"` number shown as currency, `"D"` date, `"b"` boolean, `"e"` enum-like flags, `"![Value:s]"` choice. Grid column `Variant: Textual`; `FieldDisplayName`, `Text`, `Width`, `Visible`, `IsLocked`. Grid has `Searchable`, `Sortable`, `SelectMultiple`, `Selected`; `Searchable`, `SelectMultiple` and `ShowSelector` default to `false`, `Sortable` to `true`. See `data-grid.md`. |
| Tabs built from a Gallery or buttons | `ModernTabList@1.0.2` | `Items`, `Default` (**a record from `Items`: `={Value: "Details"}`, not `="Details"`**; Microsoft's example is wrong; both `Items: =["Item1", "Item2"]` and `Items: =Table({Value: "Item1"}, {Value: "Item2"})` work in Studio (confirmed 2026-10-30) with `Default: ={Value: "Item1"}`), `Selected.Value`, `OnChange`, `Appearance: =TabListAppearance.*` (Transparent / Subtle / SubtleCircular / FilledCircular; not Underline or Filled). |
| Classic `Form@2.4.4` (no `Variant`) + `TypedDataCard@1.0.7` | The modern form: still `Form@2.4.4`, with `Variant: Modern` (not a `ModernForm` control). See "The modern form" below | Same `DataSource` / `Item` / `DefaultMode: =FormMode.Edit` / `New` / `View`, same `SubmitForm` / `NewForm` / `EditForm` / `ViewForm` / `ResetForm`. Events `OnSuccess`, `OnFailure`, `OnReset`; outputs `Mode`, `Unsaved` (warn before leaving), `Updates`, `Valid`, `Error`, `ErrorKind`, `LastSubmit` (the saved record with its new ID). Only when a form is really needed; many apps use their own labelled-input components instead. |
| `Image@2.2.3` for avatars | `ModernAvatar@1.1.0` | `Name`, `Image`, `Badge: =PresenceBadge.*`, `Shape: =AvatarShape.*`. Use `Image@2.2.3` only for real pictures: there is no modern Image. |
| `Classic/Icon@2.5.0` | `ModernIcon@1.1.3` | `Icon: ="Delete"` (Fluent name; classic `Icon.*` values map automatically), `IconStyle: =IconStyle.Filled` / `Outline`, `IconColor`, `Rotation`, `OnSelect` (makes it a button), `AccessibleLabel`, `Tooltip`. Use `ModernButton` with `ButtonLayout.IconOnly` when it's clearly a button, and `ModernInformationButton@1.0.1` for help flyouts. |
| `Rectangle@2.3.0` (backgrounds, dividers, selection bars) | `GroupContainer@1.5.0` with `Fill` / border properties | A 1px-high container with `Fill` makes a divider. |
| A hyperlink styled from a Label | `ModernLink@1.0.0` | `Text`, `Url`, `Type: =LinkAppearance.Default` / `Subtle`. |
| Hand-built info cards | `ModernCard@1.3.0` | `Title`, `Subtitle`, `Description`, `Image`, `HeaderImage`, `OnSelect`. Only for simple tiles. See `card.md`. |
| A `Gallery@2.15.0` that only shows title / subtitle / description / image tiles | `ModernCardGallery@1.1.0` (preview) | Not a template gallery: no child controls, one `CardHeight` for every card. `Title` / `Subtitle` / `Description` default to `ThisItem.Title` / `Subtitle` / `Body`: remap them. `Image: =Blank()` when there's no image column. `GroupBy` (every value non-blank), `Default` (a record), `SelectMultiple`, `Selected`, `SelectedItems`, `EmptyStateText`. See `card-gallery.md`. |
| Loading text, an animated GIF, or a classic loading label | `ModernSpinner@1.1.0` | `Label`, `AccessibleLabel` (defaults to `Label`), `LabelPosition: =SpinnerLabelPosition.After` (default) / `Before` / `Above` / `Below`, `Appearance: =SpinnerAppearance.Primary` (default) / `Inverted` (on dark fills; enum confirmed in Studio 2026-12-18, `@1.1.0` is what Studio inserts), `Size`, `Color`. Bind `Visible` to a loading variable set around the data call. Measurable progress: `ModernProgressBar`. Older spinners use `FontSize` / `FontColor` and a string `LabelPosition`; update them in Studio. |
| Hand-built KPI tile (container + value text + badge) | `ModernMetricCard@1.2.0` (preview) | `Title`, `DisplayText` (text you format), `Description`, `TrendValue`, `TrendText`, `TrendType: =MetricCardTrendType.Positive` / `Negative` / `Neutral`, `HighlightPosition`. Uses `Radius*`, not `BorderRadius`. New cards carry sample trend values. See `metric-card.md`. |
| A trail of links or buttons with chevrons | `ModernBreadcrumb@1.7.1` (preview) | `Items` (last record is the current page), `ItemDisplayText`, `ItemIcon` (`=""` if no icon column), `OnSelect` + `Self.SelectedItem.Key` to navigate, `ActiveItem*` styling. Doesn't navigate on its own. See `breadcrumb.md`. |
| Avatar + name/title text in a container | `ModernPersona@1.2.2` (preview) | `Name`, `Caption`, `Details` (defaults are the signed-in user: set them), `Image`, `Presence: =PresenceBadge.*`, `TextPosition: =PersonaTextPosition.*`, `Appearance: =AvatarColor.*`. See `people.md`. |
| A row of `ModernAvatar`s or a horizontal gallery of people | `ModernAvatarGroup@1.3.1` (preview) | `Items` + `ItemName` / `ItemImage` / `ItemInitials` / `ItemPresence` / `ItemColor` / `ItemTooltip` (defaults are lower-case `ThisItem.name` etc.), `ItemPresence` is a string (`"available"`), not `PresenceBadge`; `MaxInlineItems`, `Layout: =AvatarGroupLayout.Stack` / `Spread`, `Selected`. See `people.md`. |
| `RichTextEditor@2.7.1` (no modern version, keep) | Nothing; `ModernTextInput` `Type: =TextInputType.Multiline` only for plain text | `Default` (HTML in), `HtmlText` (HTML out), `AccessibleLabel`, `EnableSpellCheck`. Replace Studio's inserted `BorderColor: =RGBA(...)` with a theme slot. See `rich-text-editor.md`. |
| Rows of hand-built buttons for a toolbar | `Toolbar@2.0.5` | This is the modern Toolbar (Microsoft Learn has no page for it yet). Not a "don't use" control. See `toolbar.md`. |

### The modern form

Studio (2026-12-18) inserts a modern Edit form as the same `Form@2.4.4` control with a
`Variant`, and each field as a `TypedDataCard@1.0.8` with a modern variant whose
children are modern controls. Learn's form page has no YAML; this is Studio's output,
trimmed:

```yaml
- frm_CostCenter_EditCostCenter:
    Control: Form@2.4.4
    Variant: Modern
    Layout: Vertical
    Properties:
      DataSource: ='Capital Cost Center'
    Children:
      - Cost Center_DataCard1:
          Control: TypedDataCard@1.0.8
          Variant: ModernTextualEdit
          IsLocked: true
          Properties:
            DataField: ="CostCenter"
            Default: =ThisItem.'Cost Center'
            DisplayName: =DataSourceInfo([@'Capital Cost Center'], DataSourceInfo.DisplayName, CostCenter)
            MaxLength: =DataSourceInfo([@'Capital Cost Center'], DataSourceInfo.MaxLength, CostCenter)
            Required: =false
            Update: =DataCardValue1.Text
          Children:
            - DataCardKey1:          # MetadataKey: FieldName, ModernText, Text: =Parent.DisplayName
            - DataCardValue1:        # MetadataKey: FieldValue, ModernTextInput
            - ErrorMessage1:         # MetadataKey: ErrorMessage, ModernText, Text: =Parent.Error
            - StarVisible1:          # MetadataKey: FieldRequired, ModernText "*"
```

- `Layout: Vertical` and each card's `IsLocked` are top-level keys like `Variant`, not
  properties. Each card child has a `MetadataKey` (`FieldName`, `FieldValue`,
  `ErrorMessage`, `FieldRequired`) that ties it to the card; keep it when editing.
- Card variants seen: `ModernTextualEdit` (`ModernTextInput`, `Update: =DataCardValueN.Text`)
  and `ModernDateEdit` (`ModernDatePicker` with `DefaultDate: =Parent.Default`,
  `IsEditable: =true`; `Update: =DataCardValueN.SelectedDate`). Other column types
  will have their own `Modern*` variants; insert the field in Studio to get one.
- Cards in a form are placed on a grid: `X` and `Y` are the column and row
  (`X: =2`, `Y: =1`), not pixels.
- Studio adds `BorderColor: =RGBA(0, 18, 107, 1)` to the form and every card; replace
  it with a theme slot (`theming.md`) or delete it. The required star uses
  `Color.Red`; move it to the app's error color if it has one.
- Studio's own children are `ModernText@1.0.2` and `ModernTextInput@1.1.4`, newer
  than the versions this skill pins. In an app that already uses another version of
  the same control, follow "Which version wins" in SKILL.md and check in Studio.
- The checker accepts `Form@` and `TypedDataCard@` only with a `Modern*` `Variant`.

### Creator Kit (Power CAT) code components

The [Creator Kit](https://github.com/microsoft/powercat-code-components) adds Fluent UI code
components. In YAML they are `Control: CodeComponent` with `ComponentName:
cat_PowerCAT.<Name>`; in Studio's insert pane some share a name with a modern control
(Breadcrumb, Card, Persona, Spinner), so check which one was inserted. Several now have a
modern equivalent; the checker gives a `warn:` line for each. They still work: replace
them in new work, and in existing screens only when asked, after checking that the modern
control covers what the screen uses.

| Power CAT component | Modern control |
|---|---|
| `PowerCAT.Breadcrumb` | `ModernBreadcrumb` (preview, `breadcrumb.md`) |
| `PowerCAT.Card` | `ModernCard` (`card.md`) |
| `PowerCAT.Facepile` | `ModernAvatarGroup` (preview, `people.md`) |
| `PowerCAT.Icon` | `ModernIcon`, or an icon-only `ModernButton` |
| `PowerCAT.Persona` | `ModernPersona` (preview, `people.md`) |
| `PowerCAT.Pivot` | `ModernTabList` |
| `PowerCAT.ProgressIndicator` | `ModernProgressBar` (`progress-bar.md`) |
| `PowerCAT.SearchBox` | `ModernTextInput` with `Type: =TextInputType.Search` |
| `PowerCAT.SpinButton` | `ModernNumberInput` |
| `PowerCAT.Spinner` | `ModernSpinner` |

No close modern equivalent yet, so no warning: CommandBar (`Toolbar` has no menus),
DetailsList (`ModernDataGrid` lacks several of its features), Nav, SubwayNav, ContextMenu,
Picker, PeoplePicker, TagList, Calendar, the charts, Elevation, KeyboardShortcuts,
ResizableTextarea, AutoWidthLabel, MaskedTextField, Shimmer and FluentMessageBar.

Don't add these:

- **Copilot answer** (preview): Microsoft stopped allowing it in new apps on
  2026-02-02, and existing ones will stop being supported. Microsoft points to
  Copilot in canvas apps instead.

### Property-name and value rules (apply to every modern control)

See "Updates since February 2026" below for the full tables.

- Use the new names: `Color` (not `FontColor`), `Size` (not `FontSize`),
  `Italic` / `Underline` / `Strikethrough` (not `FontItalic` etc.),
  `RadiusTopLeft` / `RadiusTopRight` / `RadiusBottomLeft` / `RadiusBottomRight`
  (not `BorderRadius`, except on `ModernCard`, which keeps a single `BorderRadius`
  and has no `Radius*`).
- **Don't copy a classic `Size` number unchanged; multiply it by about 1.33.** At
  the same number, modern text is smaller. Matching screenshots of a classic
  screen and its converted copy measured 1.32 to 1.35 times larger in the
  classic one (`Label` against `ModernText` and `ModernButton`, Open Sans,
  2026-12-29). That is the ratio of a point to a pixel, although Microsoft's
  Text page describes `Size` as points. Nothing reports an error; the text just
  comes out smaller.

  | Classic `Size` | 10 | 11 | 12 | 13 | 14 | 16 | 18 |
  |---|---|---|---|---|---|---|---|
  | Modern `Size` | 13 | 15 | 16 | 17 | 19 | 21 | 24 |

  Recheck heights computed from the text size (such as `=Self.Size * 2`), since
  they grow with it. If the app keeps its sizes in a shared record, add a second
  set for modern controls while both kinds are in use.
- Use typed enums, not strings: `=ButtonAppearance.Primary`, not
  `="Primary"`; `=IconStyle.Filled`, not `="Filled"`;
  `=LabelPosition.After`; `=ValidationState.Error`;
  `=Layout.Vertical`; `=LayoutDirection.Horizontal`.
- Exception: a few controls still take strings (for example
  `ModernAvatar` `Appearance: ="Brand"`, while `ModernPersona` and
  `ModernAvatarGroup` take `=AvatarColor.Brand`; and the item columns of `Toolbar`).
  When unsure, check the docs table or `describe_control`.
- The version in a Microsoft example is not the current one (the Combobox
  example says `@1.0.0`; current is `@1.1.3`). In an existing app, use the
  app's version; otherwise the newest in `control-versions.json`.
- `ModernText` has no `Tooltip` property. Wrap in a control that has one or
  drop the tooltip (Studio error PA2108).
- Custom component `Event` properties need a non-empty `Default`
  (`Default: =false`), or Studio rejects the paste (PA2231).
- Quote values that contain `: ` or ` #` with a `|-` block scalar, or the
  YAML won't parse.
### Components have no context variables

Inside a component (`ComponentDefinitions`), `UpdateContext` and `loc*` variables are not recognized (Studio: "Name isn't valid. 'locSelectedKey' isn't recognized"). Use `Set()` with a global `var*` name, as `cmp_Fluent2Nav` does, or an input/output property.

### Dropdown and combobox formulas

- `ItemDisplayText` and `ItemKey` are evaluated once per row with `ThisItem` in scope. Give
  an expression (`ItemDisplayText: =ThisItem.Value`), not a quoted column name
  (`="Value"`), which makes every option show that text or render blank. Omit it when
  `Items` is a single-column table.
- `Default` can't read `Self.Items`. Give it a value or record compatible with `Items`, or
  derive it from the same expression, e.g. `Default: =First(colStatus)`.

### Choosing a selection control

Pick by how the user needs to choose, not by a fixed option count:

- **Radio** (or visible choice buttons): a short, fixed set where seeing every option helps
  the decision. Stop when the options no longer fit without crowding the layout; there is
  no tested cutoff, and a handful is usually the limit.
- **Dropdown**: a single pick from a set too long to show, with no need to type to find it.
- **Combobox**: only for a long list that benefits from search, for multi-select, or when
  free-form entry is required. Don't use it for a short fixed set just because it is a
  modern control; `SelectMultiple` also defaults to `true`.
- Give a required field a valid initial selection when the business rule allows one.
- A filled `Items` table is not enough: confirm the control commits a selection when the
  user clicks or taps an option, and test a filter with two matching rows and one
  non-matching row.
