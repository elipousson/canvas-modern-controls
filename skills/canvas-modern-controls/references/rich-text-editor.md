# Rich text editor: `RichTextEditor@2.7.1`

A WYSIWYG editor whose input and output are HTML. There's no modern version, so
`RichTextEditor@` is not classic and not a previous version: keep it, and use it
for formatted multi-line text (a SharePoint enhanced rich text column, notes
with lists and links). For plain multi-line text use
`ModernTextInput@1.1.2` with `Type: =TextInputType.Multiline`.

Sources: Microsoft Learn, `control-richtexteditor` (checked 2026-12-18);
Studio's YAML for a newly inserted control (2026-12-18).

## Properties

| Property | Notes |
|---|---|
| `Default` | Initial HTML, e.g. `=ThisItem.Notes` |
| `HtmlText` | Output HTML. Save this, not `Default` |
| `AccessibleLabel` | Required for screen readers; also give it a visible `ModernText` label like any input |
| `DisplayMode` | Edit / View / Disabled. In View mode links can't be opened |
| `EnableSpellCheck` | Browser spell check, browser language only; not in Power Apps for Windows |
| `TabIndex` | 0 or more |
| `X`, `Y`, `Width`, `Height`, `Visible` | |

Studio inserts `BorderColor: =RGBA(0, 18, 107, 1)`. Replace it with the theme's border slot
(`=App.Theme.Colors.Darker40`, see `theming.md`) or whatever the app's other
inputs use, or delete the line. The docs list no font or color
properties; check `describe_control` or Studio's property list before adding
styling.

## Behavior to know

- Scripts, styles, objects and unsupported tags are stripped. Output may look
  different in Word, Outlook or a model-driven custom page (custom pages drop
  list bullets). Compose and show the HTML in canvas apps when you can.
- Pasted images often fail (CORS, sign-in, format, mobile). Don't rely on them.
- In a `Form@` (classic or modern), Microsoft says to put it in the "Edit multi-line text" card. In
  this skill's labelled-input layout, put it in a field container like any input.
- To show saved HTML read-only, use the editor in `View` mode or an `HtmlText`
  control; plain `ModernText` shows the tags.

```yaml
- rte_Notes_EditRequest:
    Control: RichTextEditor@2.7.1
    Properties:
      Default: =gblRequest.Notes
      AccessibleLabel: ="Notes"
      Width: =Parent.Width
      Height: =200
```

Save with `Patch(Requests, gblRequest, {Notes: rte_Notes_EditRequest.HtmlText})`.
