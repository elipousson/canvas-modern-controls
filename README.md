# canvas-modern-controls

A [Claude Code](https://claude.com/claude-code) skill that keeps generated Power Apps
canvas app YAML on current **modern controls** (`ModernText`, `ModernButton`,
`GroupContainer`, ...) and away from classic controls and pre-2026 control versions.
It ships a checker script that flags what the skill's rules cover, with line numbers.

```
skills/canvas-modern-controls/
  SKILL.md              rules, control picker, sample screen (loaded when triggered)
  references/           per-control and per-topic notes, loaded on demand
  scripts/              check_canvas_yaml.py, fluent_icons.txt
tests/                  pytest suite for the checker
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
YAML syntax, classic controls, renamed properties, Studio-rejected properties, component
rules, accessibility and lint warnings. It cannot see Power Fx type errors; Studio or
`compile_canvas` remains the final check.

The checker uses PyYAML rather than [yaml12](https://posit-dev.github.io/py-yaml12/)
because it needs line numbers from the node tree (`yaml.compose`), which yaml12 does not expose.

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
