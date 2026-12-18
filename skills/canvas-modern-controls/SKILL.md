---
name: canvas-modern-controls
description: Use before writing, editing, reviewing or debugging Power Apps canvas app source (.pa.yaml, screen or component .yml, App Formulas .fx) or an exported .msapp or solution .zip, even for a one-control tweak or "add a screen". Keeps controls modern (no Label@, classic Form@, Classic/*, Rectangle@ or pre-2026 versions) and covers Studio paste errors (PA1001, PA2108, PA2231), the Accessibility checker, galleries, grids, forms, navigation, themes, Fluent icons and responsive layout. Works offline; pairs with the canvas-apps plugin. Not for Power Automate, SharePoint lists, or Power Fx without canvas YAML.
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

A solution `.zip` or an app's `.msapp` holds the app's YAML. Don't unzip it by
hand:

- **Audit or review**: run the checker on the export itself
  (`check_canvas_yaml.py app.msapp`); nothing is kept.
- **Keep or edit the source**: ask where to put it (unless the user said) and
  whether to move the named formulas into `App Formulas.fx`, then run
  `python3 -I <skill>/scripts/extract_msapp.py SOURCE --out DIR [--split-formulas]`.
  Offer `--flows` when the app calls flows and the export is a solution. Don't
  pass `--force` without the user's say-so.
- **Update a folder that already has the app** (a newer export): run the same
  command with `--out` at that folder. It reads the folder's
  `export-settings.yaml` and prints what changed, property by property, without
  writing. Show the user the `changed` files, especially blank formulas and
  renamed controls; write with `--apply` only when they agree (`--yes` when
  there's no terminal to answer in). A user new to this: walk them through
  "Keeping an app's source in a repository" in `references/exports.md`,
  including that edits to the folder reach the app only by pasting them into
  Studio.

In the extracted folder, read `export-summary.md` first and pass its warnings
on to the user. Before naming a table, column, choice or flow in a formula,
look it up in `export-catalog.json` and use its `name` exactly. To call a flow,
copy its `call` line. Options, the files written, and where the summary goes:
`references/exports.md`.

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
| `Text@`, `Label@` | `ModernText@1.0.2` |
| `Button@` | `ModernButton@1.0.0` |
| `Badge@` | `ModernBadge@1.0.0` |
| `TextInput@`, `NumberInput@`, `DatePicker@`, `ComboBox@` | `ModernTextInput@1.1.4`, `ModernNumberInput@1.1.2`, `ModernDatePicker@1.0.2`, `ModernCombobox@1.1.2` |
| `Attachments@` | `ModernAttachments@1.3.0` (preview) |
| `Progress@` | `ModernProgressBar@1.0.0` |
| `Classic/Icon@` | `ModernIcon@1.1.1` (or icon-only `ModernButton`) |
| `Rectangle@` | `GroupContainer@1.5.0` with `Fill` / border |
| `Image@` as an avatar | `ModernAvatar@1.1.0` |
| Classic `Form@` + `TypedDataCard@` (no `Variant`) | The modern form (`Form@2.4.4` with `Variant: Modern`), or labelled-input components |
| Hand-built tabs / info tiles | `ModernTabList@1.0.2` / `ModernCard@1.3.0` |
| Hand-built KPI tile | `ModernMetricCard@1.2.0` (preview) |
| A gallery of plain title/subtitle/image tiles | `ModernCardGallery@1.1.0` (preview), else `Gallery@2.15.0` with a modern template |
| "Loading..." text or an animated GIF | `ModernSpinner@1.1.0` |
| Buttons or links strung into a breadcrumb trail | `ModernBreadcrumb@1.7.1` (preview) |
| Avatar + name text in a container / a row of avatars | `ModernPersona@1.2.2` / `ModernAvatarGroup@1.3.1` (preview) |

Two kinds of old control are handled differently:

- **Classic** (`Label@`, `Form@` / `TypedDataCard@` without a `Modern*` `Variant`, `Attachments@`, `Classic/*`, `Rectangle@`): never write; the checker reports a problem. There is no `ModernForm` control: the modern form is `Form@2.4.4` with `Variant: Modern` and `TypedDataCard@1.0.8` cards with `Variant: ModernTextualEdit` / `ModernDateEdit` (see `replacements.md`).
- **Previous version of a modern control** (`Text@0.0.x`, `Button@0.0.x`, `TextInput@`, `ComboBox@`, `DatePicker@`, `Badge@`, `NumberInput@`, `Progress@`): still works. Don't write new ones, leave existing ones alone unless asked, and update them in Studio after reading the update guide (`references/updates-2026.md` lists behavior changes: Text Input `OnChange` fires on blur; Combo Box `SelectMultiple` defaults to `true`).
- **Creator Kit code components** (`Control: CodeComponent`, `ComponentName: cat_PowerCAT.*`): some (Breadcrumb, Card, Persona, Spinner, ...) now have a modern equivalent, sometimes with the same name in Studio's insert pane; the checker warns. Use the modern control in new work. See `replacements.md`.
- **Looks old, is modern** (don't "fix"): `Header@0.0.44`, `Table@1.0.278` + `TableDataField@1.5.0`, `Toolbar@2.0.5`, `Gallery@2.15.0`. `Image@2.2.3` is fine for real pictures, and `RichTextEditor@2.7.1` for formatted (HTML) text: neither has a modern version. Details in `references/replacements.md`.

Property names: `Color`, `Size`, `Italic`, `Underline`, `FontWeight`, `RadiusTopLeft` (+3 corners) on most modern controls; never the old `FontColor`, `FontSize`, `Weight`, or Badge `ThemeColor` (use `Intent`). Names differ per control: `ModernCard` has a single `BorderRadius` (no `Radius*`) and `TitleColor`/`TitleSize`; `ModernBadge` text is `Content`. Check `describe_control` or the control's reference before carrying a property over from another control. `ModernTextInput` uses `Placeholder`, `ModernNumberInput` uses `HintText`.
Versions in Microsoft's examples lag Studio; if Studio shows a newer one, use it.

**Preview controls** (Card Gallery, Metric Card, Breadcrumb, Persona, Avatar Group, Attachments) aren't meant for production apps. Use them when the user asks or the app already does; otherwise offer the preview control and the stable alternative from `replacements.md`. Never add a Copilot answer control: Microsoft stopped allowing it in new apps on 2026-02-02.

**Enum names.** Don't build an enum type name from the control name; the same property name can use different enums (`Appearance` is `ButtonAppearance` on a button, `BadgeAppearance` on a badge and plain `Appearance` on inputs). Use the names and members this skill documents (`ButtonAppearance`, `BadgeIntent`, `TabListAppearance`, ...). For anything it doesn't cover, copy the `Enum name:` line from `describe_control` or Studio's autocomplete. Quote a name that contains a dot or space (`='ButtonCanvas.Appearance'.Primary`) and a member that isn't a simple identifier (`=DecimalPrecision.'2'`).

**Which version wins.** The versions pinned in this skill are an offline fallback; the newest version known for each control, and whether moving to it is safe, is in `references/control-versions.json`. In this order:

1. When a Canvas Authoring session is connected, copy `Control:` (and any `Variant` or component keywords) exactly from `describe_control`. Don't add, drop or change an `@version` by hand: every instance of a control type must use the same version, and a mismatch makes Studio bind the older template and report valid properties as unknown (for example "Unknown property 'Color' for control type 'Text'").
2. In an existing app, use the version the app already has for each control type, **looked up before writing**, not fixed afterwards: run `check_canvas_yaml.py --versions <app folder or export>` (or read the `Control:` lines of the app's files) and write at those versions, even where this skill shows a newer one. Then check the new YAML with `--app <app>`, which reports any other version as a problem. A control type the app doesn't have yet takes the newest version.
3. Otherwise (a new app, a standalone snippet) use the versions this skill shows, which are what Studio inserts (`control-versions.json` says where each came from).

**An app's `Templates.json` beats this skill's tables.** An export (`.msapp` or solution `.zip`) holds `References/Templates.json`: one template per control type the app uses, with its version and every property, its type and whether it's an output. When you have one (the export, or a folder from `extract_msapp.py`), its versions are the app's versions, and the checker uses it: the checker finds it automatically, or pass `--templates`, and with a solution holding several apps, `--app <export> --app-name <name>`. It doesn't cover controls the app doesn't use yet, behavior, layout or accessibility; for those the references still apply.

To move an app to a newer version, update the control in Studio (it updates every instance and migrates properties) and sync the files. `scripts/control_versions.py --upgrade NAME PATH` (dry run unless `--write`) rewrites the version in every file at once; use it for YAML that isn't in an app yet or to catch files up after Studio, never in place of the Studio update. It refuses a move the list marks `renames`. When Studio inserts a newer version than the list has, update `control-versions.json`.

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
                Control: ModernText@1.0.2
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
                      Control: ModernText@1.0.2
                      Properties:
                        Text: ="Request name"
                        AccessibleLabel: =Self.Text
                  - txt_Name_EditRequest:
                      Control: ModernTextInput@1.1.4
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
                      Control: ModernText@1.0.2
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
without a prefix use the nearest one (number input `txt`, information button `btn`,
metric card `crd`); this skill's examples also use `nav` breadcrumb, `per` persona,
`avg` avatar group and `rte` rich text editor.
Inside a component, variables can't be `loc*` (see `studio-errors.md`); use `Set`.

## Galleries

For anything beyond a plain tile view, use `Gallery@2.15.0`, delete the classic
children Studio adds (`Label@`, `Classic/Icon@`, `Rectangle@`), and rebuild the
template as a `GroupContainer@1.5.0` of `Modern*` controls. See `references/gallery.md`.
`ModernCardGallery@1.1.0` (preview) is a modern gallery of fixed-layout cards with
selection and grouping, but no template: no child controls, and every card has the
same height. See `references/card-gallery.md`.

## References

Open one when the task matches.

| File | Open it when |
|---|---|
| `replacements.md` | Choosing a control: old-to-new table with key properties |
| `updates-2026.md` | Using or updating any modern control: renames, removed properties, behavior changes |
| `yaml-structure.md` | File layout, top-level keys, component `CustomProperties`, data sources |
| `studio-errors.md` | Studio rejects pasted YAML, or the checker reports a PA code |
| `exports.md` | Extracting an `.msapp` or solution: options, files written, calling flows |
| `gallery.md`, `card-gallery.md`, `card.md`, `metric-card.md`, `breadcrumb.md`, `toolbar.md`, `progress-bar.md`, `attachments.md`, `rich-text-editor.md`, `data-grid.md`, `charts.md` | Adding that control (`charts.md` covers the classic chart controls) |
| `people.md` | Showing people: choosing `ModernAvatar`, `ModernPersona` or `ModernAvatarGroup` |
| `responsive-layout.md`, `layout-pitfalls.md` | Sizing, wrapping, scrolling, clipped or overlapping content |
| `theming.md` | `App.Theme`, colors, fonts, themes in components |
| `accessibility.md` | Studio Accessibility checker issues |
| `formulas-and-components.md` | Named formulas, UDFs, types, `ComponentDefinitions` |
| `fluent-icons.md` | Choosing an `Icon` name |
| `screens/*.yml` | Starting a screen from working layouts (`ThemePreview` is a throwaway swatch screen for themes) (`GridAndForm` and `HeaderAndForm` still contain a classic `Form@`, and `GalleryLayouts` keeps Studio's classic gallery children on purpose; don't copy those) |

## Before handing back YAML

1. Run `python3 -I <skill>/scripts/check_canvas_yaml.py --schema <files, folders, .msapp or solution .zip>` (needs `pyyaml` and, for `--schema`, `jsonschema`); for new YAML going into an existing app, add `--app <app folder or export>`. Fix every problem. "note" lines are older control versions (leave in existing screens), `a11y:` lines map to Studio's Accessibility checker, `warn:` lines are performance and copy-paste lint. It cannot see Power Fx type errors.
2. Colors come from `App.Theme.Colors` or a named color, not new `RGBA(...)`.
3. Don't copy patterns from older files that still use classic controls.
4. If a Canvas Authoring session is connected, run `compile_canvas` and use `describe_control` for controls not covered here. If not, say the YAML was only checked for syntax and the skill's rules.
