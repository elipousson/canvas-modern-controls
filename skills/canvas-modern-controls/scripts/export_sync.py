#!/usr/bin/env python3
"""Compare an app's source from a Studio export with an app folder, and plan the sync.

extract_msapp.py uses this when its --out folder already has files: instead of
overwriting them, it compares each screen, component and .fx file with the
export's and reports what changed, property by property, ignoring how Studio
formats the YAML and the default values it leaves out.

Statuses, in the order they are listed:
  changed     the export changes what the file means
  new         the export has a screen, component or .fx file the folder hasn't
  format      only formatting differs (indentation, quotes, key order, formula
              line breaks) or properties Studio left out because they are the
              control's default; left alone unless asked
  same        nothing differs
  local-only  the folder defines a screen or component the export hasn't
              (never deleted)

Within a changed file each property is `changed`, `added` or `removed`;
`renamed` is a control Studio renamed (FilterPanel -> FilterPanel_1, which
happens when a control is copied and the original deleted); `upgraded` groups
control version changes. A property whose new value is a blank formula (`=`)
is flagged: check it in Studio before syncing it back.

A folder's export-settings.yaml (see SETTINGS_FILE) says which app it holds,
which App properties are kept as .fx files, file names for new screens,
screens to ignore, and more defaults. PyYAML is needed to compare YAML and to
read the settings.
"""
from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

SETTINGS_FILE = "export-settings.yaml"
STATUS_ORDER = ("changed", "new", "format", "same", "local-only")
CONTAINER_KEYS = ("Screens", "ComponentDefinitions", "Children")
SEP = " > "
# Studio's warning comment at the top of every exported file.
STUDIO_HEADER = re.compile(r"^# \*{20,}")
# Screens and components Studio adds to a new app; skipped when they have no controls.
STUDIO_PLACEHOLDERS = re.compile(r"^(Screen|Component)1$")
# Property values Studio leaves out of its export because they are the default,
# by control type (no version), `Screen`, `Component`, or `all`. Seen in the
# Baltimore CIP app's exports, 2026-09 to 2026-12. An app's Templates.json adds
# the defaults its templates declare; export-settings.yaml can add more.
STUDIO_DEFAULTS: dict[str, dict[str, list[str]]] = {
    "all": {"X": ["=0"], "Y": ["=0"]},
    "Screen": {"LoadingSpinnerColor": ["=App.Theme.Colors.Primary"]},
    "GroupContainer": {
        "DropShadow": ["=DropShadow.Light"], "FillPortions": ["=0"],
        "PaddingBottom": ["=0"], "PaddingLeft": ["=0"], "PaddingRight": ["=0"], "PaddingTop": ["=0"],
    },
    "Gallery": {"BorderColor": ["=App.Theme.Colors.Darker40"], "FillPortions": ["=1"]},
    "ModernButton": {
        "Appearance": ["=ButtonAppearance.Primary"], "FillPortions": ["=0"], "Height": ["=32"],
        "Layout": ["=ButtonLayout.IconBefore"],
    },
    "ModernCombobox": {"FillPortions": ["=0"]},
    "ModernText": {"FillPortions": ["=0"], "VerticalAlign": ["=VerticalAlign.Middle"]},
    "ModernTextInput": {"Type": ["=TextInputType.SingleLine"]},
    "Table": {"FillPortions": ["=0"]},
}
SETTINGS_KEYS = {"app", "split", "file_names", "ignore", "studio_defaults", "flows"}


class SyncError(Exception):
    pass


def _yaml():
    try:
        import yaml
    except ImportError as exc:  # pragma: no cover - environment problem
        raise SyncError("comparing with an app folder needs PyYAML: python3 -m pip install pyyaml") from exc
    return yaml


# --- settings -----------------------------------------------------------------
def read_settings(folder: Path) -> dict:
    """The folder's export-settings.yaml, checked; {} when there is none."""
    path = folder / SETTINGS_FILE
    if not path.is_file():
        return {}
    yaml = _yaml()
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise SyncError(f"{path} is not valid YAML: {exc}") from exc
    if not isinstance(data, dict):
        raise SyncError(f"{path} must be a mapping of settings")
    unknown = set(data) - SETTINGS_KEYS
    if unknown:
        raise SyncError(f"{path}: unknown setting(s) {', '.join(sorted(unknown))}; "
                        f"known: {', '.join(sorted(SETTINGS_KEYS))}")
    for key in ("split", "file_names", "studio_defaults"):
        if not isinstance(data.get(key) or {}, dict):
            raise SyncError(f"{path}: {key} must be a mapping")
    if not isinstance(data.get("ignore") or [], list):
        raise SyncError(f"{path}: ignore must be a list")
    for key in ("app", "flows"):
        if key in data and not isinstance(data[key], str):
            raise SyncError(f"{path}: {key} must be text")
    for name, file in (data.get("split") or {}).items():
        if not isinstance(file, str) or PurePosixPath(file).name != file or file in ("", ".", ".."):
            raise SyncError(f"{path}: split {name}: {file!r} must be a plain file name")
    for name, file in (data.get("file_names") or {}).items():
        if not isinstance(file, str) or not safe_rel(file):
            raise SyncError(f"{path}: file_names {name}: {file!r} must be a relative path inside the folder")
    return data


