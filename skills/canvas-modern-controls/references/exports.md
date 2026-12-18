# Exported apps: `extract_msapp.py`

A solution `.zip` (Solutions > Export) or an app's `.msapp` is a zip file that
holds the app's YAML in `Src/*.pa.yaml`. `scripts/extract_msapp.py` reads it
with the Python standard library; `python3 -I extract_msapp.py --help` lists
every option.

## Options

| Option | Use |
|---|---|
| `--list` | Show the apps in a solution |
| `--app NAME` | Pick one app from a solution with several (logical or display name) |
| `--out DIR` | Where to write; must be new or empty |
| `--split-formulas` | Move the named formulas into `App Formulas.fx` (needs PyYAML) |
| `--split PROPERTY=FILE` | Move another App property, such as `StartScreen`, into its own `.fx` file |
| `--flows` | Also write the solution's cloud flows (solution `.zip` only) |
| `--summary PATH` / `--no-summary` | Put the summary elsewhere (a `.md` file or a folder), or skip it |
| `--no-catalog`, `--no-studio-files` | Skip `data-catalog.json`, or Studio's own files |
| `--force` | Write into a non-empty folder or over an existing summary; only with the user's say-so |

The checker skips `.fx` files, so split formulas aren't checked. The script
writes into a fresh folder only; it doesn't merge an export into a folder that
already holds the app's source. That needs the project's own sync step, which
compares files and keeps local edits.

## What it writes

- **The app's YAML**: `App.pa.yaml`, one `.pa.yaml` per screen, `Components/`.
- **`export-summary.md`**: the export file and solution version, when the app
  was last saved in Studio, when it was extracted and by which script version,
  the screen size (use it for "Target device" in SKILL.md), a map of the
  files, and warnings: a flow called but not added to the app, or errors
  Studio saved with the app. It's regenerated on each extraction, so it is
  never named `README.md`. If the project keeps no Markdown in its app folder
  (check its CLAUDE.md or contributing notes), use `--summary PATH`, for
  example into `docs/`, or `--no-summary`.
- **`data-catalog.json`**: what formulas can name. It lists each table and its
  columns, any Dataverse choices, and each flow and connector added to the app,
  with its inputs, what it returns and a `call` line. Use each `name` exactly:
  it can differ from the internal name or be disambiguated, such as
  `Name (SettingName)`. From a solution it also lists environment variables
  (no secret values).
- **`References/`, `Properties.json`, `Header.json`**: Studio's own files,
  copied unchanged. Read `data-catalog.json` rather than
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

Copy the shape of the flow's `call` line in `data-catalog.json`. Required
inputs are positional, in the order listed; optional ones go in one record as
the last argument. What the flow returns is a record:

```
UploadProjectFile.Run(ProjectID, EstimateID, {file: {name: f.Name, contentBytes: f.Value}})
PowerAppsToCSV.Run(json).linkoutput
```

A flow must be added to the app before a formula can call it (Studio: Data >
Add data > Power Automate). When the script warns that one isn't, tell the
user.
