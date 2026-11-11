# Fluent icon names (`FluentIcon`)

The 181 values of the `FluentIcon` enum, for the `Icon` property of
`ModernButton`, `ModernIcon`, and data grid columns. Source: Power Apps Guy,
[power-apps-fluenticon-reference](https://github.com/thepowerappsguy/power-apps-fluenticon-reference)
(MIT, copied 2026-11-02; the repo has outline/filled previews for each name).
`scripts/fluent_icons.txt` holds the same list and `check_canvas_yaml.py` checks
literal icon names against it.

- Set `Icon: =FluentIcon.Home` (recommended) or the text form `Icon: ="Home"`.
  Pair with `IconStyle: =IconStyle.Outline` / `IconStyle.Filled`.
- It is not the full Fluent UI library (about 2,900 icons). A name outside this
  list is rejected (for example `DocumentEdit` and `CommentMultiple` do not exist).
- Not the classic `Icon.*` enum.
- `Toolbar@2.0.5` does not appear to accept this set as of June 2026 (source
  note). Its `ItemIconName` values that are known to work are plain names such as
  `"Add"`, `"Edit"`, `"Delete"`, `"Info"`; test any other name in Studio. The
  validator skips `ItemIconName`.
- Names that are easy to guess wrong: use `Chat` (not `CommentMultiple`),
  `Edit` or `Compose` (not `DocumentEdit`), `Dismiss` (not `Close`),
  `Checkmark` (not `Check`), `Delete` (not `Trash`), `Settings` (not `Gear`).

## All names

`Add` `Airplane` `Alert` `AppsList` `AppsListDetail` `ArrowCircleLeft` `ArrowCircleRight` `ArrowClockwise` `ArrowDown` `ArrowDownload` `ArrowExit` `ArrowExport` `ArrowImport` `ArrowLeft` `ArrowRedo` `ArrowReply` `ArrowReset` `ArrowRight` `ArrowSort` `ArrowSwap` `ArrowSync` `ArrowTrending` `ArrowUndo` `ArrowUp` `Attach` `BookClock` `BookContacts` `Bookmark` `BoxMultiple` `BriefcaseMedical` `Bug` `Building` `BuildingFactory` `BuildingRetail` `Calculator` `Calendar` `CalendarAdd` `CalendarMonth` `Call` `CallEnd` `Camera` `CameraDome` `Cart` `CellularData` `Chat` `Checkmark` `CheckmarkCircle` `ChevronDown` `ChevronLeft` `ChevronRight` `ChevronUp` `Circle` `CircleHalfFill` `ClipboardPaste` `Clock` `ClockAlarm` `Compose` `Copy` `CropInterim` `Cube` `CurrencyDollarEuro` `Cut` `Database` `Delete` `Desktop` `Diamond` `Dismiss` `DismissCircle` `DividerTall` `Document` `DocumentAdd` `DocumentArrowUp` `DocumentBulletList` `DocumentCheckmark` `DocumentPdf` `DrawShape` `Edit` `Emoji` `EmojiSad` `EmojiSmileSlight` `Eraser` `ErrorCircle` `Eye` `EyeOff` `Eyedropper` `Filter` `Flag` `Flash` `Folder` `Food` `FullScreenMaximize` `FullScreenMinimize` `Globe` `GlobeArrowUp` `GlobeClock` `GlobeError` `GlobeProhibited` `GlobeSync` `GlobeWarning` `GridDots` `Heart` `HeartPulse` `History` `Home` `Image` `Info` `Key` `Laptop` `Layer` `Library` `Lightbulb` `LineHorizontal` `Link` `Location` `LockClosed` `LockOpen` `Mail` `Mic` `Money` `MoreHorizontal` `Navigation` `NavigationLocationTarget` `NetworkCheck` `News` `Note` `Notebook` `NumberSymbol` `Open` `PanelLeft` `PanelRight` `People` `PeopleAdd` `Person` `PersonAdd` `PersonSupport` `Phone` `PhoneDesktop` `Pin` `Print` `Prohibited` `PulseSquare` `Question` `QuestionCircle` `Radar` `Ribbon` `Save` `SaveCopy` `Scan` `Search` `Send` `ServiceBell` `Settings` `Share` `ShareCloseTray` `Sparkle` `Star` `Subtract` `Tablet` `Tag` `TextBulletListDismiss` `TextBulletListSquare` `TextBulletListSquareClock` `TextBulletListSquareSettings` `TextBulletListSquareSparkle` `TextCaseTitle` `ThumbDislike` `ThumbLike` `ThumbLikeDislike` `Toolbox` `VehicleBus` `VehicleCar` `VehicleSubway` `VehicleTruck` `Video` `Warning` `WeatherPartlyCloudyDay` `WeatherRainShowersDay` `Wrench` `XboxController` `ZoomIn` `ZoomOut`
