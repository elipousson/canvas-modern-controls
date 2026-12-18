# Exported apps: `extract_msapp.py`

A solution `.zip` (Solutions > Export) or an app's `.msapp` is a zip file that
holds the app's YAML in `Src/*.pa.yaml`. `scripts/extract_msapp.py` reads it
with the Python standard library; `python3 -I extract_msapp.py --help` lists
every option.

## Keeping an app's source in a repository

Studio is where the app lives; the folder is a copy you can read, search, review and
keep history for. The cycle:

1. **Export.** In Power Apps, Solutions > your solution > Export > Unmanaged, and
   download the `.zip`. (For an app outside a solution: open it in Studio, File > Save
   as > This computer, for an `.msapp`.)
2. **First extraction.** `python3 -I extract_msapp.py EXPORT.zip --list` names the apps;
   then `python3 -I extract_msapp.py EXPORT.zip --app NAME --out app --split-formulas`
   (`--flows` too, if the app calls flows). Commit the folder, `export-settings.yaml`
   included.
3. **Change the app.** Edit in Studio. To use YAML written or fixed outside Studio, copy
   it and paste it in Studio: right-click in the tree view > **Paste code**, or Ctrl+V
   (the browser must allow clipboard access). The App object can't be pasted: put App
   formulas in App's `Formulas` property in the formula bar. Save in Studio; the folder
   alone never changes the app.
4. **Sync.** Export again, commit or stash any work in the folder, then
   `python3 -I extract_msapp.py EXPORT.zip --out app`. Read the dry run: blank formulas
   and renamed controls are worth a look in Studio first. Then add `--apply` (it asks
   about each file), review with `git diff`, and commit.

YAML edited in the folder and not yet pasted into Studio shows up in the next sync as a
`changed` file going back to Studio's version. Answer `n` for it, then paste it into
Studio before the next export.

Power Platform's own Git integration (Solutions > Git connection) commits the same
`.pa.yaml` files from Studio directly, when an environment has it set up; this script is
for working from downloaded exports.

## Options

| Option | Use |
|---|---|
| `--list` | Show the apps in a solution |
| `--app NAME` | Pick one app from a solution with several (logical or display name) |
| `--out DIR` | Where to write. A new or empty folder gets everything; a folder that already has the app is compared (see Syncing) |
| `--split-formulas` | Move the named formulas into `App Formulas.fx` (needs PyYAML) |
| `--split PROPERTY=FILE` | Move another App property, such as `StartScreen`, into its own `.fx` file |
| `--flows` | Also write the solution's cloud flows (solution `.zip` only) |
| `--summary PATH` / `--no-summary` | Put the summary elsewhere (a `.md` file or a folder), or skip it |
| `--no-catalog`, `--no-studio-files` | Skip `export-catalog.json`, or Studio's own files |
| `--apply`, `--yes`, `--include-format`, `--diff`, `--all-changes` | Syncing an existing folder (below) |
| `--force` | Write every file without asking, even over uncommitted changes, and replace an existing `--summary` file; only with the user's say-so |

The checker skips `.fx` files, so split formulas aren't checked.

## Syncing a folder that already has the app

Run the same command again with `--out` pointing at the app's folder. Instead of
overwriting, the script compares each screen, component and `.fx` file with the
export's, property by property, and prints a dry run:

- `changed` lists each property `changed`, `added` or `removed`; `renamed` for a
  control Studio renamed (`FilterPanel -> FilterPanel_1`, from a copy and delete);
  `upgraded` for control version changes. A blank formula (`DisplayMode: =`) is
  flagged: check it in Studio before writing it.
- `format`: only formatting differs, or properties Studio left out because they
  are the default (`X: =0`, a container's `DropShadow.Light`, an enum default the
  app's `Templates.json` declares). Not written unless `--include-format`.
- `new`, `same`, and `local-only` (in the folder, not in the export; never deleted).

`--apply` writes the `changed` and `new` files, showing each diff and asking (y, n,
a = all the rest, q = stop); `--yes` doesn't ask. It stops if the folder has
uncommitted git changes (`--force` overrides). Each screen goes to the file that
already defines it, whatever that file is called, and comment lines at the top of a
file are kept. Studio's warning comment is dropped from every file. The generated
files (`export-catalog.json`, `export-summary.md`, Studio's files, flows) are
rewritten without asking. Review the result with `git diff` before committing.

## `export-settings.yaml`

The first extraction into a folder writes `export-settings.yaml` there, so later runs
need no options. Edit it to change:

| Setting | Meaning |
|---|---|
| `app` | The app the folder holds (logical or display name); replaces `--app` |
| `split` | App properties kept as `.fx` files, as `Property: file`; `--split` adds to it |
| `file_names` | File for a screen or component new to the folder, when not `<name>.pa.yaml` |
| `ignore` | Screens and components never synced (Studio's empty `Screen1` and `Component1` always are) |
| `studio_defaults` | More defaults Studio leaves out, by control type (no version), `Screen`, `Component` or `all` |
| `flows` | Where the solution's flows go, relative to the folder (e.g. `../flows`) |

Several apps from one solution go in separate folders, each with its own settings.

## What it writes

- **The app's YAML**: `App.pa.yaml`, one `.pa.yaml` per screen, `Components/`,
  without Studio's warning comment.
- **`export-settings.yaml`**: on the first extraction only (see above).
- **`export-summary.md`**: the export file and solution version, when the app
  was last saved in Studio, when it was extracted and by which script version,
  the screen size (use it for "Target device" in SKILL.md), a map of the
  files, and warnings: a flow called but not added to the app, or errors
  Studio saved with the app. It's regenerated on each extraction, so it is
  never named `README.md`. If the project keeps no Markdown in its app folder
  (check its CLAUDE.md or contributing notes), use `--summary PATH`, for
  example into `docs/`, or `--no-summary`.
- **`export-catalog.json`**: what formulas can name. It lists each table and its
  columns, any Dataverse choices, and each flow and connector added to the app,
  with its inputs, what it returns and a `call` line. Use each `name` exactly:
  it can differ from the internal name or be disambiguated, such as
  `Name (SettingName)`. From a solution it also lists environment variables
  (no secret values).
- **`References/`, `Properties.json`, `Header.json`**: Studio's own files,
  copied unchanged. Read `export-catalog.json` rather than
  `References/DataSources.json`, which is long and nests JSON inside strings.
  Open the others only when needed: `ModernThemes.json` for the custom theme,
  `Templates.json` for the control versions in use, `Resources.json` for image
  and media names. Don't edit them; nothing puts them back into the app.
- **`flows/`** (with `--flows`): each flow's definition, and `index.json` with
  its trigger, inputs, returned fields, actions, and which files call it. Read
  a flow's file to see what it does with its inputs.

An `.msapp` holds only the app: no environment variables, flow definitions or
solution version, and `--flows` isn't available. Its catalog still has each
flow's `call` line, and the flow-call warning still works.

## Calling a flow

Copy the shape of the flow's `call` line in `export-catalog.json`. Required
inputs are positional, in the order listed; optional ones go in one record as
the last argument. What the flow returns is a record:

```
UploadProjectFile.Run(ProjectID, EstimateID, {file: {name: f.Name, contentBytes: f.Value}})
PowerAppsToCSV.Run(json).linkoutput
```

A flow must be added to the app before a formula can call it (Studio: Data >
Add data > Power Automate). When the script warns that one isn't, tell the
user.
