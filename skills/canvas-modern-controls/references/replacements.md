## Don't use this, use that

Rows whose "Don't use" control is a `0.0.x` version are previous versions of
modern controls, not classic ones (see SKILL.md, "Previous versions of modern
controls"). Use the new control for new work; update existing ones in Studio.
`Label@`, `Form@` and `Classic/*` are classic.

| Don't use | Use | Notes |
|---|---|---|
| `Text@0.0.51`, `Label@2.5.1` | `ModernText@1.0.0` | `Color`, `Size`, `FontWeight`, `Fill`, `Padding*`, `Radius*`, `Wrap`, `AutoHeight`, `Align`, `VerticalAlign`. No `Tooltip` or `DisplayMode`. |
| `Button@0.0.45` | `ModernButton@1.0.0` | `Appearance: =ButtonAppearance.Primary` / `Secondary` / `Outline` / `Subtle` / `Transparent`; `Layout: =ButtonLayout.IconOnly` etc.; `Icon` + `IconStyle: =IconStyle.Outline` / `Filled`. |
| `Badge@0.0.24` | `ModernBadge@1.0.0` | `Content` (valid to set; don't read it back with `Self.Content`: Studio says "'Content' isn't recognized"; repeat the expression or use a variable instead. The formula-bar note "This formula uses scope, which is not currently supported for evaluation" on a gallery formula is only the preview skipping `ThisItem`, not an error), `Intent: =BadgeIntent.*`, `Appearance: =BadgeAppearance.Filled` / `Ghost` / `Outline` / `Tint`, `Shape: =BadgeShape.*`. |
| `TextInput@0.0.54` | `ModernTextInput@1.1.2` | `Default`, `Placeholder`, `Type: =TextInputType.SingleLine` / `Multiline` / `Password` / `Search`; output is `Text`; `MaxLength`, `Required`, `ValidationState`. `OnChange` fires on blur only; `TriggerOutput` (default `Keypress`; `Delayed` in forms) controls when `.Text` updates. |
| `NumberInput@2.9.12` | `ModernNumberInput@1.1.2` | `Default`, `Value` (output), `Min`, `Max`, `Step`, `Precision: =DecimalPrecision.'2'`, `HintText`. `TriggerOutput` was removed; `OnChange` fires on blur and step clicks. |
| `DatePicker@0.0.46` | `ModernDatePicker@1.0.2` | `SelectedDate`, `Format`, `StartDate`, `EndDate`, `Required`, `ValidationState`. |
| `ComboBox@0.0.51`, `Dropdown` (classic) | `ModernCombobox@1.1.2` (multi-select, or a long list that needs search), `ModernDropdown@1.0.0` (single pick from a list), `ModernRadio@1.0.0` (a few options that should all be visible). See "Choosing a selection control" below | Combobox: `SelectMultiple` defaults to `true` (set `=false` for single select), `InputTextPlaceholder`, `ItemDisplayText` (replaces `Fields`), `DelayOutput` (replaces `TriggerOutput`), `DefaultSelectedItems`. Dropdown: `Default` (replaces `DefaultSelectedItems`). |
| Classic Checkbox / Toggle / Slider / Rating | `ModernCheckbox`, `ModernToggle`, `ModernSlider@1.0.0`, `ModernRating` | `Checked`, `OnCheck` / `OnUncheck`, `Label`. Slider: `Default` sets the start, `Value` is output. |
| `Attachments@2.3.0` (classic) | `ModernAttachments@1.3.0` | Preview. Stages files; `Items`, `MaxAttachments`, `MaxAttachmentSize` (MB), `AcceptedFileTypes`, `Attachments` / `AttachmentsCount` / `IsUploading` outputs, `OnAddFile` (once per file), `OnRemoveFile`, `OnError`. Works outside a form; save with `Patch` or `SubmitForm`. See `attachments.md`. |
| `Progress@1.1.34` | `ModernProgressBar@1.0.0` | Inputs: `Value` (default 50), `Max` (default 100), `Indeterminate`, `ProgressColor: =ProgressColor.Brand` / `Success` / `Warning` / `Error`, `Thickness: =ProgressThickness.Medium` / `Large`, `Shape: =ProgressShape.Rounded` / `Square`, `Tooltip`. No `ValidationState`, no `OnChange`, no label or percent text (add a `ModernText` or `ModernBadge`). **Don't read `.Max` or `.Value` from other controls** (one app broke when it did): repeat the formula or compute from data. |
| `Header@0.0.44` (modern, keep) | Nothing required. A `GroupContainer@1.5.0` AutoLayout bar only if the screen needs custom colors or navigation | Modern Header: `Title`, `Logo`, `IsLogoVisible`, `IsProfilePictureVisible`, `Style`, `BasePaletteColor`, `OnSelectLogo`. Can't customize colors or navigate; add it to each screen (checked against Microsoft Learn 2026-11-04). |
| `Table@1.0.278` + `TableDataField@1.5.0` (modern, keep) | Optional: `ModernDataGrid@1.5.2` + `ModernDataGridColumn@1.2.0` | The modern Table is read-only with `Items`, `Selected`, `OnSelect`, `ReflowBehavior`, `EnableSorting`, `ShowFooter` and is pre-release; Microsoft recommends the Data Grid for new tabular work. Not a drop-in swap: the grid has no `OnSelect` and its column `Text` can't use aggregates. Migrate one grid at a time and test in Studio. `TableDataField@1.5.0` properties (Studio property list, 2026-11-04): `CanGrow`, `ContentLanguage`, `FieldDisplayName`, `FieldName`, `FieldType`, `HeaderText`, `Order`, `Visible`, `Width`; no `Tooltip`. `FieldType` codes seen on SharePoint sources: `"s"` text and text-calculated, `"n"` currency/number, `"$"` number shown as currency, `"D"` date, `"b"` boolean, `"e"` enum-like flags, `"![Value:s]"` choice. Grid column `Variant: Textual`; `FieldDisplayName`, `Text`, `Width`, `Visible`, `IsLocked`. Grid has `Searchable`, `Sortable`, `SelectMultiple`, `Selected`; `Searchable`, `SelectMultiple` and `ShowSelector` default to `false`, `Sortable` to `true`. See `data-grid.md`. |
| Tabs built from a Gallery or buttons | `ModernTabList@1.0.2` | `Items`, `Default` (**a record from `Items`: `={Value: "Details"}`, not `="Details"`**; Microsoft's example is wrong; both `Items: =["Item1", "Item2"]` and `Items: =Table({Value: "Item1"}, {Value: "Item2"})` work in Studio (confirmed 2026-10-30) with `Default: ={Value: "Item1"}`), `Selected.Value`, `OnChange`, `Appearance: =TabListAppearance.*` (Transparent / Subtle / SubtleCircular / FilledCircular; not Underline or Filled). |
| `Form@2.4.4` + `TypedDataCard@1.0.7` | `ModernForm` (same `DataSource` / `Item` / `DefaultMode`, same `SubmitForm` / `NewForm` functions) | Only when a form is really needed; many apps use their own labelled-input components instead. |
| `Image@2.2.3` for avatars | `ModernAvatar@1.1.0` | `Name`, `Image`, `Badge: =PresenceBadge.*`, `Shape: =AvatarShape.*`. Use `Image@2.2.3` only for real pictures: there is no modern Image. |
| `Classic/Icon@2.5.0` | `ModernIcon@1.1.1` | `Icon: ="Delete"` (Fluent name; classic `Icon.*` values map automatically), `IconStyle: =IconStyle.Filled` / `Outline`, `IconColor`, `Rotation`, `OnSelect` (makes it a button), `AccessibleLabel`, `Tooltip`. Use `ModernButton` with `ButtonLayout.IconOnly` when it's clearly a button, and `ModernInformationButton@1.0.1` for help flyouts. |
| `Rectangle@2.3.0` (backgrounds, dividers, selection bars) | `GroupContainer@1.5.0` with `Fill` / border properties | A 1px-high container with `Fill` makes a divider. |
| A hyperlink styled from a Label | `ModernLink@1.0.0` | `Text`, `Url`, `Type: =LinkAppearance.Default` / `Subtle`. |
| Hand-built info cards | `ModernCard@1.3.0` | `Title`, `Subtitle`, `Description`, `Image`, `HeaderImage`, `OnSelect`. Only for simple tiles. See `card.md`. |
| Rows of hand-built buttons for a toolbar | `Toolbar@2.0.5` | This is the modern Toolbar (Microsoft Learn has no page for it yet). Not a "don't use" control. See `toolbar.md`. |

### Property-name and value rules (apply to every modern control)

See "Updates since February 2026" below for the full tables.

- Use the new names: `Color` (not `FontColor`), `Size` (not `FontSize`),
  `Italic` / `Underline` / `Strikethrough` (not `FontItalic` etc.),
  `RadiusTopLeft` / `RadiusTopRight` / `RadiusBottomLeft` / `RadiusBottomRight`
  (not `BorderRadius`, except on `ModernCard`, which keeps a single `BorderRadius`
  and has no `Radius*`).
- Use typed enums, not strings: `=ButtonAppearance.Primary`, not
  `="Primary"`; `=IconStyle.Filled`, not `="Filled"`;
  `=LabelPosition.After`; `=ValidationState.Error`;
  `=Layout.Vertical`; `=LayoutDirection.Horizontal`.
- Exception: a few controls still take strings (for example
  `ModernAvatar` `Appearance: ="Brand"`, and the item columns of `Toolbar`).
  When unsure, check the docs table or `describe_control`.
- The version in a Microsoft example is not the current one (the Combobox
  example says `@1.0.0`; current is `@1.1.2`). Take the version from Studio
  or an existing control in the app.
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
