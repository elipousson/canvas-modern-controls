#!/usr/bin/env python3
"""Check Power Apps canvas YAML (.pa.yaml / screen .yml) against the skill's rules.

Usage:
    python3 -I check_canvas_yaml.py [--schema] [--versions] [--app APP [--app-name NAME]]
        [--templates FILE] [--no-notes] [--no-a11y] [--no-warn] PATH ...

PATH is a file, or a directory searched recursively for *.yml and *.pa.yaml,
or an export: an app's .msapp or a solution .zip. An export's Src/*.pa.yaml
is read into a temporary folder (every app in a solution) and removed after
the run; findings name those files as <app>/<file>. To keep the files, use
extract_msapp.py instead.

Findings have one of four severities. Only "problem" makes the exit status 1:

  problem  classic controls (a Form@/TypedDataCard@ with a Modern* Variant is
           the modern form and passes); pre-2026 property names on modern controls;
           properties Studio rejects (PA2108); Layout* on ManualLayout
           containers; Input/Event custom properties without a Default
           (PA2231); UpdateContext/loc* in components; self-referencing
           properties; non-record Default on tab lists/dropdowns; PresenceBadge
           in an avatar group's ItemPresence; invalid
           FluentIcon names; ' #' in a plain formula; YAML syntax (PA1001);
           with --schema, structure that breaks Microsoft's pa.schema.yaml;
           with --app, a control at a version the app doesn't already use.
  note     previous versions of modern controls (Text@0.0.x, ...). Still
           modern; update them in Studio (references/updates-2026.md).
           Also, once per control type, an app on an older version than the
           newest in references/control-versions.json (or a newer one).
  a11y     static approximations of Studio's Accessibility checker
           (references/accessibility.md).
  warn     performance/copy-paste lint: CountRows(gallery.AllItems), data
           mutated inside ForAll, a formula naming a control that exists only
           in another file of the same folder; one control type at two
           versions in one app; a Creator Kit (Power CAT) code component that
           now has a modern equivalent.

Versions are compared per app: each PATH is one app (each app in an export is
its own). --app APP adds an existing app (folder or export) as the baseline:
the PATHs are then checked as part of that app, so a new screen or snippet
must use a version the app already has. APP's own files aren't reported.
--versions also prints each app's versions against the newest known.

When an app's References/Templates.json is available (in an export, in a
folder written by extract_msapp.py, beside the files, or given with
--templates), each control is also checked against that app's own template:
a version other than the template's (Studio's record wins over the YAML, so
this also finds a repo that has drifted from the app), a property the
template doesn't have (PA2108), setting an output property, and an enum of
the wrong type (BadgeAppearance on a button). Properties from
an AutoLayout parent (FillPortions, LayoutMin*, ...) and table columns are
exempt. Without Templates.json these checks are skipped; the rules above still
apply.

Exit status: 0 clean, 1 problems found, 2 usage or I/O error (including "no
files found", so an empty glob cannot pass silently).

This is not a substitute for Studio or compile_canvas: it cannot see Power Fx
type errors. It only catches what the skill already knows about.
"""
from __future__ import annotations

import argparse
import functools
import importlib.util
import json
import re
import sys
import tempfile
from pathlib import Path
from typing import Iterable, Iterator, NamedTuple

try:
    import yaml
except ImportError:  # pragma: no cover - environment problem, not a code path
    sys.exit("check_canvas_yaml.py needs PyYAML: python3 -m pip install pyyaml")

HERE = Path(__file__).resolve().parent
SCHEMA_PATH = HERE.parent / "references" / "pa.schema.yaml"
FLUENT_ICONS = frozenset((HERE / "fluent_icons.txt").read_text().split())

# --- severities -------------------------------------------------------------
PROBLEM, NOTE, A11Y, WARN = "problem", "note", "a11y", "warn"
PREFIX = {PROBLEM: "", NOTE: "note: ", A11Y: "a11y: ", WARN: "warn: "}


class Finding(NamedTuple):
    line: int  # 1-based; 0 when there is no meaningful line (schema errors)
    severity: str
    message: str


