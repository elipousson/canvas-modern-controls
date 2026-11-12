# Accessibility in canvas YAML

Summarized from Microsoft Learn (checked 2026-11-10): [Create accessible canvas apps](https://learn.microsoft.com/en-us/power-apps/maker/canvas-apps/accessible-apps),
[Accessibility checker](https://learn.microsoft.com/en-us/power-apps/maker/canvas-apps/accessibility-checker),
[Accessibility properties](https://learn.microsoft.com/en-us/power-apps/maker/canvas-apps/controls/properties-accessibility).
`scripts/check_canvas_yaml.py` reports static approximations as `a11y:` warnings
(they don't fail the run; `--no-a11y` hides them). It can't see Studio's
defaults, so a clean run does not mean a clean Studio checker.

## Studio checker issues

| Issue (severity) | Triggers when | Fix |
|---|---|---|
| **Missing accessible label** (error) | An interactive control has empty `AccessibleLabel`. Interactive = inherently (button, input, combo box) or an image/icon with `OnSelect` or `TabIndex` 0+ | Set `AccessibleLabel` to a short description of the purpose, not the visible value |
| **Focus isn't showing** (error) | `FocusedBorderThickness` is 0 | Set it above 0 (2 is a good default) with a focus border color that contrasts with the control |
| **Missing tab stop** | An interactive control can't be reached by Tab: `AcceptsFocus: =false` (modern) or `TabIndex: =-1` (classic) | `AcceptsFocus: =true` / `TabIndex: =0` |
| Check the order of the screen items (tip) | `TabIndex` above 0 | Use 0 or -1 only; reorder controls (or use a Container) for tab order |
| Revise screen name (tip) | Screen still has a default name | Rename the screen to describe its purpose |
| Add state indication text (tip) | Toggle-like control with `ShowValue` off | Turn the value label on |
| HTML won't be accessible (warning) | Non-HTML-text control contains HTML | Remove HTML; interactive HTML is not accessible |
| Missing captions / helpful settings / autostart (warning) | Audio, Video, Pen controls | Set `ClosedCaptionsUrl`, show default controls, `Autostart: =false` |
| Add another input method (tip) | Pen input control | Add a TextInput for typed signature |

## Properties

- `AccessibleLabel`: what the screen reader announces. Empty on Image, Icon and
  Shape **hides** them from screen readers: right for decoration, wrong for a
  picture/icon that acts as a button.
- Not every control has it: `Timer@2.1.0` rejects `AccessibleLabel` (Studio PA2108,
  2026-11-10), so don't add one. Studio stops at the first unknown property
  on paste, so a new control type may need a test paste.
- `AcceptsFocus` (modern controls) / `TabIndex` (classic): keyboard
  participation. `true` / `0` = in the tab order, `false` / `-1` = out. Hidden
  (`Visible: =false`) and `DisplayMode.Disabled` controls are skipped
  automatically. Use only 0 or -1; never above 0. App setting **Simplified tab
  index** should be on.
- `FocusedBorderThickness` / `FocusedBorderColor`: the keyboard focus ring.
- `Role` (`Heading1`..`Heading4`, `Default`) and `Live` (`Off`, `Polite`,
  `Assertive`): documented for the classic **Label** only. `ModernText@1.0.0`
  has neither (confirmed in Studio 2026-11-10), so a modern screen can't mark
  a heading this way; don't write them.
- Tab/reading order follows the control order in the tree (top to bottom,
  containers as groups), so keep the YAML order equal to the visual order.

## Rules of thumb

1. Every input, combo box, date picker, toggle, checkbox, rating, information
   button, tab list and toolbar gets an `AccessibleLabel`. For labelled input
   components, pass the visible label through to the inner control's
   `AccessibleLabel` (`=Parent.Label` style input property), not a constant.
2. Icon-only `ModernButton` / `ModernInformationButton`: label states the
   action ("Close review feedback panel"), not the icon name.
3. Buttons and text with their own `Text` are still counted by Studio (in
   one app, 192 errors remained after every input and icon button was labelled).
   Use `AccessibleLabel: =Self.Text`, or a more specific label where the text
   is ambiguous (several "Edit" buttons: `="Edit " & ThisItem.Name`).
4. Never make text clickable: `ModernText` with `OnSelect` is not keyboard
   reachable. Use `ModernButton` with `Appearance: =ButtonAppearance.Subtle`
   or `Transparent`.
5. `Image` / `ModernIcon` that is purely decorative: leave `AccessibleLabel`
   unset and `AcceptsFocus: =false`. If clickable: label it, `AcceptsFocus: =true`,
   or replace it with a `ModernButton`.
6. Galleries: label the gallery (`AccessibleLabel: ="Projects"`), and put an
   interactive control (button) in the template instead of relying on row
   `OnSelect`; give template buttons labels that include the row, e.g.
   `="Open " & ThisItem.Title`.
7. Don't leave `AccessibleLabel: =""` on a control that is interactive.
8. **Focus isn't showing** comes from classic Label, Icon, Image and Gallery
   controls (Studio 2026-11-10: `Label3`, `Icon2`, `imgExpandButton`,
   `glExpandMenu`, `imgLogo`, all from the replaced `Fluent 2 Nav` component).
   No modern control was flagged for focus. Replacing classic controls with modern ones clears it; delete
   unused components in Studio (a component deleted from the repo YAML stays in
   the app until removed there).
9. Text/background contrast 4.5:1 or better when overriding theme colors.
10. **Status icons (e.g. the view-only lock)**: not tabbable. WCAG 2.4.3/2.1.1
    and Microsoft's own guidance reserve tab stops for things a user can
    operate, and a `Tooltip` isn't reachable by keyboard anyway. Put the
    information on the control the user does reach: the input's
    `AccessibleLabel` says ", read only" (a labelled-input component can do this for every field), and
    the icon stays hidden from screen readers (no `AccessibleLabel`). Studio's
    checker may still list such an image as Missing tab stop; that's a
    suggestion you can ignore ("consider the suggestions in context").
11. Keep one screen heading and a descriptive screen name.

## Example

```yaml
- btn_Close_Panel:
    Control: ModernButton@1.0.0
    Properties:
      AccessibleLabel: ="Close review feedback panel"
      Icon: ="Dismiss"
      Appearance: =ButtonAppearance.Subtle
```

## Counting and triage

Studio lists every instance, so one unlabelled component used 20 times counts
20 times; labelling the component's inner control once fixes all instances.
Fix components first (`cmp_*.yml`), then galleries/templates, then screens.
Counts reached by the checker so far: run
`python3 -I scripts/check_canvas_yaml.py --no-notes <app dir> | grep a11y`.

## Beyond the checker

Source: [aidevme/powerplatform-accessibility-docs, canvas apps](https://github.com/aidevme/powerplatform-accessibility-docs/blob/main/docs/canvas-apps/index.md) (last verified there 2026-07-15).

- The checker does not test contrast: 4.5:1 for normal text, 3:1 for large text and non-text parts. Check manually, especially after overriding theme colors.
- The screen name is announced when a screen loads; a `SetFocus` in `OnVisible` overrides it. Skip `SetFocus` on load unless there is a reason.
- Group related controls in containers so reading order matches the visual order.
- Canvas can't build accessible custom dialogs, tab sets, tables or combo boxes from scratch: use `ModernTabList`, `ModernDataGrid` / `Table`, `ModernCombobox` / `ModernDropdown`; otherwise a PCF component.
- Test with keyboard only and one screen reader (Narrator, NVDA or JAWS) before release.
