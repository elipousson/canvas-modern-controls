## Updates since February 2026

Microsoft released updated versions of most modern controls starting February
2026 (<https://learn.microsoft.com/en-us/power-apps/maker/canvas-apps/controls/modern-controls/modern-control-updates>,
page dated 2026-09-24; each control page has a "Recent updates" section).
Studio shows an **Update** button on a control with a newer version, with a
**Learn more** link. **Updating can break formulas** that use renamed or removed
properties (a progress bar whose `Max` other controls read is an example): read the
control's update notes, fix the formulas, then update, then test.

Updated: Text, Number Input, Date Picker, Text Input, Tab List, Combo Box, Radio,
Link, Info Button, Button, Dropdown, Icon, Slider, Toggle, Checkbox, Avatar,
Badge, Spinner, Progress Bar, Form.

### Renames (new YAML must use the new name)

| Old | New | Controls |
|---|---|---|
| `FontColor` | `Color` | Text, Link, Info Button, Radio, Text Input, Tab List, Number Input, Date Picker, Combo Box, Button, Toggle, Checkbox, Avatar, Badge, Spinner |
| `FontSize` | `Size` | the above plus Dropdown |
| `FontItalic` / `FontStrikethrough` / `FontUnderline` | `Italic` / `Strikethrough` / `Underline` | Text, Link, Info Button, Radio, Text Input, Date Picker, Combo Box, Button, Avatar, Badge, Spinner (Tab List: `Italic` only) |
| `Weight` | `FontWeight` | Text only |
| `BorderRadius` | four `Radius*` properties | controls with borders, except `ModernCard` (keeps `BorderRadius`, no `Radius*`) |
| `ThemeColor` | `Intent` (`BadgeIntent.*`) | Badge (`ThemeColor` is not settable on the modern badge; `Color` and `Fill` are). `"Brand"` -> `Highlight`, `"Danger"` -> `Critical`, `"Important"` -> `Attention`, `"Severe"` -> `Urgent`, `"Subtle"` -> `Neutral`, `"Success"` -> `Positive`, `"Warning"` -> `Caution` |
| `Style` | `IconStyle` | Icon |
| `DefaultSelectedItems` | `Default` | Dropdown (Combobox keeps `DefaultSelectedItems`) |
| `Fields` | `ItemDisplayText` | Combo Box |
| `TriggerOutput` | `DelayOutput` (`Keypress` -> `false`, `FocusOut` -> `true`) | Combo Box |
| `Value` (input) | `Default` (`Value` is now output only) | Slider |
| `Layout` | `LayoutDirection` | Slider |
| `Appearance` | `Type` (`LinkAppearance.Default` / `Subtle`) | Link |
| `Out of office` | `Badge: =PresenceBadge.OutOfOffice` | Avatar |

### Removed

`TriggerOutput` (Number Input); `OnChange` (Progress Bar); `AcceptsFocus`
(Button, Link, Info Button); `TabIndex` (Icon); `DisplayMode` has no effect on
Text. `FontWeight.Medium` no longer exists (maps to `Normal`).

### Enums

| Enum | Values | Used by |
|---|---|---|
| `Align` | `Left`, `Center`, `Right`, `Justify` (Text, Link, Badge, Button only). Old `"Start"` / `""` = `Left`, `"End"` = `Right` | Text, Text Input, Number Input, Link, Tab List, Date Picker, Combo Box, Badge, Button |
| `VerticalAlign` | `Top`, `Middle` (default), `Bottom` | Text, Link, Badge, Button |
| `FontWeight` | `Bold`, `Semibold`, `Normal`, `Lighter` | most |
| `ValidationState` | `None`, `Error` only (no success state) | Date Picker, Text Input, Number Input, Combo Box, Dropdown, Radio |
| `Appearance` | `FilledDarker`, `FilledLighter`, `Outline` (Dropdown docs also show `Filled`) | Date Picker, Text Input, Number Input, Combo Box, Dropdown |
| `BorderStyle` | `Solid`, `Dashed`, `Dotted`, `None` | most |
| `IconStyle` | `Outline` (default), `Filled` | Icon, Button |
| `ButtonAppearance`, `ButtonLayout` | see Button row | Button |
| `BadgeIntent` / `BadgeAppearance` / `BadgeShape` / `BadgeIconPosition` | Intent: `Neutral`, `Highlight`, `Informative`, `Positive` (default), `Attention`, `Caution`, `Urgent`, `Critical`. Appearance: `Filled`, `Ghost`, `Outline`, `Tint` (default). Shape: `Circular` (default), `Rounded`, `Square`. IconPosition: `Before`, `After` | Badge |
| `TextInputType`, `TriggerOutput` | Type: `SingleLine`, `Multiline`, `Password`, `Search`. TriggerOutput: `Keypress`, `FocusOut`, `Delayed` | Text Input |
| `TabListAppearance`, `TabListAlignment` | Appearance: `Transparent`, `Subtle`, `SubtleCircular`, `FilledCircular` (Studio's list, confirmed 2026-10-30; the docs' `Underline` and `Filled` are rejected). `TabListAlignment` is not a real enum in Studio; `Alignment` takes plain text: `="Start"`, `="Center"`, `="End"` (confirmed 2026-10-30) | Tab List |
| `ProgressColor`, `ProgressThickness`, `ProgressShape` | `Brand`/`Success`/`Warning`/`Error`; `Medium`/`Large`; `Rounded`/`Square` | Progress Bar |
| `LabelPosition`, `SpinnerLabelPosition`, `SliderSize`, `AvatarShape`, `PresenceBadge`, `DecimalPrecision` | see the control's page | Toggle, Spinner, Slider, Avatar, Number Input |

### Behavior changes to watch

| Control | Change |
|---|---|
| Text Input | `OnChange` fires on blur only (not each keystroke). `TriggerOutput` defaults to `Keypress`, so `.Text` is still live; forms use `Delayed`. `OnChange` and `TriggerOutput` are independent. View mode is truly read-only. |
| Number Input | `OnChange` fires on blur and on step clicks. |
| Combo Box | `SelectMultiple` defaults to `true`. Clicking a selected item unselects it. `OnChange` fires on every select/deselect. `Reset()` also clears `SearchText`. |
| Radio, Tab List | Items keep the order given in `Items`. Tab List `Items` changes refresh. |
| Checkbox, Toggle, Radio, Text Input | View mode renders read-only, not greyed out. |
| Text, Button, Badge, Avatar, Icon | `OnSelect` on a Text/Badge/Avatar/Icon makes it keyboard-accessible (Enter/Space). Set `AccessibleLabel` when it has no visible text. |
| Link | Unsafe URL schemes (e.g. `javascript:`) are blocked. |
| Progress Bar | Display-only; no label or percent text. |
| Mobile layout | New controls get larger sizes (about 24 pt fonts). Only matters when the target device includes phones (see "Target device" in `SKILL.md`). |

If you need per-keystroke behavior, read the output property (`TextInput1.Text`)
instead of using `OnChange`.
