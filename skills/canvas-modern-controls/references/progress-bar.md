# Progress bar: `ModernProgressBar@1.0.0`

Replaces `Progress@1.1.34` (previous version of the modern control). Display
only: no user input, no events.

Sources: Microsoft Learn, `modern-control-progress-bar` (`ms.date` 2026-09-08,
checked 2026-11-09); a migration of a real screen (2026-11-09).

## Do not read `Max` from another control

Reading `prg_Name.Value` from another control still works (confirmed in
Studio, 2026-11-09), but reading `prg_Name.Max` does not: `Max` is input-only.
(Learn doesn't say this.) Anything that compared against the bar's `Max`, such
as a badge that shows "Ready to Submit" when `prg_Name.Value >= prg_Name.Max`,
has to recalculate it.

Do this instead:

- Put the rule for `Max` in a UDF in `App Formulas.fx` and call it from the bar
  and from every control that needs it. The Edit Project Screen uses
  `fxProgressMax(ProjectType: Text)` (14 for programs, 12 for projects).
- A named formula can't hold a `Value` that reads screen controls, so keep that
  on the bar and read `prg_Name.Value`.

## Properties

| Property | Notes |
|---|---|
| `Value` | Current progress, shown relative to `Max`. Below 0 shows as 0, above `Max` shows complete. Default 50 |
| `Max` | Value that means complete. Default 100 |
| `Indeterminate` | `true` shows an animated bar; `Value` and `Max` are then ignored. Default `false` |
| `ProgressColor` | `ProgressColor.Brand` (default), `.Success`, `.Warning`, `.Error` |
| `Thickness` | `ProgressThickness.Medium` (default), `.Large` |
| `Shape` | `ProgressShape.Rounded` (default), `.Square` |
| `AccessibleLabel` | Screen-reader label naming the operation ("Uploading invoices"). Set it; an empty string leaves the bar unlabeled |
| `Tooltip` | Hover text (new) |
| `ContentLanguage` | Language of the accessible content, if not the app's |
| `DisplayMode` | Edit / View / Disabled visual state only |
| `Visible`, `X`, `Y`, `Width` (200), `Height` (8) | Layout |

## Changes from `Progress@1.1.34`

- `OnChange` removed (nothing to handle; drive `Value` by formula).
- `ProgressColor`, `Thickness` and `Shape` take enums, not strings.
- Native Fluent control with progress-bar accessibility semantics (screen
  readers get the value, min and max).

## Limitations

- Horizontal only.
- No label or percentage: add a `ModernText` next to it.
- No events.

## Example

```yaml
- CompletionProgress:
    Control: ModernProgressBar@1.0.0
    Properties:
      Value: =CountRows(Filter(Checks, Done))
      Max: =fxProgressMax(ProjectType)
      Indeterminate: =false
      ProgressColor: =ProgressColor.Brand
      Thickness: =ProgressThickness.Large
      Shape: =ProgressShape.Rounded
      AccessibleLabel: ="Project information completion"
      Tooltip: ="Progress"
```

`Checks` and `ProjectType` are placeholders.
