---
name: canvas-modern-controls
description: Use before writing, editing, reviewing, or debugging any Power Apps canvas app source - .pa.yaml, screen/component .yml, or App Formulas .fx, or an exported .msapp or solution .zip - so only current Modern* controls and property names are used (no Label@, Form@, Classic/*, Rectangle@, or pre-2026 Text@/Button@/TextInput@ versions). Also use for errors pasting YAML into Studio (PA1001, PA2108, PA2231), Studio's Accessibility checker, galleries, data grids, forms, toolbars, navigation, themes/App.Theme, Fluent icon names, responsive layout, and component definitions - even a one-control tweak or when the user only says "fix this Power Apps screen" or "add a screen". Works offline from files; use alongside the canvas-apps plugin when a Studio session is connected. Not for Power Automate, SharePoint list design, or Power Fx questions with no canvas YAML.
---

# Canvas App YAML: modern controls only

Generated canvas YAML tends to fall back to classic controls and to older
versions of modern ones. Read this first, open only the reference you need, then
run the checker. Studio wins over this skill: if Studio rejects something the
skill allows (or accepts what it forbids), tell the user and fix the reference.

## Sources

- YAML format: [Source code files for canvas apps (pa.yaml)](https://learn.microsoft.com/en-us/power-apps/maker/canvas-apps/power-apps-yaml), schema in `references/pa.schema.yaml` ([PowerApps-Tooling](https://github.com/microsoft/PowerApps-Tooling/tree/master/schemas/pa-yaml/v3.0))
- Formulas in YAML: [yaml-formula-grammar](https://github.com/microsoft/Power-Fx/blob/main/docs/yaml-formula-grammar.md); more in the [Power Fx docs](https://github.com/microsoft/Power-Fx/tree/main/docs) (`expression-grammar.md`, `operators.md`, `data-types.md`, `variables.md`)
- Control property tables were summarized from Microsoft Learn (modern controls, checked 2026-11).

## Target device

Decide this once, before applying layout advice. Most of the skill (control
choice, YAML errors, naming, theming, formulas, icons, the checker) does not
depend on it; layout, sizing and touch advice does.

1. Infer it from the app: the Display settings (Tablet or Phone layout), whether
   screens use fixed widths or `App.Width` / `Parent.Size` breakpoints, and what
   existing screens already do. In an existing app, keep that choice.
2. If it can't be inferred and the request depends on it (a new app, a new
   screen, or a responsive question), ask one question: desktop only, tablet,
   phone, or mixed?
3. If it still isn't known, treat it as mixed and responsive, and say so.

| Target | Apply | Skip |
|---|---|---|
| Desktop only | `layout-pitfalls.md` (all but "Phone and tablet only"), wrapping and scrolling parts of `responsive-layout.md` | 44 px touch targets, phone rows, mobile sizing notes |
| Tablet, phone or mixed | Everything, including `responsive-layout.md` and "Phone and tablet only" in `layout-pitfalls.md` | Nothing |

Accessibility (`accessibility.md`), including a visible label on every required
input, applies to every device.

## Starting from an exported app

A solution `.zip` (Solutions > Export) or an app's `.msapp` holds the app's YAML
in `Src/*.pa.yaml`. Don't unzip it by hand; first ask what the user wants:

- **Audit or review only**: don't ask where to put anything. Pass the export
  straight to the checker (`check_canvas_yaml.py app.msapp` or `solution.zip`);
  it reads every app into a temporary folder and names findings `<app>/<file>`.
  To read the screens yourself, extract to a temporary folder and say so.
- **Keep or edit the source**: ask where to put the app's files, unless the user
  already said, and whether to move the named formulas into `App Formulas.fx`.
  Then run
  `python3 -I <skill>/scripts/extract_msapp.py SOURCE --out DIR [--app NAME] [--split-formulas]`.
  `--list` shows the apps in a solution; `--app` picks one (a solution with one
  app needs none). `--split PROPERTY=FILE` moves another App property, such as
  `StartScreen`, into its own `.fx` file. `DIR` must be new or empty; don't pass
  `--force` (overwrite the export's files) without the user's say-so. The
  checker skips `.fx` files, so split formulas aren't checked.
- **Flows**: if the app calls Power Automate flows (`<Flow>.Run(` in its
  formulas) and the export is a solution `.zip`, offer `--flows`. It writes
  each flow's definition to `flows/` with a summary in `flows/index.json`. An
  `.msapp` holds only the app, with no flow definitions or environment
  variables; its catalog still has each flow's `call` line. Either way, the
  script warns when a formula calls a flow that isn't added to the app. Tell
  the user; they add it in Studio under Data > Add data > Power Automate.

Start with the extracted folder's `export-summary.md`. It says which export and
solution version the files came from, when the app was last saved in Studio,
the screen size (use it for "Target device" above), where everything is, and
any warnings, such as a flow called but not added to the app, or errors Studio
saved with the app. Pass the warnings on to the user. If the project keeps no
Markdown in its app folder (check its CLAUDE.md or contributing notes), pass
`--summary PATH` to put the summary elsewhere, such as `docs/`, or
`--no-summary`. The summary is regenerated on each extraction, so it is never
named `README.md`.

The folder also has a `data-catalog.json` unless `--no-catalog` was passed.
Before writing a formula that names a table, column, choice, flow or
connector, look it up there and use its `name` exactly: that's the name Power
Apps shows, which can differ from the internal name and can be
disambiguated, such as `Name (SettingName)`. For a flow, copy the shape of its
`call` line. Required inputs are positional, in the order listed, and any
optional ones go in one record as the last argument, as in
`UploadProjectFile.Run(ProjectID, EstimateID, {file: {name: f.Name, contentBytes: f.Value}})`.
What the flow returns is a record, such as `PowerAppsToCSV.Run(json).linkoutput`.
To find out what a flow does with its inputs, read its file in `flows/`.

`References/`, `Properties.json` and `Header.json` are Studio's own files from
the `.msapp`, copied unchanged and one file each, as Studio keeps them.
`--no-studio-files` leaves them out. Read `data-catalog.json` rather than
`References/DataSources.json`, which is long and nests JSON inside strings.
Open the others only when needed: `ModernThemes.json` for the app's custom
theme, `Templates.json` for the control versions in use, and `Resources.json`
for the image and media names formulas can use. Don't edit them: they
record the export, and nothing puts them back into the app.

The script writes into a fresh folder only. It doesn't merge an export into a
folder that already holds the app's source; for that, the user needs their own
sync step that compares files and keeps local edits.

## YAML rules that fail on paste

- A formula is a string starting with `=`. Any formula containing `: ` or ` #`
  (every record literal such as `{Value: "x"}`) must be a `|-` block scalar;
  otherwise PA1001, or the text after ` #` is silently dropped.
- `Control: Name@version` picks the version; `Variant` is not a formula. Order
  of `Children` is z-order.
- Custom `Input`/`Event` properties need a non-empty `Default` (`=false`, `=0`,
  `=""`, `=Blank()`), never a bare `=`.
- Use typed enums (`=ButtonAppearance.Primary`), not strings.

More errors and fixes: `references/studio-errors.md`.

## Pick the control

| Don't write | Write |
|---|---|
| `Text@`, `Label@` | `ModernText@1.0.0` |
| `Button@` | `ModernButton@1.0.0` |
| `Badge@` | `ModernBadge@1.0.0` |
| `TextInput@`, `NumberInput@`, `DatePicker@`, `ComboBox@` | `ModernTextInput@1.1.2`, `ModernNumberInput@1.1.2`, `ModernDatePicker@1.0.2`, `ModernCombobox@1.1.2` |
| `Attachments@` | `ModernAttachments@1.3.0` (preview) |
| `Progress@` | `ModernProgressBar@1.0.0` |
| `Classic/Icon@` | `ModernIcon@1.1.1` (or icon-only `ModernButton`) |
| `Rectangle@` | `GroupContainer@1.5.0` with `Fill` / border |
| `Image@` as an avatar | `ModernAvatar@1.1.0` |
| `Form@` + `TypedDataCard@` | `ModernForm`, or labelled-input components |
| Hand-built tabs / info tiles | `ModernTabList@1.0.2` / `ModernCard@1.3.0` |

Two kinds of old control are handled differently:

- **Classic** (`Label@`, `Form@`, `TypedDataCard@`, `Attachments@`, `Classic/*`, `Rectangle@`): never write; the checker reports a problem.
- **Previous version of a modern control** (`Text@0.0.x`, `Button@0.0.x`, `TextInput@`, `ComboBox@`, `DatePicker@`, `Badge@`, `NumberInput@`, `Progress@`): still works. Don't write new ones, leave existing ones alone unless asked, and update them in Studio after reading the update guide (`references/updates-2026.md` lists behavior changes: Text Input `OnChange` fires on blur; Combo Box `SelectMultiple` defaults to `true`).
- **Looks old, is modern** (don't "fix"): `Header@0.0.44`, `Table@1.0.278` + `TableDataField@1.5.0`, `Toolbar@2.0.5`, `Gallery@2.15.0`. `Image@2.2.3` is fine for real pictures. Details in `references/replacements.md`.

Property names: `Color`, `Size`, `Italic`, `Underline`, `FontWeight`, `RadiusTopLeft` (+3 corners) on most modern controls; never the old `FontColor`, `FontSize`, `Weight`, or Badge `ThemeColor` (use `Intent`). Names differ per control: `ModernCard` has a single `BorderRadius` (no `Radius*`) and `TitleColor`/`TitleSize`; `ModernBadge` text is `Content`. Check `describe_control` or the control's reference before carrying a property over from another control. `ModernTextInput` uses `Placeholder`, `ModernNumberInput` uses `HintText`.
Versions in Microsoft's examples lag Studio; if Studio shows a newer one, use it.

**Enum names.** Don't build an enum type name from the control name; the same property name can use different enums (`Appearance` is `ButtonAppearance` on a button, `BadgeAppearance` on a badge and plain `Appearance` on inputs). Use the names and members this skill documents (`ButtonAppearance`, `BadgeIntent`, `TabListAppearance`, ...). For anything it doesn't cover, copy the `Enum name:` line from `describe_control` or Studio's autocomplete. Quote a name that contains a dot or space (`='ButtonCanvas.Appearance'.Primary`) and a member that isn't a simple identifier (`=DecimalPrecision.'2'`).

**Which version wins.** The versions pinned in this skill are an offline fallback. In this order:

1. When a Canvas Authoring session is connected, copy `Control:` (and any `Variant` or component keywords) exactly from `describe_control`. Don't add, drop or change an `@version` by hand: every instance of a control type must use the same version, and a mismatch makes Studio bind the older template and report valid properties as unknown (for example "Unknown property 'Color' for control type 'Text'").
2. In an existing app, match the version the app already uses for that control type.
3. Otherwise use the version in this skill, and say it wasn't checked against Studio.

## Sample screen

```yaml
Screens:
  Edit Request Screen:
    Properties:
      Fill: =App.Theme.Colors.Background1
    Children:
      - con_Form_EditRequest:
          Control: GroupContainer@1.5.0
          Variant: AutoLayout
          Properties:
            LayoutDirection: =LayoutDirection.Vertical
            LayoutGap: =12
            PaddingLeft: =16
            PaddingRight: =16
          Children:
            - lbl_Title_EditRequest:
                Control: ModernText@1.0.0
                Properties:
                  Text: ="Edit request"
                  AccessibleLabel: =Self.Text
            - con_Field_Name_EditRequest:
                Control: GroupContainer@1.5.0
                Variant: AutoLayout
                Properties:
                  LayoutDirection: =LayoutDirection.Vertical
                  LayoutGap: =4
                Children:
                  - lbl_Name_EditRequest:
                      Control: ModernText@1.0.0
                      Properties:
                        Text: ="Request name"
                        AccessibleLabel: =Self.Text
                  - txt_Name_EditRequest:
                      Control: ModernTextInput@1.1.2
                      Properties:
                        Default: =gblRequest.Title
                        Placeholder: ="Enter a name"
                        AccessibleLabel: ="Request name"
            - con_Field_Status_EditRequest:
                Control: GroupContainer@1.5.0
                Variant: AutoLayout
                Properties:
                  LayoutDirection: =LayoutDirection.Vertical
                  LayoutGap: =4
                Children:
                  - lbl_Status_EditRequest:
                      Control: ModernText@1.0.0
                      Properties:
                        Text: ="Status"
                        AccessibleLabel: =Self.Text
                  - cmb_Status_EditRequest:
                      Control: ModernCombobox@1.1.2
                      Properties:
                        Items: =["Draft", "Submitted"]
                        SelectMultiple: =false
                        AccessibleLabel: ="Status"
            - btn_Save_EditRequest:
                Control: ModernButton@1.0.0
                Properties:
                  Text: ="Save"
                  Appearance: =ButtonAppearance.Primary
                  Icon: ="Save"
                  AccessibleLabel: =Self.Text
                  OnSelect: |-
                    =Patch(Requests, gblRequest, {Title: txt_Name_EditRequest.Text});
                    Notify("Saved", NotificationType.Success)
```

Each input sits in a field container with a visible `ModernText` label: a required input needs a persistent visible label beside it; `AccessibleLabel` and `Placeholder` don't replace it. Gallery, toolbar, attachments, component and data grid samples are in their references.

## Naming

Abbreviated from Matthew Devaney's
[Power Apps Coding Standards for Canvas Apps](https://www.matthewdevaney.com/power-apps-coding-standards-for-canvas-apps/)
(the full guide is behind an email sign-up and is not reproduced; read it for
collections, data sources, formulas and testing). If the app already follows another
convention, keep it.

| Thing | Rule | Example |
|---|---|---|
| Screen | 2-3 words, proper case with spaces, ends in "Screen" | `Project Intake Screen` |
| Control | `prefix_Purpose_Screen`, camel case | `btn_Submit_ProjectIntake` |
| Control in a component | the component name replaces the screen | `lbl_Error_cmp_LabelledTextInput` |
| Component | `cmp_` prefix | `cmp_LabelledTextInput` |
| Variable | `gbl` (`Set`) or `loc` (`UpdateContext`) + purpose; none for `With` | `gblUserCurrent` |
| Collection | `col` + source (`Sp`, `Dv`, `Sql`, none) + purpose | `colSpAgendaItems` |

Prefixes: `btn` button, `chk` check box, `cmb` combo box, `con` container, `dte` date
picker, `frm` form, `gal` gallery, `grp` group, `ico` icon, `img` image, `lbl` text/label,
`rad` radio, `tbl` table, `txt` text input, `tgl` toggle, `tmr` timer. Modern controls
without a prefix use the nearest one (number input `txt`, information button `btn`).
Inside a component, variables can't be `loc*` (see `studio-errors.md`); use `Set`.

## Galleries

There is no modern Gallery. Use `Gallery@2.15.0`, delete the classic children
Studio adds (`Label@`, `Classic/Icon@`, `Rectangle@`), and rebuild the template as a
`GroupContainer@1.5.0` of `Modern*` controls. See `references/gallery.md`.

## References

Open one when the task matches.

| File | Open it when |
|---|---|
| `replacements.md` | Choosing a control: old-to-new table with key properties |
| `updates-2026.md` | Using or updating any modern control: renames, removed properties, behavior changes |
| `yaml-structure.md` | File layout, top-level keys, component `CustomProperties`, data sources |
| `studio-errors.md` | Studio rejects pasted YAML, or the checker reports a PA code |
| `gallery.md`, `card.md`, `toolbar.md`, `progress-bar.md`, `attachments.md`, `data-grid.md`, `charts.md` | Adding that control (`charts.md` covers the classic chart controls) |
| `responsive-layout.md`, `layout-pitfalls.md` | Sizing, wrapping, scrolling, clipped or overlapping content |
| `theming.md` | `App.Theme`, colors, fonts, themes in components |
| `accessibility.md` | Studio Accessibility checker issues |
| `formulas-and-components.md` | Named formulas, UDFs, types, `ComponentDefinitions` |
| `fluent-icons.md` | Choosing an `Icon` name |
| `screens/*.yml` | Starting a screen from working layouts (`ThemePreview` is a throwaway swatch screen for themes) (`GridAndForm` and `HeaderAndForm` still contain a classic `Form@`, and `GalleryLayouts` keeps Studio's classic gallery children on purpose; don't copy those) |

## Before handing back YAML

1. Run `python3 -I <skill>/scripts/check_canvas_yaml.py --schema <files, folders, .msapp or solution .zip>` (needs `pyyaml` and, for `--schema`, `jsonschema`). Fix every problem. "note" lines are older control versions (leave in existing screens), `a11y:` lines map to Studio's Accessibility checker, `warn:` lines are performance and copy-paste lint. It cannot see Power Fx type errors.
2. Colors come from `App.Theme.Colors` or a named color, not new `RGBA(...)`.
3. Don't copy patterns from older files that still use classic controls.
4. If a Canvas Authoring session is connected, run `compile_canvas` and use `describe_control` for controls not covered here. If not, say the YAML was only checked for syntax and the skill's rules.