# --- rule data --------------------------------------------------------------
# Truly classic controls: always a problem. Header@ and Table@/TableDataField@
# are modern (Microsoft Learn), so they are deliberately absent.
CLASSIC = re.compile(r"^(Label|Rectangle|Form|TypedDataCard|Attachments|Classic/.*)@")
# The modern form is the same Form@/TypedDataCard@ with a Modern* Variant
# (Studio 2026-12: Form@2.4.4 Variant Modern, TypedDataCard@1.0.8 Variant
# ModernTextualEdit / ModernDateEdit, with ModernText / ModernTextInput children).
MODERN_VARIANT_OK = re.compile(r"^(Form|TypedDataCard)@")
# Classic children Studio puts in a new gallery. Image@ is allowed: real pictures are fine.
GALLERY_CLASSIC = re.compile(r"^(Label|Rectangle|Classic/.*)@")
# Pre-2026 versions of modern controls: still work, Studio offers "Update".
PREVIOUS_VERSION = re.compile(
    r"^(Text|Button|Badge|TextInput|NumberInput|DatePicker|ComboBox|Progress)@"
)
# Creator Kit (Power CAT) code components with a modern equivalent. They appear as
# `Control: CodeComponent` with `ComponentName: cat_PowerCAT.<Name>` (names checked
# against the Creator Kit reference app and microsoft/powercat-code-components).
POWERCAT_COMPONENT = re.compile(r"^(?:[A-Za-z][A-Za-z0-9]*_)?PowerCAT\.(\w+)(?:\([0-9a-fA-F-]{36}\))?$")
POWERCAT_REPLACEMENTS = {
    "Breadcrumb": "ModernBreadcrumb (preview; references/breadcrumb.md)",
    "Card": "ModernCard (references/card.md)",
    "Facepile": "ModernAvatarGroup (preview; references/people.md)",
    "Icon": "ModernIcon, or an icon-only ModernButton",
    "Persona": "ModernPersona (preview; references/people.md)",
    "Pivot": "ModernTabList",
    "ProgressIndicator": "ModernProgressBar (references/progress-bar.md)",
    "SearchBox": "ModernTextInput with Type: =TextInputType.Search",
    "SpinButton": "ModernNumberInput",
    "Spinner": "ModernSpinner",
}
# Property names replaced in the February 2026 updates (references/updates-2026.md).
OLD_PROPS = frozenset({
    "FontColor", "FontSize", "FontItalic", "FontUnderline", "FontStrikethrough",
    "BorderRadius", "ThemeColor", "Weight", "Fields",
})
# Properties Studio rejects (PA2108), by control-name prefix. ModernNumberInput
# really does use HintText; ModernTextInput uses Placeholder.
WRONG_PROPS = {"ModernTextInput": {"HintText": "Placeholder"}}
# A ManualLayout container has none of the AutoLayout container's own layout
# properties. FillPortions and LayoutMin/Max* come from an AutoLayout parent and
# are valid on any child, so they are not listed.
LAYOUT_PROPS = re.compile(
    r"^Layout(Direction|Gap|AlignItems|JustifyContent|Wrap|Overflow[XY]?)$"
)
# Enum values confirmed in Studio's autocomplete (add more once verified).
KNOWN_ENUMS = {
    "TabListAppearance": {"FilledCircular", "Subtle", "SubtleCircular", "Transparent"},
    "SpinnerAppearance": {"Inverted", "Primary"},
}
NONEXISTENT_ENUMS = ("TabListAlignment",)  # in Microsoft's docs, not in Studio
ICON_CONTROLS = ("ModernButton", "ModernIcon", "ModernDataGridColumn")
ICON_LITERAL = re.compile(r'^=\s*(?:"(\w+)"|FluentIcon\.(\w+))\s*$')
RECORD_DEFAULT_CONTROLS = ("ModernTabList", "ModernDropdown")
# A plain (unquoted, single-line) formula value: "Key: =expr".
PLAIN_FORMULA = re.compile(r"^(\s*)([A-Za-z0-9_]+): (=.*)$")

# Accessibility. Studio flags every control a screen reader user can reach, and
# lists buttons and text with their own Text too; the fix is AccessibleLabel: =Self.Text.
INTERACTIVE = frozenset({
    "ModernButton", "ModernCombobox", "ModernDropdown", "ModernTextInput",
    "ModernNumberInput", "ModernDatePicker", "ModernCheckbox", "ModernToggle",
    "ModernSwitch", "ModernRadio", "ModernSlider", "ModernRating",
    "ModernInformationButton", "ModernText", "ModernBadge", "ModernAttachments",
    "ModernTabList", "ModernDataGrid", "ModernCardGallery", "ModernBreadcrumb",
    "ModernAvatarGroup",
    "RichTextEditor", "Toolbar", "Table", "Gallery",
    "TextInput", "ComboBox", "DatePicker", "NumberInput", "Button",
    "Classic/Button", "Classic/TextInput", "Classic/Dropdown", "Classic/ComboBox",
    "Classic/CheckBox", "Classic/Toggle", "Classic/Slider", "Classic/Rating",
    "Classic/DatePicker", "Classic/Radio", "Classic/Timer",
})  # Timer has no AccessibleLabel (PA2108), so it is not listed.
# Containers that are focusable as a whole; being out of the tab order is not a defect.
TAB_EXEMPT = frozenset({"Gallery", "Table", "ModernDataGrid", "ModernCardGallery"})
# Pictures and icons are decorative (hidden from screen readers) unless they act as buttons.
PICTURE = frozenset({"Image", "ModernIcon", "ModernAvatar", "Classic/Icon"})
FOCUS_THICKNESS = ("FocusedBorderThickness", "FocusBorderThickness")

# Formula lint
MUTATORS = r"Patch|Collect|ClearCollect|Remove|RemoveIf|UpdateIf|Clear"
COUNT_ALLITEMS = re.compile(r"\bCountRows\(\s*[\w.]+\.AllItems\s*\)")
CONTROL_DEF = re.compile(r"^\s*- (\w+):\s*\n\s+Control:", re.M)
# Control names look like "prefix_Name" (btn_Save); plain words are never flagged.
CONTROL_NAME_USE = re.compile(r"\b[A-Za-z]\w*_\w+\b")


