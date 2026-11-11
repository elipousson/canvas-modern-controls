# Attachments: `ModernAttachments@1.3.0`

The modern file-attachment control. It replaces the classic `Attachments@2.3.0`
(and the `DataCard`-bound attachment control inside a classic form). Use it to
stage files for upload, show a record's saved attachments, and mark saved files
for removal.

Sources: Microsoft Learn, `modern-control-attachments` (page `ms.date`
2026-10-01, updated 2026-10-13, checked 2026-11-09; **preview feature**); the
docs' example YAML (`ModernAttachments@1.3.0`); the video description and
chapter list of "Power Apps FINALLY Gets Modern Attachments" (Reza Dorrani,
`7Ur6Zwv3rIA`). **The video transcript could not be downloaded** (YouTube
returned HTTP 429 to `yt-dlp` on 2026-11-09), so nothing here comes from the
spoken content; its last chapter, "Important updates for Power Apps attachments
control" (10:29), is unread. The docs win. Studio wins over both.

## What it is

Unlike the classic control it works **outside a form**: its `Attachments`
output goes straight into `Patch`, and inside a form `SubmitForm` saves it with
the record. Adding a file only **stages** it in the app; nothing is written to
the data source until `Patch` or `SubmitForm` runs.

It provides a file picker plus web drag and drop, file-count, file-size and
file-type limits, markers for saved files / unsaved additions / files marked
for removal, file-type icons, modern theming, and per-file events.

## Properties

| Property | Notes |
|---|---|
| `Items` | Files to display. Bind to a record's attachment table (`Gallery.Selected.Attachments`) for SharePoint or Dataverse attachments. `=Blank()` for a pure uploader that only stages new files (the Dataverse file-column pattern) |
| `MaxAttachments` | Maximum number of attachments (number). Separate from the per-file size limit |
| `MaxAttachmentSize` | Maximum size of each **new** attachment, in **MB**. The data source can enforce its own, smaller limit |
| `AcceptedFileTypes` | Single-column table of extensions: `=[".pdf", ".docx"]`. Doesn't invalidate files already saved. Guides selection only; it doesn't replace data-source validation or security policy |
| `DisplayMode` | `Edit` allows adding and removing; `View` hides the drop area and upload actions and shows existing files for download; `Disabled` blocks interaction |
| `AccessibleLabel` | Screen-reader label for the purpose of the attachments |
| `BasePaletteColor` | Base color of the control's palette |
| `X`, `Y`, `Width`, `Height` | Layout (the docs' example uses `Width: =Min(Parent.Width, 480)`, `Height: =300`) |

## Outputs and events

| Property | Notes |
|---|---|
| `Attachments` | Output table of the control's attachments. Pass it directly to `Patch` for an attachment column. Each row has `Name` and `Value` (the content): the docs' file-column example uses `First(Ctl.Attachments).Name` and `.Value` |
| `AttachmentsCount` | Current count, excluding files marked for removal |
| `IsUploading` | True while files are being added to the control's **in-memory** state. Not confirmation that `Patch`/`SubmitForm` saved them |
| `OnAddFile` | Runs **once per added file**, not once per batch |
| `OnRemoveFile` | Runs when the user removes an attachment |
| `OnSelect` | Runs when the user selects a file; the default downloads or opens it |
| `OnError` | Runs when **adding** fails (over a limit, wrong type). The docs' example is `=Notify(Self.LastError.Message, NotificationType.Error)`. Save failures are handled separately, around `Patch` |

## Behavior to design around

| Action | Result |
|---|---|
| Add more files than there are slots left | Accepts up to the limit and reports the ones it couldn't add. Check before saving |
| Add a file over the size limit or of a wrong type | Rejected, reported through `OnError` |
| Remove a new, unsaved file | Discarded from the staged additions |
| Remove a **saved** file | Marked for removal; deleted from the data source only when you save |
| Add a file with the same name as an existing attachment | The control adds a suffix to avoid the collision. **It is not a replace** |

Keep the selected record unchanged while there are unsaved attachment edits;
offer save or discard before the user moves to another record.

## Patterns (from the docs)

SharePoint list item attachments, no form:

```yaml
- Attachments1:
    Control: ModernAttachments@1.3.0
    Properties:
      Items: =RequestsGallery.Selected.Attachments
      MaxAttachments: =5
      MaxAttachmentSize: =10
      AcceptedFileTypes: =[".pdf", ".docx"]
      AccessibleLabel: ="Supporting documents for the selected request"
      DisplayMode: =If(IsBlank(RequestsGallery.Selected), DisplayMode.Disabled, DisplayMode.Edit)
      Width: =Min(Parent.Width, 480)
      Height: =300
      OnError: =Notify(Self.LastError.Message, NotificationType.Error)
```

Save with a button (note the `IfError` wrapper; `Patch` raises no error by
itself, so without it the success message shows even on failure):

```powerfx
If(
    IsBlank(RequestsGallery.Selected),
    Notify("Select a request before saving.", NotificationType.Warning),
    IfError(
        Patch(Requests, RequestsGallery.Selected, {Attachments: Attachments1.Attachments}); true,
        Notify("Attachments couldn't be saved. " & FirstError.Message, NotificationType.Error),
        Notify("Attachments saved.", NotificationType.Success)
    )
)
```

Inside a form: add the **Attachments** field to the form, keep the generated
data card's binding, set the limits on the control, and save with
`SubmitForm(Form)`; `ResetForm(Form)` discards unsaved edits.

Dataverse **file column** (one file per record): `Items: =Blank()`,
`MaxAttachments: =1`, and `Patch` a single record, not the table:
`{'Document File': {FileName: First(Ctl.Attachments).Name, Value: First(Ctl.Attachments).Value}}`,
then `Reset(Ctl)`. Don't pass the whole `Attachments` table to a file column.
Clearing the control doesn't delete a file already stored.

## Uploading somewhere other than a list item (document library + flow)

A SharePoint **document library** written by
a Power Automate flow (`UploadFile.Run`), not an item's attachment
column, so the `Patch` pattern doesn't apply. Stage with `Items: =Blank()`, then
run the flow per staged file from a button (or `OnAddFile`), then `Reset` the
control:

```powerfx
ForAll(
    Ctl.Attachments As File,
    UploadProjectFile.Run(ProjectID, EstimateID, {file: {contentBytes: File.Value, name: File.Name}})
);
Reset(Ctl)
```

`contentBytes: File.Value` is the same shape the classic control's
`FileAttachment.Value` had. Not tested in Studio.

## Limitations

- Preview feature: test before relying on it in production.
- Drag and drop works on the web; on mobile use the device file picker. Mobile
  availability, download behavior and file-size metadata vary by device.
- The control's limits don't override the data source's size or type policies.
- Dataverse file columns take one file per record.

## Unverified

- The **transcript** was not read (see the top). Check the 10:29 chapter
  ("Important updates") in the video.
- The columns of `Attachments` beyond `Name` and `Value`, and the columns of
  `Items` for a standalone uploader, are not documented; use `describe_control`
  or the Studio formula bar.
- Whether `OnAddFile` exposes the added file to the formula (the docs only say
  it runs per file), so the examples read `Ctl.Attachments`, not the event.
- Whether `Reset(Ctl)` works on a control inside a **component** the same way
  (the docs use it on a screen). Inside a component, never use `UpdateContext`
  or `loc*`: keep state in an output property or a `Set(var…)` global.
