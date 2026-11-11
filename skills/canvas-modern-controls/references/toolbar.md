# Toolbar

`Toolbar@2.0.5` takes an `Items` table and has one `OnSelect`. Minimal example:

```yaml
- tbr_Actions:
    Control: Toolbar@2.0.5
    Properties:
      Items: |-
        =Table({Value: "Save", Icon: "Save"}, {Value: "Discard", Icon: "Dismiss"})
      OnSelect: =Notify(Self.Selected.Value)
      AccessibleLabel: ="Actions"
```

Put the item table in a named formula (`App Formulas.fx`) when more than one screen shares it.

- Item columns: `ItemKey` (unique), `ItemDisplayName`, `ItemIconName`
  (Fluent icon name, e.g. `"Add"`), `ItemAppearance` (`"Primary"` / `"Subtle"`),
  `ItemIconStyle` (`"Regular"` / `"Filled"`), `ItemTooltip`, `ItemDisabled`
  (boolean). Add your own columns (e.g. `ItemScreenOnSelect`) and read them
  from `Self.Selected`.
- These item columns are **strings**, not enums, unlike `ModernButton`.
- Handle clicks with `Switch(Self.Selected.ItemKey, "new", ..., "edit", ...)`.
- Properties used in this app: `Items`, `OnSelect`, `DisplayMode`, `Height`,
  `Padding: ='Toolbar.Padding'.Small`, plus container layout properties.
- It only holds buttons. Toggles, comboboxes, and anything needing per-button
  state beyond `ItemDisabled` / `ItemAppearance` stay as separate controls.
- Source: the SharePains post
  <https://sharepains.com/2026/02/03/toolbar-custom-menu-component-navigation/>
  and the files above; verify with `describe_control` when a session is
  available.