class Loader(yaml.SafeLoader):
    """SafeLoader that reads a bare `=` as the string "=" instead of YAML's !!value."""


Loader.add_constructor("tag:yaml.org,2002:value", lambda loader, node: "=")


# --- YAML node helpers (compose() nodes keep line numbers) --------------------
def scalar(node) -> str | None:
    """The text of a scalar node, or None for anything else (or a missing node)."""
    return node.value if isinstance(node, yaml.ScalarNode) else None


def items(node) -> list[tuple[str, yaml.Node, yaml.Node]]:
    """(key text, key node, value node) for each entry of a mapping node, else []."""
    if isinstance(node, yaml.MappingNode):
        return [(scalar(k) or "", k, v) for k, v in node.value]
    return []


def child(node, key: str):
    """The value node under `key` in a mapping node, or None."""
    for name, _, value in items(node):
        if name == key:
            return value
    return None


def line_of(node) -> int:
    return node.start_mark.line + 1


# --- formula lint -----------------------------------------------------------
def strip_formula(text: str) -> str:
    """Blank out string literals and comments, keeping length and newlines.

    Lets the regexes below ignore `Patch(` inside "..." or a // comment.
    Power Fx escapes a quote inside a string by doubling it.
    """
    out: list[str] = []
    i, n = 0, len(text)
    while i < n:
        if text[i] == '"':
            j = i + 1
            while j < n:
                if text[j] == '"':
                    if j + 1 < n and text[j + 1] == '"':
                        j += 2
                        continue
                    break
                j += 1
            out.append('"' + " " * (j - i - 1) + '"')
            i = j + 1
        elif text.startswith("//", i):
            j = text.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i))
            i = j
        elif text.startswith("/*", i):
            j = text.find("*/", i)
            j = n if j < 0 else j + 2
            out.append(re.sub(r"[^\n]", " ", text[i:j]))
            i = j
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def split_call_args(code: str, start: int) -> list[str]:
    """Top-level arguments of the call whose `(` ends just before `start`."""
    depth, args, arg_start = 1, [], start
    for i in range(start, len(code)):
        c = code[i]
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
            if depth == 0:
                args.append(code[arg_start:i])
                break
        elif c == "," and depth == 1:
            args.append(code[arg_start:i])
            arg_start = i + 1
    return args


def has_mutating_forall(code: str) -> bool:
    """True if any ForAll( body (2nd argument onward) calls a data mutator."""
    for m in re.finditer(r"\bForAll\s*\(", code):
        body = ",".join(split_call_args(code, m.end())[1:])
        if re.search(r"\b(" + MUTATORS + r")\s*\(", body):
            return True
    return False


class Context:
    """Per-run state: which control names each file in a folder defines.

    Used only for the copy-paste check ("this formula names a control that
    exists only in another screen"). Names are indexed per file so a file is
    compared with its siblings, not with itself.
    """

    def __init__(self, files: Iterable[Path]) -> None:
        self.names: dict[Path, set[str]] = {}
        files = list(files)
        for f in {sib for p in files for sib in p.parent.glob("*.yml")} | set(files):
            try:
                self.names[f.resolve()] = set(CONTROL_DEF.findall(f.read_text(encoding="utf-8")))
            except (OSError, UnicodeDecodeError):
                continue  # unreadable siblings are reported when (and if) they are checked

    def only_elsewhere(self, path: Path) -> set[str]:
        mine = self.names.get(path.resolve())
        if mine is None:
            return set()
        others = set().union(*(v for k, v in self.names.items() if k != path.resolve()))
        return others - mine


def lint_formula(where: str, line: int, text: str, elsewhere: set[str]) -> Iterator[Finding]:
    code = strip_formula(text)
    if COUNT_ALLITEMS.search(code):
        yield Finding(line, WARN, f"{where}: CountRows(gallery.AllItems); use gallery.AllItemsCount (references/formulas-and-components.md)")
    if has_mutating_forall(code):
        yield Finding(line, WARN, f"{where}: collection or data source mutated inside ForAll; pass ForAll to one Patch/Collect call (references/formulas-and-components.md)")
    for ident in sorted(set(CONTROL_NAME_USE.findall(code)) & elsewhere):
        yield Finding(line, WARN, f"{where}: refers to {ident}, a control defined only in another file (copy-paste from another screen?)")


