# Card: `ModernCard@1.3.0`

A single-concept tile (a document, contact, product) made of a header (title,
subtitle, optional small header image), an optional preview image, and an
optional description. Use it instead of hand-built info tiles.

Sources: Microsoft Learn, `modern-control-card` (page updated 2026-10-13,
checked 2026-10-30); the working `ModernCard` blocks in
`references/screens/ListPage.yml` and `FeatureLandingPage.yml`; and a
preview-period YouTube first look (The Power Apps Guy, "The New Power Apps
Card Control!"). The docs win. Video-only points are under "Unverified" at the
end. The docs' YAML examples use `@1.0.0`; the screens use `@1.3.0`.

## Properties (docs)

| Property | Notes |
|---|---|
| `Title`, `Subtitle`, `Description` | Header title; text beside/under it; text below the header |
| `Image`, `ImageAccessibleLabel` | Main preview image and its accessible label (alt text). `Image: =Blank()` for none. The docs' older name `ImageAltText` doesn't exist in Studio |
| `HeaderImage`, `HeaderImageAccessibleLabel` | Small avatar or icon in the header and its accessible label (confirmed in Studio; the docs' `HeaderImageAltText` doesn't exist) |
| `LayoutDirection` | `=LayoutDirection.Horizontal` / `Vertical`. The docs' property table calls it `Direction`, but their YAML example and the reference screens use `LayoutDirection` |
| Image placement | The docs' table says `ImagePosition` (before or after the header); their YAML example uses `ImagePlacement: =ImagePlacement.AfterHeader`. Use `describe_control` for the real name |
| `OnSelect`, `DisplayMode`, `Visible` | Selecting the card runs `OnSelect` |
| `Fill` | Background. With no explicit text colors, text switches to black or white for contrast |
| `TitleColor`, `SubtitleColor`, `DescriptionColor` | Explicit colors override the auto contrast |
| `TitleSize`, `SubtitleSize`, `DescriptionSize` | Font size in points |
| `BorderRadius`, `DropShadow` | Corner roundness (a single number; the card has no `Radius*` properties, confirmed in Studio); shadow style |
| `X`, `Y`, `Width`, `Height` | |

The card adapts to whichever sections are configured, but an **unset** slot is not
empty: per the Microsoft plugin, a card that sets only `Title` can render a placeholder
photo plus the literal words "Subtitle" and "Description", and the photo takes most of
the height so the real value is clipped (unconfirmed here; `compile_canvas` won't flag
it). Set every slot the card shows, give `Image` a real image or `=Blank()` as the
screens do, and give the card enough `Height` for the image band plus the text. Don't use
a card as a short KPI tile; use `ModernMetricCard` (preview, `metric-card.md`)
or an AutoLayout `GroupContainer` instead.

`ModernCard` has `OnSelect`; a `GroupContainer` does not (see `layout-pitfalls.md`).

Studio's sample images are named like `SampleCardImageShapes3D` and
`SampleCardHeaderImageDesigner`.

## In a gallery

The docs don't say whether a card can go in a gallery, but the video shows it
working, and it is the main reason to prefer it over a component (components
can't be placed in a gallery). Bind it to `ThisItem`
(`Title: =ThisItem.Name`) and size it from `Parent.TemplateWidth` /
`Parent.TemplateHeight`. Delete the classic children Studio adds first
(`references/gallery.md`).

## Unverified (video only)

Seen in the preview-period video; not in the docs. Some is likely outdated:
the video said title, subtitle and description colors and sizes could not be
changed, and the docs now list properties for all of them.

- Empty sections collapse, and the remaining parts expand to fill the space.
- Title and subtitle end in an ellipsis with no tooltip, so truncated text
  can't be read.
- Extra description lines take over the preview image's space, and once the
  card is full the image disappears and the description ends in an ellipsis.
- The whole card is one button: no per-card action buttons and no checkbox.
  (The docs list only `OnSelect`, which agrees.) For several actions use a
  `GroupContainer` with buttons.
- Preview image behavior values (center, fill, fit, stretch, tile).
