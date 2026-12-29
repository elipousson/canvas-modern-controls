# Gallery: keep the container, replace the children

The only modern gallery is `ModernCardGallery` (preview, `card-gallery.md`), which
has fixed card slots and no template. For anything else `Gallery@2.15.0` is still
the right control (it is
what Studio inserts), but a gallery added with default settings comes with
**classic** children. See `screens/GalleryLayouts.yml`,
which is Studio's default output for three layouts (classic children kept on
purpose), with sample items added.

| Default layout `Variant` | Default children (classic) |
|---|---|
| `BrowseLayout_Vertical_TwoTextOneImageVariant_ver5.0` | `Image@2.2.3`, 2x `Label@2.5.1`, `Classic/Icon@2.5.0`, 2x `Rectangle@2.3.0` |
| `BrowseLayout_Horizontal_TwoTextOneImageVariant_ver5.0` | `Image@2.2.3`, 2x `Label@2.5.1` |
| `BrowseLayout_Flexible_SocialFeed_ver5.0` | 2x `Image@2.2.3`, 2x `Label@2.5.1` (flexible height) |

When generating a gallery:

1. Use `Control: Gallery@2.15.0`. Studio's default insert emits the
   `BrowseLayout_*_ver5.0` names above. The shared reference screens use the short names `Vertical` and
   `VariableHeight` (both appear in production files, so both load). A
   short-name `Horizontal` is unconfirmed here; the long name is confirmed.
   Pick the layout by behavior: horizontal for a row, vertical for a
   fixed-height list, flexible/variable height for cards whose height depends
   on their content. Don't invent other names.
2. Delete every default child. Don't carry over `Label`,
   `Classic/Icon`, or `Rectangle`; keep `Image` only for a real picture.
3. Put modern controls in the template: usually a single `GroupContainer@1.5.0`
   (AutoLayout) holding `ModernText` / `ModernBadge` / `ModernButton` /
   `ModernAvatar` / `ModernPersona` (see `people.md`). Use the container's `Fill` and `BorderColor` instead of a
   `Rectangle`. Don't position the row's controls with `X`: Studio can save it
   as `0` on paste, which stacks the whole row at the left edge (see
   `studio-errors.md`).
4. For a flexible-height gallery, end the template container with a 1px
   "auto height" container and set the card's `Height` from its `Y`
   (see the `ListPage.yml` and `GridAndForm.yml` reference screens).
5. Inside a template, `ThisItem` and `Parent.TemplateWidth` /
   `Parent.TemplateHeight` are available. Set `TemplatePadding` on the gallery.
   `Parent.TemplateWidth` works only on the template's direct child; for the
   row shell pattern and gallery height rules see `layout-pitfalls.md`.

## Responsive rows

To make a gallery table respond to screen size (scroll, wrap, or a separate phone row), see `references/responsive-layout.md`.

Count rows with `Gallery.AllItemsCount`, not `CountRows(Gallery.AllItems)`; see
`formulas-and-components.md`.

## Sample: modern row template

```yaml
- gal_Requests:
    Control: Gallery@2.15.0
    Variant: Vertical
    Properties:
      Items: =colRequests
      TemplateSize: =72
      TemplatePadding: =0
      AccessibleLabel: ="Requests"
    Children:
      - con_Row:
          Control: GroupContainer@1.5.0
          Variant: AutoLayout
          Properties:
            LayoutDirection: =LayoutDirection.Horizontal
            LayoutGap: =12
            LayoutAlignItems: =LayoutAlignItems.Center
            PaddingLeft: =12
            Fill: =App.Theme.Colors.Background1
          Children:
            - txt_Name:
                Control: ModernText@1.0.2
                Properties:
                  Text: =ThisItem.Title
                  AccessibleLabel: =Self.Text
                  FillPortions: =1
            - bdg_Status:
                Control: ModernBadge@1.0.0
                Properties:
                  Content: =ThisItem.Status
                  Intent: =BadgeIntent.Informative
                  AccessibleLabel: =ThisItem.Status
```