# --- per-control checks -------------------------------------------------------
def check_control(name: str, node, in_component: bool, gallery_depth: int,
                  elsewhere: set[str], tpl=None) -> Iterator[Finding]:
    ctl = scalar(child(node, "Control")) or ""
    variant = scalar(child(node, "Variant")) or ""
    line = line_of(node)
    where = f"{name} ({ctl})"
    is_modern = ctl.startswith(("Modern", "Toolbar"))

    if ctl == "CodeComponent":
        m = POWERCAT_COMPONENT.match(scalar(child(node, "ComponentName")) or "")
        if m and m.group(1) in POWERCAT_REPLACEMENTS:
            yield Finding(line, WARN, f"{name}: Creator Kit PowerCAT.{m.group(1)} has a modern equivalent, "
                                      f"{POWERCAT_REPLACEMENTS[m.group(1)]}; consider it for new work "
                                      "(references/replacements.md)")
    if CLASSIC.match(ctl) and not (MODERN_VARIANT_OK.match(ctl) and variant.startswith("Modern")):
        yield Finding(line, PROBLEM, f"{where}: classic control; see SKILL.md 'Never write these'")
    elif PREVIOUS_VERSION.match(ctl):
        yield Finding(line, NOTE, f"{where}: previous version of a modern control; update in Studio after reading its update guide (references/updates-2026.md)")
    if gallery_depth and GALLERY_CLASSIC.match(ctl):
        yield Finding(line, PROBLEM, f"{where}: classic control inside a gallery template")

    props = child(node, "Properties")
    for key, key_node, value_node in items(props):
        pl = line_of(key_node)
        text = scalar(value_node) or ""
        yield from lint_formula(where, pl, text, elsewhere)
        yield from check_property(where, ctl, variant, is_modern, in_component, key, pl, text)
        if tpl is not None:
            yield from check_against_template(where, ctl, is_modern, key, pl, text, tpl)
    yield from check_accessibility(where, ctl, props, line)
    yield from walk_children(child(node, "Children"), in_component,
                             gallery_depth + ctl.startswith("Gallery"), elsewhere)


def check_property(where: str, ctl: str, variant: str, is_modern: bool,
                   in_component: bool, key: str, pl: int, text: str) -> Iterator[Finding]:
    if is_modern and key in OLD_PROPS and not (key == "BorderRadius" and ctl.startswith("ModernCard")):
        yield Finding(pl, PROBLEM, f"{where}: pre-2026 property {key}; see references/updates-2026.md")
    if key == "Icon" and ctl.startswith(ICON_CONTROLS):
        m = ICON_LITERAL.match(text)
        icon = m and (m.group(1) or m.group(2))
        if icon and icon not in FLUENT_ICONS:
            yield Finding(pl, PROBLEM, f"{where}: icon {icon} is not a FluentIcon name; see references/fluent-icons.md")
    for prefix, renames in WRONG_PROPS.items():
        if ctl.startswith(prefix) and key in renames:
            yield Finding(pl, PROBLEM, f"{where}: unknown property {key} (PA2108); use {renames[key]}")
    if ctl.startswith("GroupContainer") and variant == "ManualLayout" and LAYOUT_PROPS.match(key):
        yield Finding(pl, PROBLEM, f"{where}: {key} not allowed on ManualLayout (PA2108)")
    for enum in NONEXISTENT_ENUMS:
        if re.search(r"\b" + enum + r"\.", text):
            yield Finding(pl, PROBLEM, f'{where}: {enum} is not a real enum in Studio; use plain text such as ="Start"')
    for enum, valid in KNOWN_ENUMS.items():
        for m in re.finditer(r"\b" + enum + r"\.(\w+)", text):
            if m.group(1) not in valid:
                yield Finding(pl, PROBLEM, f"{where}: {enum}.{m.group(1)} is not valid in Studio; use one of {sorted(valid)}")
    if re.fullmatch(r"=\s*Self\." + re.escape(key) + r"\s*", text):
        yield Finding(pl, PROBLEM, f"{where}: {key} references itself (circular)")
    if in_component and re.search(r"\bUpdateContext\b|\bloc[A-Z]\w*", text):
        yield Finding(pl, PROBLEM, f"{where}: UpdateContext/loc* not allowed in a component")
    if ctl.startswith("ModernAvatarGroup") and key == "ItemPresence" and "PresenceBadge." in text:
        yield Finding(pl, PROBLEM, f'{where}: ItemPresence takes a string such as "available", not PresenceBadge (references/people.md)')
    if ctl.startswith(RECORD_DEFAULT_CONTROLS) and key == "Default":
        # A plain string or bare identifier is not a record from Items.
        if re.fullmatch(r'=\s*("[^"]*"|\w+)\s*', text):
            yield Finding(pl, PROBLEM, f'{where}: Default must be a record like {{Value: "x"}}')


ENUM_VALUE = re.compile(r"=\s*'?([A-Za-z]\w*)'?\.(?:\w+|'[^']+')\s*")


def check_against_template(where: str, ctl: str, is_modern: bool, key: str, line: int,
                           text: str, tpl) -> Iterator[Finding]:
    """Check a property against the app's own template for this control (Templates.json)."""
    at = load_app_templates_module()
    t = tpl.for_control(ctl)
    if t is None or not t.props or at.control_key(ctl) in at.INCOMPLETE:
        return
    label = f"{t.name}@{t.version}"
    prop = t.props.get(key)
    if prop is None:
        already = (is_modern and key in OLD_PROPS) or any(
            ctl.startswith(prefix) and key in renames for prefix, renames in WRONG_PROPS.items())
        if key not in at.PARENT_PROPS and not already:
            yield Finding(line, PROBLEM, f"{where}: {key} isn't a property of {label}, this app's template "
                                         "(Templates.json); Studio rejects it (PA2108)")
        return
    if prop.direction == "out":
        yield Finding(line, PROBLEM, f"{where}: {key} is an output of {label}; read it, don't set it")
    m = ENUM_VALUE.fullmatch(text.strip())
    if m and at.is_enum(prop.datatype) and m.group(1) in tpl.enums and m.group(1) != prop.datatype:
        yield Finding(line, PROBLEM, f"{where}: {key} takes {prop.datatype} values in {label}, not {m.group(1)}")


