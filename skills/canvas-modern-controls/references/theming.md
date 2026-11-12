# Modern themes and `App.Theme`

Notes from a v2 app theme project (2026-11-10). Check them against Studio; Studio wins.

## Defining and applying a theme

- Custom theme YAML: `Themes:` > `<name>:` with `Font`, `BasePaletteColor`, `IsPrimaryColorLocked`,
  and optionally `HueTorsion`, `Vibrancy`, `ColorOverrides` (per-slot, e.g. `Lighter80: '#e8f0fa'`).
  Format: Learn, "Modern theming".
- Apply it in Studio: Themes > Add a theme > Paste theme, then select it (this sets `App.Theme`).
  An app has one selected theme; it is not stored in the screen YAML.
- Studio's **Copy theme** writes only `Font`, `BasePaletteColor` and `IsPrimaryColorLocked`. The generated slot
  colors (`Primary`, `Lighter10`...`Lighter90`, `Darker10`...`Darker90`) are not in any file; read the values from
  `App.Theme.Colors.<slot>` in Studio (a throwaway screen of swatches works).
- A downloaded `.msapp`'s `Themes.json` holds the **classic** palette only (PrimaryColor1...3). It can't be used to
  recover modern theme values.

To read the slot values, or to check a theme against hard-coded colors, start from
`screens/ThemePreview.yml`.

## Use slots, not RGBA

Prefer `App.Theme.Colors.<slot>` over a hard-coded `RGBA(...)` so a theme change reaches every control:

| Hard-coded use | Slot |
|---|---|
| Spinner, file-list and accent fills | `Primary` |
| Borders | `Darker40` |
| Pale panel and selected-row fills | `Lighter70` (a lighter tint: `Lighter80`) |
| Secondary text, "Required" note | `Darker50` |
| Input background | `PrimaryForeground` |

The theme has no error, warning or neutral-gray slot. Keep those as named formulas (`fxColors.Error`,
`fxColors.Toolbar`) so each is defined once.

## Known gotchas

- **Light Header:** the modern Header with `Style` Light takes its fill from `Lighter80`. With a locked base
  color the generated ramp can be grayer than expected; override just that slot (`ColorOverrides`). If Studio
  ignores the override in pasted YAML, set it in the theme's Edit pane (Palette overrides).
- **Fonts:** modern controls render in `App.Theme.Font` (Segoe UI by default), not Open Sans. `HtmlViewer`
  defaults to Open Sans in Studio; set its `Font` to a named formula such as `fxFont.Body`.
- **Components:** a component reads `App.Theme` only with `AccessAppScope: true`. Keep it off for components
  that may move to a component library, and pass colors in as `Color` input properties (the `ErrorColor` /
  `RequiredColor` pattern, with a default). Components that already read app data (the toolbars, sidebar) can
  use `App.Theme` and `fxColors` directly.
- A control's `Fill` that is not set follows the theme; set it only when it should differ.
