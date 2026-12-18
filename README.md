# canvas-modern-controls

A [Claude Code](https://claude.com/claude-code) skill that keeps generated Power Apps
canvas app YAML on current **modern controls** (`ModernText`, `ModernButton`,
`GroupContainer`, ...) and away from classic controls and pre-2026 control versions.
It ships a checker script that flags what the skill's rules cover, with line numbers.

## What it's for

Microsoft's `canvas-apps` plugin builds and edits apps through a live Studio session
(Canvas Authoring MCP). This skill doesn't need a session, so it covers the work around
that:

- **Review and fix YAML offline**: from git, a pull request, or a pasted snippet.
- **Audit an existing app** for classic controls and older control versions. It separates
  classic controls from older versions of modern ones and from controls that only look
  old (`Header`, `Table`, `Toolbar`, `Gallery`).
- **Migrate classic controls to modern ones**, with property renames and behavior changes.
- **Lint repeatably**: the checker gives the same result every run, so it fits CI or a
  pre-commit hook.
- **Fix Studio paste errors** (PA1001, PA2108, PA2231) before pasting, and pre-check
  Studio's Accessibility checker.
- **Second-pass the plugin's output**: build with the plugin, then run the checker over
  the result.

When a Studio session is connected, `describe_control` is the authority on control
versions and properties; the tables here are the offline fallback.

```
skills/canvas-modern-controls/
  SKILL.md              rules, control picker, sample screen (loaded when triggered)
  references/           per-control and per-topic notes, loaded on demand
  scripts/              check_canvas_yaml.py, app_templates.py, control_versions.py, extract_msapp.py,
                        fluent_icons.txt
tests/                  pytest suite for the scripts
evals/trigger-evals.json  20 should/should-not-trigger prompts for description tuning
```

## Install

Copy or symlink `skills/canvas-modern-controls` into `~/.claude/skills/` (all projects)
or `<project>/.claude/skills/`.

## Make it trigger reliably

The skill description is the trigger. In past sessions it triggered when the prompt
named screens, prototypes, errors on paste, or accessibility, and could be missed when
a prompt only said "continue the app". Add one line to the project's `CLAUDE.md`:

> Use the `canvas-modern-controls` skill before writing, editing, or reviewing any Canvas App YAML (`.pa.yaml`, screens, components, `App Formulas.fx`), even for a one-control edit.

## Checker

```sh
python3 -m pip install pyyaml jsonschema   # jsonschema only for --schema
python3 -I skills/canvas-modern-controls/scripts/check_canvas_yaml.py --schema path/to/screens
python3 -m pytest tests
```

Exit 0 clean, 1 problems, 2 usage or I/O error (including no files found). It checks
YAML syntax, classic controls, Creator Kit components that now have a modern equivalent
(warnings), renamed properties, Studio-rejected properties, component
rules, accessibility and lint warnings. It cannot see Power Fx type errors; Studio or
`compile_canvas` remains the final check.

A path can also be an app's `.msapp` or a solution `.zip`: the checker reads each app's
`Src/*.pa.yaml` into a temporary folder, checks it, and names findings `<app>/<file>`.
Apps with no YAML source (older sample apps in a solution) are skipped with a note.

## Control versions

`references/control-versions.json` lists the newest version of each control the skill
knows, where it was seen (a Studio insert, or only a Learn example), and whether moving
up from an older version renames properties.

```sh
# A new screen or snippet must use versions the app already has
python3 -I skills/canvas-modern-controls/scripts/check_canvas_yaml.py --app app/ new-screen.yml
# The app's versions against the newest known
python3 -I skills/canvas-modern-controls/scripts/check_canvas_yaml.py --versions app/
# Move every ModernText in a folder to the newest known version (dry run without --write)
python3 -I skills/canvas-modern-controls/scripts/control_versions.py --upgrade ModernText --write screens/
```

Each PATH is checked as its own app (each app in an export too). In an app, an older
version than the newest known is a note, once per control type; two versions of one
control is a warning, since Studio's own exports can do that. With `--app`, a control in
the new YAML at a version the app doesn't have is a problem.

With an app's `References/Templates.json` (found automatically in an export or a folder
written by `extract_msapp.py`, or given with `--templates FILE`), each control is also
checked against that app's own template: a version other than the template's (which also
finds a repo that has drifted from the app), properties the template lacks (Studio's PA2108),
setting an output such as a text input's `Text`, and an enum of the wrong type. With a
solution holding several apps, `--app` needs `--app-name`. `app_templates.py
Templates.json` prints what an app's templates contain.

`control_versions.py` edits text, not the app. For files synced from Studio, update the
control in Studio first (it migrates properties), then sync. It changes every file or
none, refuses downgrades and moves marked `renames`, warns on moves not yet checked in
Studio, won't touch an `.msapp` or `.zip`, and uses only the Python standard library.

## Extracting an app

```sh
python3 -I skills/canvas-modern-controls/scripts/extract_msapp.py Solution_1_0_0_1.zip --list
python3 -I skills/canvas-modern-controls/scripts/extract_msapp.py Solution_1_0_0_1.zip \
  --app "My App" --out my-app --split-formulas
```

Writes the app's `Src/*.pa.yaml` (screens, `App.pa.yaml`, `Components/`) into a new or
empty folder, using only the Python standard library, and an `export-settings.yaml` that
records the app and options used.

Run it again on a folder that already has the app and it compares instead of
overwriting: each screen, component and `.fx` file property by property, ignoring how
Studio formats YAML and the default values it leaves out, and listing controls Studio
renamed, version changes and blank formulas. `--apply` writes the changed and new files,
asking for each, and stops if the folder has uncommitted git changes. Files keep their
names and the comments at their top. Comparing and the settings file need PyYAML.
`references/exports.md` walks through the whole cycle (export, first extraction, change
in Studio, sync).

`export-summary.md` is always written. It records the export file and its modified time,
the solution version, when the app was last saved in Studio, when it was extracted and by
which version of the script, the screen size, a map of the files, and warnings: a flow
that's called but not added to the app, or errors Studio saved with the app.

Next to the YAML goes an `export-catalog.json` (turn it off with `--no-catalog`), a digest of
`References/DataSources.json`. It lists each table and its
columns under the names formulas use, any Dataverse choices, and each flow and connector
added to the app, with its inputs, what it returns and the shape of the call. From a
solution it also lists the environment variables, leaving out the values of secrets.
`--flows` (solution `.zip` only) adds the solution's cloud flows in `flows/`: each
definition, plus an `index.json` with each flow's trigger, inputs, returned fields,
actions, whether it's added to the app, and which files call it. Whether or not `--flows`
is used, and from an `.msapp` too, a `<name>.Run(` call with no flow of that name added to
the app gives a warning. An `.msapp` holds only the app, so its catalog has no environment
variables and `--flows` isn't available; the summary says so.

Studio's own files are copied unchanged, one file each as Studio keeps them: the
`References/` folder (`DataSources.json`, `Templates.json`, `Themes.json`,
`ModernThemes.json`, `Resources.json`), `Properties.json` (screen size, feature flags,
component libraries, saved error counts) and `Header.json` (document version, last saved
time). `--no-studio-files` leaves them out.

Other options: `--split-formulas` (which needs
PyYAML) moves the named formulas into `App Formulas.fx`, and `--split PROPERTY=FILE`
does the same for another App property. It drops Studio's editor state, a byte order
mark and CRLF line endings, and refuses entries that would land outside the folder. It
doesn't merge into an existing copy of the app; keeping a repo in step with Studio
needs a sync step that compares files and keeps local edits.

`--summary PATH` writes the summary to a `.md` file or an existing folder outside the app
folder, for projects that keep no Markdown there; it then says where the app folder is.
Like `--out`, it won't replace an existing file without `--force`. `--no-summary` skips it.

## Credits and sources

- Microsoft Learn and [microsoft/Power-Fx](https://github.com/microsoft/Power-Fx/tree/main/docs) docs.
- `references/pa.schema.yaml` is Microsoft's `pa.schema.yaml` v3.0 from
  [microsoft/PowerApps-Tooling](https://github.com/microsoft/PowerApps-Tooling) (MIT).
- Naming rules and control prefixes in `SKILL.md` are abbreviated from Matthew Devaney's
  [Power Apps Coding Standards](https://www.matthewdevaney.com/power-apps-coding-standards-for-canvas-apps/);
  read the original for the full guide.
- `references/accessibility.md` ("Beyond the checker") draws on [aidevme/powerplatform-accessibility-docs](https://github.com/aidevme/powerplatform-accessibility-docs).
- `references/fluent-icons.md` follows [thepowerappsguy/power-apps-fluenticon-reference](https://github.com/thepowerappsguy/power-apps-fluenticon-reference).

## License

MIT (see `LICENSE`). `references/pa.schema.yaml` remains Microsoft's, also MIT.
