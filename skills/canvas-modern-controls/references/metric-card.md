# Metric card: `ModernMetricCard@1.2.0` (preview)

A KPI tile: a title, one formatted value, a description and an optional trend
badge. Use it instead of a hand-built `GroupContainer` of `ModernText` +
`ModernBadge` when the tile shows one value. Preview: not for production apps
without testing.

Sources: Microsoft Learn, `modern-control-metrics-card` (checked 2026-12-18);
Studio's YAML for a newly inserted control (2026-12-18). The docs' example uses
`@1.0.0`; Studio inserted `@1.2.0`. Not yet tested in Studio beyond insertion.

## Properties

| Property | Notes |
|---|---|
| `Title`, `Description` | Heading and supporting text. Blank hides the section |
| `DisplayText` | The value, **as text**. Format it yourself (`=Text(nTotal, "$#,##0")`). Blank shows an em dash, not 0. The card never aggregates |
| `TrendValue` | Number in the badge; the sign is added for you. `=Blank()` hides the badge. **New cards carry sample values (`18.6`)**: replace or blank them |
| `TrendText` | Text beside the badge; supply units here (`="% higher than last month"`). Stays visible when `TrendValue` is blank, so blank both to hide the comparison |
| `TrendType` | `=MetricCardTrendType.Positive` (default) / `Negative` / `Neutral`. Sets the badge color independent of the sign: fewer open requests is a negative number with `Positive` |
| `HighlightPosition`, `HighlightColor` | Accent strip: `=MetricCardHighlightPosition.Top` (default) / `Right` / `Bottom` / `Left` / `None`; color defaults to the theme brand |
| `Fill`, `BorderColor`, `BorderStyle`, `BorderThickness` | Theme defaults when unset |
| `RadiusTopLeft` (+3 corners) | Default 16. Unlike `ModernCard`, this card uses `Radius*`, not `BorderRadius` |
| `DropShadow` | `=DropShadow.Light` (default) through `ExtraBold`, or `None` |
| `TitleFont` / `TitleSize` / `TitleFontWeight` / `TitleItalic` | Same four for `DisplayText*` and `Description*`. No trend-text font or per-field color properties |
| `AutoHeight`, `Overflow` | `AutoHeight` defaults to `false` (default `Height` 200, `Width` 250). Fixed height clips (`Overflow.Hidden`) unless `=Overflow.Scroll` |
| `OnSelect`, `DisplayMode` | Clickable only with an `OnSelect` formula and `DisplayMode.Edit` |
| `AccessibleLabel`, `Tooltip`, `ContentLanguage` | Blank label: the control reads title, value, description and trend together. Write a full sentence when the visible text is terse |

Outputs: only `DisplayText` (the formatted text) and size/position. There's no
numeric output: keep the source number in a named formula or UDF and reference
that, not `crd_X.DisplayText`.

## Example

```yaml
- crd_OpenRequests_Dashboard:
    Control: ModernMetricCard@1.2.0
    Properties:
      Title: ="Open requests"
      DisplayText: =Text(fxOpenRequestCount, "#,##0")
      Description: ="As of today"
      TrendValue: =-12
      TrendText: ="% fewer than last month"
      TrendType: =MetricCardTrendType.Positive
      AutoHeight: =true
      Width: =280
```

Don't rely on the badge color alone to say whether a change is good; say it in
`TrendText` or `AccessibleLabel`.