def check_accessibility(where: str, ctl: str, props, line: int) -> Iterator[Finding]:
    """Static approximations of Studio's Accessibility checker (it can't see defaults)."""
    base = ctl.split("@")[0]
    p = {key: (scalar(v) or "") for key, _, v in items(props)}
    label_empty = p.get("AccessibleLabel", "").strip() in ("", "=", '=""')
    tab = p.get("TabIndex", "").lstrip("=").strip()
    tab_n = int(tab) if re.fullmatch(r"-?\d+", tab) else None
    accepts = p.get("AcceptsFocus", "").lstrip("=").strip().lower()
    out_of_tab = accepts == "false" or (tab_n is not None and tab_n < 0)
    is_picture = base in PICTURE
    has_onselect = p.get("OnSelect", "").strip().lstrip("=").strip() != ""
    clickable = is_picture and (
        has_onselect or accepts == "true" or (tab_n is not None and tab_n >= 0)
    )
    no_text = base in ("ModernText", "ModernBadge") and p.get("Text", "").strip() in ("", "=", '=""')

    # Studio's checker did not ask classic controls for AccessibleLabel (DocRouterFree.msapp: 0 of 95
    # classic buttons), so classic controls only get the tab-stop check.
    if label_empty and not no_text and not base.startswith("Classic/") and (clickable or (base in INTERACTIVE and not out_of_tab)):
        yield Finding(line, A11Y, f"{where}: Missing accessible label; set AccessibleLabel (references/accessibility.md)")
    if is_picture and not clickable and not label_empty:
        yield Finding(line, A11Y, f"{where}: decorative picture/icon has an AccessibleLabel; clear it or make it interactive")
    if clickable and out_of_tab:
        yield Finding(line, A11Y, f"{where}: Missing tab stop; clickable control has AcceptsFocus false / TabIndex -1")
    elif base in INTERACTIVE and out_of_tab and base not in TAB_EXEMPT:
        yield Finding(line, A11Y, f"{where}: Missing tab stop; interactive control is out of the tab order (AcceptsFocus false / TabIndex -1)")
    if base == "ModernText" and has_onselect:
        yield Finding(line, A11Y, f"{where}: text with OnSelect is not keyboard reachable; use ModernButton (Appearance Transparent or Subtle)")
    if tab_n is not None and tab_n > 0:
        yield Finding(line, A11Y, f"{where}: TabIndex {tab_n} above 0 breaks the natural order; use 0 or -1")
    for key in FOCUS_THICKNESS:
        if p.get(key, "").lstrip("=").strip() == "0":
            yield Finding(line, A11Y, f"{where}: Focus isn't showing; {key} is 0, use 2 or more")


def walk_children(node, in_component: bool, gallery_depth: int,
                  elsewhere: set[str], tpl=None) -> Iterator[Finding]:
    """Visit every control under a Children list or a name -> control mapping."""
    if isinstance(node, yaml.SequenceNode):
        for entry in node.value:
            yield from walk_children(entry, in_component, gallery_depth, elsewhere, tpl)
    elif isinstance(node, yaml.MappingNode):
        for key, _, value in items(node):
            if child(value, "Control") is not None:
                yield from check_control(key, value, in_component, gallery_depth, elsewhere, tpl)
            else:
                yield from walk_children(value, in_component, gallery_depth, elsewhere, tpl)


def check_components(node, elsewhere: set[str], tpl=None) -> Iterator[Finding]:
    for cname, _, cnode in items(node):
        for key, key_node, prop in items(child(cnode, "CustomProperties")):
            kind = scalar(child(prop, "PropertyKind"))
            default = scalar(child(prop, "Default")) or ""
            if kind in ("Input", "Event") and not default.strip().lstrip("=").strip():
                hint = "=false" if kind == "Event" else '=0, =false, =""'
                msg = f"{cname}.{key}: {kind} property needs a non-empty Default formula, not a bare '=' (e.g. {hint}, =Blank()) (PA2231)"
                # Studio itself exports `Default: =` for Event properties that return
                # None, so flag those as a warning, not a problem (seen in DocRouterFree.msapp).
                if kind == "Event" and (scalar(child(prop, "ReturnType")) or "").strip() == "None":
                    yield Finding(line_of(key_node), WARN, msg + "; Studio exports this form, so it may paste fine")
                else:
                    yield Finding(line_of(key_node), PROBLEM, msg)
        yield from walk_children(child(cnode, "Children"), True, 0, elsewhere, tpl)