def starter_settings(app_name: str, display_name: str, split: dict[str, str], flows: bool) -> str:
    """export-settings.yaml for a folder extracted for the first time."""
    lines = [
        "# Settings for extract_msapp.py (canvas-modern-controls skill), which syncs this",
        "# folder from a Power Apps export: python3 -I extract_msapp.py EXPORT --out FOLDER",
        "# With these, a later run needs no --app or --split options.",
        "",
        f"# The app this folder holds: its logical name ({display_name}).",
        f"app: {app_name}",
    ]
    if split:
        lines += ["", "# App properties kept as .fx files (property: file).", "split:"]
        lines += [f"  {k}: {_yaml_scalar(v)}" for k, v in split.items()]
    else:
        lines += ["", "# App properties to keep as .fx files, e.g. Formulas: App Formulas.fx", "split: {}"]
    lines += [
        "",
        "# File for a screen or component new to this folder, when it shouldn't be",
        "# <name>.pa.yaml (Components/<name>.pa.yaml for a component). Existing files",
        "# are matched by the name they define, so a renamed file needs no entry.",
        "file_names: {}",
        "",
        "# Screens and components never synced. Studio's empty Screen1 and Component1",
        "# are always skipped.",
        "ignore: []",
        "",
        "# Property values Studio leaves out because they are the default, added to",
        "# the skill's list (export_sync.STUDIO_DEFAULTS) and the app's templates.",
        "# Keyed by control type without version, Screen, Component or all.",
        "studio_defaults: {}",
    ]
    lines += ["", "# Where the solution's cloud flows go, relative to this folder (e.g. ../flows).",
              "# Leave it out to skip them; --flows writes them to flows/ for one run."]
    lines.append("flows: flows" if flows else "# flows: flows")
    return "\n".join(lines) + "\n"


def _yaml_scalar(text: str) -> str:
    return text if re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_ .\-]*[A-Za-z0-9_]", text) else '"' + text.replace('"', '\\"') + '"'


def safe_rel(path: str) -> bool:
    p = PurePosixPath(path.replace("\\", "/"))
    return bool(path) and not p.is_absolute() and ".." not in p.parts and not re.match(r"^[A-Za-z]:", path)


def merge_defaults(*sources: dict | None) -> dict[str, dict[str, list[str]]]:
    """Defaults keyed by lower-case control type, each property -> list of values."""
    out: dict[str, dict[str, list[str]]] = {}
    for src in sources:
        for ctype, props in (src or {}).items():
            if not isinstance(props, dict):
                raise SyncError(f"studio_defaults {ctype}: must be a mapping of property: value")
            dest = out.setdefault(str(ctype).lower(), {})
            for prop, values in props.items():
                values = values if isinstance(values, list) else [values]
                dest.setdefault(str(prop), []).extend(str(v) for v in values)
    return out


def template_defaults(templates: dict) -> dict[str, dict[str, list[str]]]:
    """Defaults an app's templates declare ({key: app_templates.Template}), as formulas."""
    out: dict[str, dict[str, list[str]]] = {}
    for key, t in (templates or {}).items():
        for name, prop in (t.props or {}).items():
            if prop.default and prop.direction != "out":
                value = re.sub(r"%(\w+)\.RESERVED%", r"\1", prop.default)
                out.setdefault(key, {})[name] = ["=" + value]
    return out


