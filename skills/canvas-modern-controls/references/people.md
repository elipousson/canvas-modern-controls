# People: Avatar, Persona and Avatar Group

Three modern controls show people. Pick by how many people and how much text:

| Need | Control |
|---|---|
| One person, picture or initials only (a gallery row, a header) | `ModernAvatar@1.1.0` (see `replacements.md`) |
| One person with name and one or two lines of detail | `ModernPersona@1.2.2` (preview) |
| Several people in a compact row (reviewers, team, owners) | `ModernAvatarGroup@1.3.1` (preview) |
| A list of people with actions per row | `Gallery@2.15.0` of `ModernPersona` or `ModernAvatar` (see `gallery.md`) |

None of them looks people up or shows live Teams presence: names, images and
presence come from your formulas (`User()`, Office 365 Users, a list column).
Persona and Avatar Group are preview: not for production apps without testing.

Sources: Microsoft Learn, `modern-control-persona` and
`modern-control-avatar-group` (checked 2026-12-18); Studio's YAML for newly
inserted controls (2026-12-18). The docs' examples use `@1.2.0` and `@1.3.0`;
Studio inserted `@1.2.2` and `@1.3.1`. Not yet tested in Studio beyond insertion.

## Persona: `ModernPersona@1.2.2`

Replaces an AutoLayout container holding a `ModernAvatar` and two or three
`ModernText` lines. There's no upgrade action from another control.

| Property | Notes |
|---|---|
| `Name`, `Caption`, `Details` | Three text lines. **Defaults are `User().FullName`, `User().Email` and blank**: set them, or every instance shows the signed-in user |
| `Image` | Default `User().Image`. `=Blank()` shows initials from `Name` |
| `Presence` | Enum: `=PresenceBadge.Available` / `Away` / `Busy` / `'Do not disturb'` / `Offline` / `'Out of office'` / `Blocked` / `Unknown` / `None` (default). Quote the members with spaces |
| `OutOfOffice` | Boolean; adds the out-of-office mark to the badge |
| `TextPosition` | `=PersonaTextPosition.After` (default) / `Before` / `Below` |
| `TextAlignment` | `=PersonaTextAlignment.Start` (default) / `Center` |
| `Align`, `VerticalAlign`, `Padding*` | Place the avatar + text block in the control |
| `Appearance` | Initials color: `=AvatarColor.Brand` (default), `AvatarColor.Cornflower`, ... (an enum here, not a string) |
| `Shape` | `=AvatarShape.Circular` / `Square` |
| `Font`, `Color`, `FontWeight`, `Italic`, `Underline`, `Strikethrough`, `LineHeight` | All lines. `Size` default 0 means per-line defaults |
| `NameColor` / `CaptionColor` / `DetailsColor`, `NameSize` (16) / `CaptionSize` (14) / `DetailsSize` (12) | Per line |
| `BorderColor`, `BorderStyle`, `BorderThickness`, `Radius*` | Control frame |
| `OnSelect`, `DisplayMode` | With an `OnSelect` formula it becomes a button (Enter/Space). Blank = display only |
| `AccessibleLabel`, `Tooltip` | Blank label is derived from the text and presence. With `OnSelect`, write a label that names the action |

Default size 220 × 69. No outputs beyond size and position.

```yaml
- per_Owner_ProjectDetails:
    Control: ModernPersona@1.2.2
    Properties:
      Name: =gblProject.Owner.DisplayName
      Caption: =gblProject.Owner.JobTitle
      Details: =""
      Image: =Blank()
      Presence: =PresenceBadge.None
```

## Avatar Group: `ModernAvatarGroup@1.3.1`

| Property | Notes |
|---|---|
| `Items` | Any table; map its columns with the per-item properties |
| `ItemName`, `ItemImage`, `ItemInitials`, `ItemPresence`, `ItemColor`, `ItemTooltip` | Per-row expressions. **Defaults are lower-case `ThisItem.name`, `ThisItem.image`, `ThisItem.presence`, `ThisItem.color`**: set every one your table doesn't have under those names, or `=""` |
| `ItemPresence` | **A string**, not the `PresenceBadge` enum: `"available"`, `"away"`, `"busy"`, `"do-not-disturb"`, `"offline"`, `"out-of-office"`, `"blocked"`, `"unknown"`. Anything else shows no badge |
| `ItemColor` | A string color name (`"red"`, `"gold"`, `"forest"`), not `RGBA()` or the enum. Blank falls back to `Appearance` |
| `Appearance` | `=AvatarColor.Brand` (default) and other `AvatarColor` members |
| `Layout` | `=AvatarGroupLayout.Stack` (overlap, default) / `Spread`; `Gap` for Spread |
| `MaxInlineItems` | Default 5; the rest go to an overflow list. Width can show fewer |
| `AvatarSize` | 16-128 in fixed steps (default 32); other values round down |
| `Shape` | `=AvatarShape.Circular` / `Rounded` / `Square` |
| `ShowPresence` | Default `true` |
| `OverflowIndicator` | `=AvatarGroupOverflowIndicator.Count` (default) / `Icon` / `Auto` |
| `Default` | Optional record from `Items` to preselect |
| `OnSelect`, `OnChange`, `DisplayMode` | Selection works in Edit mode even with no formula. Use one event, not both: activating the selected person again can fire `OnChange` |
| `AccessibleLabel`, `OverflowButtonLabel` | Set both, e.g. `="Project reviewers"`, `="Show more reviewers"` |
| `Padding*`, `Border*`, `Radius*` | The group's outer frame; use `Shape` for the avatars |

Output: `Selected` (one record with all its columns). Default size 300 × 64.
In `View` or `Disabled` mode the overflow list can't be opened, so don't hide
essential people behind it on a read-only screen.

```yaml
- avg_Reviewers_ProjectDetails:
    Control: ModernAvatarGroup@1.3.1
    Properties:
      Items: =colReviewers
      ItemName: =ThisItem.DisplayName
      ItemImage: =""
      ItemInitials: =""
      ItemPresence: =""
      ItemColor: =""
      ItemTooltip: =ThisItem.DisplayName
      ShowPresence: =false
      MaxInlineItems: =4
      AccessibleLabel: ="Project reviewers"
      OverflowButtonLabel: ="Show more reviewers"
```