# --- per-file checks ----------------------------------------------------------
def check_plain_formulas(text: str) -> Iterator[Finding]:
    """' #' inside a plain scalar starts a YAML comment, silently dropping the rest."""
    for n, raw in enumerate(text.split("\n"), 1):
        m = PLAIN_FORMULA.match(raw)
        if m and " #" in m.group(3) and not m.group(3).rstrip().endswith('"'):
            yield Finding(n, PROBLEM, f"{m.group(2)}: ' #' in a plain formula; YAML drops the rest (use a |- block)")


def schema_findings(text: str, validator) -> Iterator[Finding]:
    data = yaml.load(text, Loader=Loader)
    for err in sorted(validator.iter_errors(data), key=lambda e: [str(p) for p in e.path]):
        loc = "/".join(str(p) for p in err.path)
        yield Finding(0, PROBLEM, f"schema: {loc}: {err.message[:160]}")


def load_schema_validator():
    """(validator, None) for pa.schema.yaml, or (None, reason) if unavailable."""
    try:
        import jsonschema
    except ImportError:
        return None, "jsonschema is not installed (python3 -m pip install jsonschema)"
    try:
        schema = yaml.load(SCHEMA_PATH.read_text(encoding="utf-8"), Loader=Loader)
        return jsonschema.Draft7Validator(schema), None
    except Exception as exc:  # the published schema has a known bad regex; say so, don't hide findings
        return None, f"{type(exc).__name__}: {str(exc)[:120]}"


def check_file(path: Path, ctx: Context, validator=None, tpl=None) -> list[Finding]:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return [Finding(0, PROBLEM, f"cannot read file: {exc}")]

    findings = list(check_plain_formulas(text))
    try:
        root = yaml.compose(text)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        findings.append(Finding(mark.line + 1 if mark else 0, PROBLEM,
                                f"YAML syntax (PA1001): {getattr(exc, 'problem', exc)}; use a |- block for formulas containing ': '"))
        return findings
    if root is None:
        return findings

    elsewhere = ctx.only_elsewhere(path)
    screens = components = None
    if isinstance(root, yaml.MappingNode):
        screens, components = child(root, "Screens"), child(root, "ComponentDefinitions")
    if screens is not None:
        for _, _, screen in items(screens):
            findings += walk_children(child(screen, "Children"), False, 0, elsewhere, tpl)
    if components is not None:
        findings += check_components(components, elsewhere, tpl)
    if screens is None and components is None:
        # A fragment: a list of controls, or a mapping of name -> control.
        findings += walk_children(root, False, 0, elsewhere, tpl)

    is_full_app = isinstance(root, yaml.MappingNode) and any(
        child(root, k) is not None for k in ("Screens", "ComponentDefinitions", "App"))
    if validator is not None and is_full_app:
        findings += schema_findings(text, validator)
    return sorted(set(findings))


# --- command line -------------------------------------------------------------
ARCHIVE_SUFFIXES = (".msapp", ".zip")


