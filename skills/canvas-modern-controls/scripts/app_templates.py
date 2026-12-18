#!/usr/bin/env python3
"""Read an app's References/Templates.json: each control type's version and properties.

Studio saves one template per control type in an app's .msapp. Each one in
UsedTemplates has the version and the control's XML definition, which lists
every property with its type (an enum name such as ButtonAppearance), default
and direction (in or out). PcfTemplates (Header, Table, Toolbar, ...) have a
version and PcfConversions (add / remove / rename per version step) but no
property list.

check_canvas_yaml.py uses this, when an app's Templates.json is available, to
check controls against that app's own template versions. It's optional: the
skill's hand-kept rules still apply without it.

Usage (prints a summary):
    python3 -I app_templates.py PATH/References/Templates.json

Standard library only.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import NamedTuple
from xml.etree import ElementTree

NS = "{http://schemas.microsoft.com/appMagic}"
# Template names that don't match the YAML control name by case and prefix.
# Only names confirmed against an app's YAML (same version in both) are mapped.
# Others keep their own name, so they can't collide with a YAML control:
# Microsoft_CoreControls_Button@1.5.13 is not Classic/Button@2.2.0 or Button@0.0.x.
PCF_NAMES = {
    "PowerAppsOneGrid": "Table",
    "PowerAppsOneGridTemplate_dataField": "TableDataField",
    "PowerApps_CoreControls_Toolbar": "Toolbar",
}
PCF_PREFIXES: tuple[str, ...] = ()
# Plain value types: anything else in a property's datatype is an enum (or a
# record/table type, which a formula can't name as Type.Member anyway).
VALUE_TYPES = frozenset(s.lower() for s in (
    "String", "Number", "Boolean", "Color", "Image", "Media", "Date", "DateTime", "Time",
    "Record", "Table", "Array", "Object", "Currency", "Hyperlink", "Guid", "Void", "Any",
    "UntypedObject", "Untyped", "Expression", "Integer", "Decimal", "Float", "Enum",
    "Video", "Audio", "Blob", "Pen", "Screen", "Control",
))
# Properties a control gets from its AutoLayout parent container, which no
# template lists (seen on every control type in the CIP app export).
PARENT_PROPS = frozenset({
    "FillPortions", "AlignInContainer",
    "LayoutMinWidth", "LayoutMinHeight", "LayoutMaxWidth", "LayoutMaxHeight",
})
# Templates whose property list is incomplete because the parent control adds
# properties (TableDataField gets HeaderText from the Table): don't check them.
INCOMPLETE = frozenset({"tabledatafield"})


class Prop(NamedTuple):
    datatype: str
    direction: str  # "in", "out", "inout" or "" when the template doesn't say
    default: str


class Template(NamedTuple):
    name: str        # as in Templates.json (modernText, PowerAppsOneGrid)
    version: str
    props: dict[str, Prop] | None  # None for PCF templates (no property list)
    conversions: list[dict]        # PCF only


def yaml_key(template_name: str) -> str:
    """The key a YAML `Control:` name maps to: lower case, no Classic/ or PCF prefix."""
    name = PCF_NAMES.get(template_name, template_name)
    for prefix in PCF_PREFIXES:
        if name.startswith(prefix):
            name = name[len(prefix):]
    return name.lower()


def control_key(control: str) -> str:
    """`Classic/Icon@2.5.0` -> "icon"; `ModernText@1.0.0` -> "moderntext"."""
    name = control.split("@")[0]
    if name.startswith("Classic/"):
        name = name[len("Classic/"):]
    return name.lower()


def parse_template_xml(xml: str) -> dict[str, Prop]:
    """Every property the template declares or includes (inputs, outputs and common ones)."""
    root = ElementTree.fromstring(xml)
    props: dict[str, Prop] = {}
    for el in root.iter():
        tag = el.tag.split("}")[-1]
        if tag in ("property", "includeProperty") and el.get("name"):
            name = el.get("name")
            prev = props.get(name)
            if tag == "property" or prev is None:
                props[name] = Prop(el.get("datatype", "") or (prev.datatype if prev else ""),
                                   el.get("direction", "") or (prev.direction if prev else ""),
                                   el.get("defaultValue", "") or (prev.default if prev else ""))
    return props


def read_templates(text: str) -> dict[str, Template]:
    """Templates.json text -> {yaml key: Template}. Unparseable XML gives props=None."""
    data = json.loads(text)
    out: dict[str, Template] = {}
    for t in data.get("UsedTemplates") or []:
        props = None
        try:
            props = parse_template_xml(t.get("Template") or "")
        except ElementTree.ParseError:
            pass
        out[yaml_key(t["Name"])] = Template(t["Name"], str(t.get("Version", "")), props or None, [])
    for t in data.get("PcfTemplates") or []:
        key = yaml_key(t["Name"])
        if key not in out:
            out[key] = Template(t["Name"], str(t.get("Version", "")), None, list(t.get("PcfConversions") or []))
    return out


def read_templates_file(path: Path) -> dict[str, Template]:
    return read_templates(path.read_text(encoding="utf-8-sig"))


def is_enum(datatype: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z]\w*", datatype)) and datatype.lower() not in VALUE_TYPES


class AppTemplates(NamedTuple):
    """One app's templates, plus every enum type name they use (to tell an enum from a control name)."""
    source: str
    by_key: dict[str, Template]
    enums: frozenset[str]

    def for_control(self, control: str) -> Template | None:
        return self.by_key.get(control_key(control))


def load_app_templates(path: Path) -> AppTemplates:
    by_key = read_templates_file(path)
    enums = frozenset(p.datatype for t in by_key.values() for p in (t.props or {}).values() if is_enum(p.datatype))
    return AppTemplates(str(path), by_key, enums)


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__.split("Usage")[1].split("Standard")[0].strip(), file=sys.stderr)
        return 2
    try:
        templates = read_templates_file(Path(argv[0]))
    except (OSError, ValueError, KeyError) as exc:
        print(f"{argv[0]}: {exc}", file=sys.stderr)
        return 2
    for key, t in sorted(templates.items()):
        detail = f"{len(t.props)} properties" if t.props else f"PCF, {len(t.conversions)} conversion step(s)"
        print(f"{t.name}@{t.version} ({detail})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