# --- text ---------------------------------------------------------------------
def normalize_text(text: str) -> str:
    lines = [ln.rstrip(" \t") for ln in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    while lines and not lines[-1]:
        lines.pop()
    return "\n".join(lines) + "\n" if lines else ""


def split_leading_comments(text: str) -> tuple[list[str], str]:
    lines = normalize_text(text).split("\n")
    n = 0
    while n < len(lines) and lines[n].startswith("#"):
        n += 1
    return lines[:n], "\n".join(lines[n:])


def is_studio_header(header: list[str]) -> bool:
    return bool(header) and bool(STUDIO_HEADER.match(header[0]))


def strip_studio_header(text: str) -> str:
    header, body = split_leading_comments(text)
    return body if is_studio_header(header) else normalize_text(text)


_STRING = re.compile(r'"(?:[^"]|"")*"')


def normalize_fx(value: str) -> str:
    """A formula with whitespace outside string literals and a trailing ; removed."""
    out, last = [], 0
    for m in _STRING.finditer(value):
        out.append(re.sub(r"\s+", "", value[last:m.start()]))
        out.append(m.group(0))
        last = m.end()
    out.append(re.sub(r"\s+", "", value[last:]))
    return re.sub(r";+$", "", "".join(out))


def parse_yaml(text: str):
    """Parse with every scalar kept as text; None when it isn't valid YAML."""
    yaml = _yaml()
    try:
        return yaml.load(text, Loader=yaml.BaseLoader)
    except yaml.YAMLError:
        return None


def defined_names(text: str) -> tuple[str | None, list[str]]:
    parsed = parse_yaml(text)
    if isinstance(parsed, dict):
        for kind in ("Screens", "ComponentDefinitions"):
            if isinstance(parsed.get(kind), dict):
                return kind, list(parsed[kind])
    return None, []


def is_placeholder(name: str, text: str) -> bool:
    return bool(STUDIO_PLACEHOLDERS.match(name)) and not re.search(r"^\s*Children:", text, re.MULTILINE)


# --- property comparison ------------------------------------------------------
@dataclass
class Row:
    key: tuple[str, ...]
    ctrl_path: tuple[str, ...]
    control: str
    prop: tuple[str, ...]
    value: str
    norm: str
    type: str = ""


@dataclass
class Change:
    change: str  # changed, added, removed, renamed, default
    control: str
    type: str
    prop: str
    old: str | None
    new: str | None


def flatten(parsed) -> list[Row]:
    """One row per property. A Children list is keyed by control name, not position."""
    leaves: list[tuple[tuple[str, ...], str]] = []

    def walk(x, segs):
        if isinstance(x, dict) and x:
            for k, v in x.items():
                walk(v, segs + (str(k),))
        elif isinstance(x, list) and x:
            for i, el in enumerate(x):
                if isinstance(el, dict) and len(el) == 1:
                    [(k, v)] = el.items()
                    walk(v, segs + (str(k),))
                else:
                    walk(el, segs + (f"[{i + 1}]",))
        else:
            leaves.append((segs, "" if x is None or isinstance(x, (dict, list)) else str(x)))

    walk(parsed, ())
    rows = []
    for segs, value in leaves:
        p = -1
        for j in range(1, len(segs) - 1):
            if segs[j - 1] in CONTAINER_KEYS:
                p = j
        ctrl = segs[:p + 1] if p >= 0 else ()
        value = value.rstrip()
        rows.append(Row(segs, ctrl, segs[p] if p >= 0 else "", segs[p + 1:], value,
                        normalize_fx(value) if value.startswith("=") else value))
    types = {r.ctrl_path: r.value.split("@")[0] for r in rows if r.prop == ("Control",)}
    for r in rows:
        r.type = types.get(r.ctrl_path, "")
        if not r.type and len(r.ctrl_path) == 2:
            r.type = {"Screens": "Screen", "ComponentDefinitions": "Component"}.get(r.ctrl_path[0], "")
    return rows


def _parent(path: tuple[str, ...]) -> tuple[str, ...]:
    return path[:-2] if len(path) >= 2 and path[-2] == "Children" else path


def _under(path: tuple[str, ...], root: tuple[str, ...]) -> bool:
    return path[:len(root)] == root


def _rename(rows: list[Row], old: tuple[str, ...], new: tuple[str, ...]) -> list[Row]:
    out = []
    for r in rows:
        if _under(r.ctrl_path, old):
            ctrl = new + r.ctrl_path[len(old):]
            r = Row(new + r.key[len(old):], ctrl, ctrl[-1] if ctrl else "", r.prop, r.value, r.norm, r.type)
        out.append(r)
    return out


def detect_renames(old: list[Row], new: list[Row], min_similarity: float = 0.65) -> dict:
    """Controls Studio renamed: {old control path: new control path}.

    A control only in the old file is matched with one only in the new file
    under the same parent when their properties (and their children's, by
    relative path) mostly agree: the mean of the overlap of property paths and
    the overlap of paths with values.
    """
    renames = {}
    while True:
        old_paths = {r.ctrl_path for r in old if r.ctrl_path}
        new_paths = {r.ctrl_path for r in new if r.ctrl_path}
        old_only, new_only = old_paths - new_paths, new_paths - old_paths
        if not old_only or not new_only:
            break

        def tops(paths):
            return [p for p in paths if not any(q != p and _under(p, q) for q in paths)]

        def subtree(rows, root):
            keys = [r.key[len(root):] for r in rows if _under(r.ctrl_path, root)]
            vals = [(r.key[len(root):], r.norm) for r in rows if _under(r.ctrl_path, root)]
            return set(keys), set(vals)

        def overlap(a, b):
            return len(a & b) / len(a | b) if a | b else 1.0

        best = None
        for o in sorted(tops(old_only)):
            ak, av = subtree(old, o)
            for n in sorted(p for p in tops(new_only) if _parent(p) == _parent(o)):
                bk, bv = subtree(new, n)
                sim = (overlap(ak, bk) + overlap(av, bv)) / 2
                if sim >= min_similarity and (best is None or sim > best[2]):
                    best = (o, n, sim)
        if best is None:
            break
        renames[best[0]] = best[1]
        old = _rename(old, best[0], best[1])
    return renames


def _is_default(ctype: str, prop: tuple[str, ...], value: str, defaults: dict) -> bool:
    if len(prop) != 2 or prop[0] != "Properties":
        return False
    allowed = defaults.get("all", {}).get(prop[1], []) + defaults.get(ctype.lower(), {}).get(prop[1], [])
    return normalize_fx(value) in {normalize_fx(v) for v in allowed}


def diff_yaml(old_text: str, new_text: str, defaults: dict | None = None) -> list[Change] | None:
    """Property changes from the local file to the export's; None if either isn't valid YAML."""
    old_p, new_p = parse_yaml(old_text), parse_yaml(new_text)
    if old_p is None or new_p is None:
        return None
    old, new = flatten(old_p), flatten(new_p)
    out: list[Change] = []
    for o, n in detect_renames(old, new).items():
        old = _rename(old, o, n)
        ntype = next((r.type for r in new if r.ctrl_path == n), "")
        out.append(Change("renamed", n[-1], ntype, "", o[-1], n[-1]))
    old_by = {r.key: r for r in old}
    new_by = {r.key: r for r in new}
    for key in list(new_by) + [k for k in old_by if k not in new_by]:
        a, b = old_by.get(key), new_by.get(key)
        if a and b and a.norm == b.norm:
            continue
        r = b or a
        prop = SEP.join(r.prop)
        if a is None:
            out.append(Change("added", r.control, r.type, prop, None, b.value))
        elif b is None:
            kind = "default" if _is_default(a.type, a.prop, a.value, defaults or {}) else "removed"
            out.append(Change(kind, r.control, r.type, prop, a.value, None))
        else:
            out.append(Change("changed", r.control, r.type, prop, a.value, b.value))
    return out


def has_real_changes(changes: list[Change] | None) -> bool:
    return changes is None or any(c.change != "default" for c in changes)


def _squash(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip())


def diff_context(old: str, new: str, keep: int = 20, n: int = 60) -> tuple[str, str]:
    """The part of two long values that differs, with a little context."""
    a, b = _squash(old), _squash(new)
    m = min(len(a), len(b))
    pre = 0
    while pre < m and a[pre] == b[pre]:
        pre += 1
    suf = 0
    while suf < m - pre and a[len(a) - 1 - suf] == b[len(b) - 1 - suf]:
        suf += 1

    def cut(s):
        start, end = max(0, pre - keep), min(len(s), len(s) - suf + keep)
        mid = s[start:end]
        if len(mid) > n:
            mid = mid[:n - 3] + "..."
        return ("..." if start > 0 else "") + mid + ("..." if end < len(s) and not mid.endswith("...") else "")

    return cut(a), cut(b)


def describe_changes(changes: list[Change] | None, limit: int | None = 20) -> list[str]:
    if not changes:
        return []

    def short(x, n=60):
        x = _squash(x or "")
        return x[:n - 3] + "..." if len(x) > n else x

    lines = []
    versions: dict[tuple[str, str], int] = {}
    rest = []
    for c in changes:
        if c.change == "changed" and c.prop == "Control":
            versions[(c.old, c.new)] = versions.get((c.old, c.new), 0) + 1
        else:
            rest.append(c)
    for (o, n), count in versions.items():
        lines.append(f"upgraded {o} -> @{n.split('@')[-1]} ({count} control{'s' if count != 1 else ''})")
    n_default = 0
    for c in rest:
        if c.change == "default":
            n_default += 1
            continue
        prop = c.prop.removeprefix("Properties" + SEP).replace(SEP, ".")
        where = f"{c.control}.{prop}" if prop else c.control
        if c.change == "renamed":
            line = f"renamed  {c.old} -> {c.new}"
        elif c.change == "changed":
            o, n = diff_context(c.old or "", c.new or "")
            line = f"changed  {where}: {o} -> {n}"
        elif c.change == "added":
            line = f"added    {where}: {short(c.new)}"
        else:
            line = f"removed  {where}: {short(c.old)}"
        if c.change in ("added", "changed") and (c.new or "").strip() == "=":
            line += "  <- blank in the export; check in Studio"
        lines.append(line)
    if limit is not None and len(lines) > limit:
        lines = lines[:limit] + [f"... and {len(lines) - limit} more (--all-changes, or --diff)"]
    if n_default:
        lines.append(f"({n_default} default value(s) Studio leaves out; not counted)")
    return lines


# --- planning -----------------------------------------------------------------
@dataclass
class PlanItem:
    file: str            # relative to the folder, with /
    status: str
    text: str | None     # what would be written (None: same, local-only)
    added: int = 0
    removed: int = 0
    changes: list[Change] | None = field(default=None)


def line_counts(old: str, new: str) -> tuple[int, int]:
    """Lines added and removed. autojunk off: Studio's files repeat lines a lot."""
    added = removed = 0
    sm = difflib.SequenceMatcher(None, old.splitlines(), new.splitlines(), autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag != "equal":
            removed += i2 - i1
            added += j2 - j1
    return added, removed


def unified_diff(file: str, old: str, new: str) -> list[str]:
    return list(difflib.unified_diff(old.splitlines(), new.splitlines(), f"{file} (folder)", f"{file} (export)",
                                     lineterm="", n=2))


def index_folder(folder: Path) -> dict[str, str]:
    """{screen or component name: relative file} for the YAML files already in the folder."""
    found: dict[str, str] = {}
    if not folder.is_dir():
        return found
    for path in sorted(folder.rglob("*")):
        rel = path.relative_to(folder).as_posix()
        if not path.is_file() or path.suffix not in (".yaml", ".yml") or rel == SETTINGS_FILE \
                or rel.split("/")[0] in ("References", "flows") or rel.startswith("."):
            continue
        try:
            text = path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError):
            continue
        _, names = defined_names(text)
        for name in names:
            found.setdefault(name, rel)
    return found


def _key(name: str) -> str:
    return re.sub(r"[ _]", "", name).lower()


def choose_file(name: str, default: str, index: dict[str, str], file_names: dict[str, str]) -> str:
    """The folder's file that already defines `name`, else a configured name, else `default`."""
    if name in index:
        return index[name]
    hits = sorted(f for n, f in index.items() if _key(n) == _key(name))
    if hits:
        best = [f for f in hits if _key(PurePosixPath(f).name.split(".")[0]) == _key(name)]
        return (best or hits)[0]
    return file_names.get(name, default)


def plan_sync(proposed: dict[str, str], folder: Path, *, defaults: dict, fx_files: set[str],
              index: dict[str, str], local_names: dict[str, str] | None = None) -> list[PlanItem]:
    """Compare `proposed` ({relative file: text}, Studio's header already removed) with the folder."""
    items = []
    for rel, body in proposed.items():
        path = folder / rel
        if not path.is_file():
            items.append(PlanItem(rel, "new", body, len(body.splitlines()), 0))
            continue
        local = path.read_text(encoding="utf-8-sig")
        is_fx = rel.endswith(".fx")
        header, local_body = split_leading_comments(local)
        if is_fx:
            local_body, header = normalize_text(local), []
        elif is_studio_header(header):
            header = []
        body = normalize_text(body)
        local_body = normalize_text(local_body) if local_body.strip() else ""
        if local_body == body:
            items.append(PlanItem(rel, "same", None))
            continue
        text = "\n".join(header) + "\n" + body if header else body
        added, removed = line_counts(local_body, body)
        if is_fx:
            status = "format" if normalize_fx(local_body) == normalize_fx(body) else "changed"
            items.append(PlanItem(rel, status, text, added, removed))
        else:
            changes = diff_yaml(local_body, body, defaults)
            status = "changed" if has_real_changes(changes) else "format"
            items.append(PlanItem(rel, status, text, added, removed, changes))
    planned = set(proposed)
    local_only = {f for f in (local_names or index).values() if f not in planned}
    local_only |= {f for f in fx_files if f not in planned and (folder / f).is_file()}
    items += [PlanItem(f, "local-only", None) for f in sorted(local_only)]
    items.sort(key=lambda i: (STATUS_ORDER.index(i.status), i.file.lower()))
    return items