@functools.cache
def load_extractor():
    """Import the sibling extract_msapp.py by path (python3 -I leaves the script's folder off sys.path)."""
    spec = importlib.util.spec_from_file_location("extract_msapp", HERE / "extract_msapp.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@functools.cache
def load_versions():
    """Import the sibling control_versions.py by path."""
    spec = importlib.util.spec_from_file_location("control_versions", HERE / "control_versions.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@functools.cache
def load_app_templates_module():
    """Import the sibling app_templates.py by path."""
    spec = importlib.util.spec_from_file_location("app_templates", HERE / "app_templates.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def find_templates(files: list[Path], roots: Iterable[Path] = ()) -> Path | None:
    """An app's References/Templates.json: under a root folder, or beside/above its files."""
    candidates = [Path(r) / "References" / "Templates.json" for r in roots]
    for f in files:
        candidates += [d / "References" / "Templates.json" for d in list(f.parents)[:4]]
    return next((c for c in candidates if c.is_file()), None)


def version_findings(groups: dict[str, list[Path]], baseline: list[Path] | None = None,
                     templates: dict | None = None) -> tuple[dict[Path, list[Finding]], dict[str, list]]:
    """Version problems, warnings and update notes, per app. Returns findings by file and uses by app.

    `templates` maps an app to its Templates.json (AppTemplates). When an app has one, each
    control's version must be its template's: Studio's own record wins over the YAML.
    """
    cv = load_versions()
    known = cv.load_known()
    base_uses, _ = cv.scan_files(baseline or [])
    out: dict[Path, list[Finding]] = {}
    uses_by_app: dict[str, list] = {}
    for app, files in groups.items():
        mine, _ = cv.scan_files(files)  # unreadable files are reported by check_file
        uses_by_app[app] = base_uses + mine
        counts = cv.versions_in_use(base_uses + mine)
        base_counts = cv.versions_in_use(base_uses)  # with --app, the existing app's version wins
        first: dict[tuple[str, str], object] = {}
        tpl = (templates or {}).get(app)
        for u in mine:
            t = tpl.for_control(u.name) if tpl is not None else None
            if t is not None and t.version:
                if not baseline:
                    first.setdefault((u.name, u.version), u)
                if u.version != t.version:
                    out.setdefault(u.path, []).append(Finding(u.line, PROBLEM, (
                        f"{u.name}@{u.version}, but the app's template is {u.name}@{t.version} (Templates.json). "
                        f"Use @{t.version}: Studio binds every {u.name} to that template, so another version's "
                        "properties can show as unknown (references/control-versions.json)")))
                continue
            if not (baseline and u.name in base_counts):  # the app's own versions aren't the snippet's to update
                first.setdefault((u.name, u.version), u)
            if baseline and u.name in base_counts:
                # New YAML for an existing app: use a version the app already has.
                if u.version not in base_counts[u.name]:
                    on = cv.app_version(base_counts[u.name])
                    out.setdefault(u.path, []).append(Finding(u.line, PROBLEM, (
                        f"{u.name}@{u.version}, but the app uses {u.name}@{on} ({base_counts[u.name][on]}x). "
                        f"Use @{on}: pasting another version can make Studio report valid properties as unknown "
                        "(references/control-versions.json)")))
                continue
            c = counts[u.name]
            if len(c) > 1:
                on = cv.app_version(c)
                if u.version != on:
                    out.setdefault(u.path, []).append(Finding(u.line, WARN, (
                        f"{u.name}@{u.version}, but this app mostly uses {u.name}@{on} ({c[on]}x). Studio exports "
                        "can mix versions, but write new YAML at one version; update the control in Studio to "
                        "line them up (references/control-versions.json)")))
        for (name, version), u in first.items():
            k = known.get(name)
            if k is None or cv.vkey(version) == cv.vkey(k.latest):
                continue
            if cv.vkey(version) < cv.vkey(k.latest):
                move = k.older.get(version, cv.UNCHECKED)
                msg = (f"{name}@{version}: @{k.latest} is the newest known ({k.describe()}; move is {move}). "
                       "Update it in Studio and sync; for YAML not in an app yet, control_versions.py --upgrade")
            else:
                msg = (f"{name}@{version} is newer than the skill's list (@{k.latest}); "
                       "add it to references/control-versions.json")
            out.setdefault(u.path, []).append(Finding(u.line, NOTE, msg))
    return out, uses_by_app


def extract_archive(path: Path, tmp: Path) -> tuple[dict[Path, str], list[str]]:
    """Write every app's Src/*.pa.yaml from an export into `tmp`. Returns {file: label} and errors.

    An app with no YAML source (a solution's older sample apps, say) is
    skipped with a note on stderr, so the other apps are still checked.
    """
    ex = load_extractor()
    labels: dict[Path, str] = {}
    try:
        export = ex.Export(path)
    except ex.ExtractError as exc:
        return labels, [f"{path}: {exc}"]
    with export:
        return _extract_apps(ex, export, path, tmp, labels)


def _extract_apps(ex, export, path: Path, tmp: Path, labels: dict[Path, str]) -> tuple[dict[Path, str], list[str]]:
    try:
        apps = ex.list_apps(export)
    except ex.ExtractError as exc:
        return labels, [f"{path}: {exc}"]
    errors: list[str] = []
    for i, app in enumerate(apps):
        try:
            src = ex.read_src(export, app)
        except ex.NoSourceError:
            print(f"{path.name}: skipped {app.name}: no Src/*.pa.yaml (saved before Studio wrote YAML source)",
                  file=sys.stderr)
            continue
        except ex.ExtractError as exc:
            errors.append(f"{path}: {exc}")
            continue
        out = tmp / f"{i}-{app.name}"
        try:
            templates = export.app_json(app, "References/Templates.json")
        except (ex.ExtractError, ValueError):
            templates = None
        if templates:
            (out / "References").mkdir(parents=True, exist_ok=True)
            (out / "References" / "Templates.json").write_text(json.dumps(templates), encoding="utf-8")
        for rel, text in src.items():
            dest = out / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(text, encoding="utf-8")
            labels[dest] = f"{app.name}/{rel}"
    return labels, errors


def collect_files(paths: Iterable[str], tmp: Path | None = None,
                  groups: dict[str, list[Path]] | None = None) -> tuple[list[Path], list[str], dict[Path, str]]:
    """Expand files, directories (recursively) and exports into a sorted list; report bad paths.

    Exports (.msapp, solution .zip) are extracted into `tmp`; the returned dict
    gives the name to print for each extracted file. If `groups` is given, it
    is filled with app name -> files: one app per PATH, one per app in an export.
    """
    files: set[Path] = set()
    errors: list[str] = []
    labels: dict[Path, str] = {}
    for n, raw in enumerate(paths):
        p = Path(raw)
        if p.is_file() and p.suffix.lower() in ARCHIVE_SUFFIXES:
            if tmp is None:
                errors.append(f"{raw}: exports need a temporary folder")
                continue
            got, errs = extract_archive(p, tmp / str(n))
            labels.update(got)
            files.update(got)
            errors += errs
            if groups is not None:
                for f, label in got.items():
                    groups.setdefault(f"{raw}: {label.split('/')[0]}", []).append(f)
        elif p.is_dir():
            found = set(p.rglob("*.yml")) | set(p.rglob("*.pa.yaml"))
            files.update(found)
            if groups is not None and found:
                groups.setdefault(raw, []).extend(sorted(found))
        elif p.is_file():
            files.add(p)
            if groups is not None:
                groups.setdefault(raw, []).append(p)
        else:
            errors.append(f"{raw}: no such file or directory")
    return sorted(files), errors, labels


def parse_args(argv: list[str]) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Check canvas app YAML against the skill's rules.")
    ap.add_argument("paths", nargs="+", metavar="PATH", help="file, directory (searched recursively), .msapp or solution .zip")
    ap.add_argument("--schema", action="store_true", help="also validate structure against references/pa.schema.yaml (needs jsonschema)")
    ap.add_argument("--versions", action="store_true", help="print each app's control versions against the newest known")
    ap.add_argument("--app", metavar="APP", help="existing app (folder, .msapp or solution .zip) whose versions the PATHs must match")
    ap.add_argument("--app-name", metavar="NAME", help="with --app on a solution holding several apps: the app's name, or part of it")
    ap.add_argument("--templates", metavar="FILE", help="an app's References/Templates.json to check controls against (found automatically in exports and extracted folders)")
    ap.add_argument("--no-notes", action="store_true", help="hide previous-version notes")
    ap.add_argument("--no-a11y", action="store_true", help="hide accessibility warnings")
    ap.add_argument("--no-warn", action="store_true", help="hide lint warnings")
    return ap.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    hidden = {NOTE: args.no_notes, A11Y: args.no_a11y, WARN: args.no_warn}

    with tempfile.TemporaryDirectory(prefix="check-canvas-") as tmp:
        return run(args, hidden, Path(tmp))


def run(args: argparse.Namespace, hidden: dict[str, bool], tmp: Path) -> int:
    groups: dict[str, list[Path]] = {}
    files, errors, labels = collect_files(args.paths, tmp, groups)
    baseline: list[Path] = []
    if getattr(args, "app", None):
        base_groups: dict[str, list[Path]] = {}
        baseline, app_errors, _ = collect_files([args.app], tmp / "app", base_groups)
        errors += app_errors
        if not baseline and not app_errors:
            errors.append(f"{args.app}: no .yml or .pa.yaml files found")
        if len(base_groups) > 1:  # a solution with several apps: use one
            names = {key.rsplit(": ", 1)[-1]: key for key in base_groups}
            wanted = (getattr(args, "app_name", None) or "").lower()
            hits = [n for n in names if wanted and wanted == n.lower()] or \
                   [n for n in names if wanted and wanted in n.lower()]
            if len(hits) != 1:
                print(f"{args.app} has {len(names)} apps; pick one with --app-name ({', '.join(sorted(names))})",
                      file=sys.stderr)
                return 2
            baseline = base_groups[names[hits[0]]]
        checked = set(files)
        baseline = [f for f in baseline if f not in checked]
        groups = {f"{args.app} (with {', '.join(args.paths)})": files}
    for err in errors:
        print(err, file=sys.stderr)
    if not files:
        print("no .yml or .pa.yaml files found", file=sys.stderr)
        return 2

    validator = None
    if args.schema:
        validator, reason = load_schema_validator()
        if validator is None:
            print(f"schema check skipped: {reason}", file=sys.stderr)

    ctx = Context(files)
    tpl_by_file: dict[Path, object] = {}
    tpl_by_app: dict[str, object] = {}
    at = load_app_templates_module()
    explicit = getattr(args, "templates", None)
    for app, members in groups.items():
        if explicit:
            path = Path(explicit)
        else:
            root = Path(args.app) if getattr(args, "app", None) else Path(app)
            path = find_templates(baseline or members, [root] if root.is_dir() else [])
        if path is None:
            continue
        try:
            loaded = at.load_app_templates(path)
        except (OSError, ValueError, KeyError) as exc:
            print(f"{path}: can't read templates ({exc}); template checks skipped", file=sys.stderr)
            continue
        where = explicit or ("the export" if path.is_relative_to(tmp) else str(path))
        print(f"{app}: checking controls against the app's templates ({where})", file=sys.stderr)
        tpl_by_app[app] = loaded
        for f in members:
            tpl_by_file[f] = loaded
    by_file, uses_by_app = version_findings(groups, baseline, tpl_by_app)
    counts = {PROBLEM: 0, NOTE: 0, A11Y: 0, WARN: 0}
    for f in files:
        for finding in sorted(set(check_file(f, ctx, validator, tpl_by_file.get(f))) | set(by_file.get(f, []))):
            if hidden.get(finding.severity):
                continue
            counts[finding.severity] += 1
            print(f"{labels.get(f, f.name)}:{finding.line}: {PREFIX[finding.severity]}{finding.message}")
    print(f"{len(files)} file(s) checked, {counts[PROBLEM]} problem(s), {counts[NOTE]} update note(s), "
          f"{counts[A11Y]} accessibility warning(s), {counts[WARN]} lint warning(s)")
    if getattr(args, "versions", False):
        cv = load_versions()
        for app, uses in uses_by_app.items():
            print(f"\nControl versions: {app}")
            print("\n".join(cv.table(uses)) or "  (no controls)")
    if errors:
        return 2
    return 1 if counts[PROBLEM] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
