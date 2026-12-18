#!/usr/bin/env python3
"""Extract a canvas app's YAML source (Src/*.pa.yaml) from an export.

Usage:
    python3 -I extract_msapp.py SOURCE --list
    python3 -I extract_msapp.py SOURCE --out DIR [--app NAME] [--split-formulas]
                                [--split PROPERTY=FILE ...] [--force]

SOURCE is a solution .zip (Solutions > Export) or an app's .msapp (File > Save
as > This computer, or the CanvasApps/ folder of an unpacked solution). An
.msapp is a zip file, so no Microsoft tooling is needed.

--list prints the apps in SOURCE (logical name, display name, version).
--out writes the app's Src/ files into DIR: App.pa.yaml, one .pa.yaml per
screen, Components/*.pa.yaml. DIR must be new or empty unless --force, which
overwrites the files the export has and leaves every other file alone.
Studio's editor state (Src/_EditorState*) and the rest of the .msapp (assets,
data source definitions) are not written. Line endings become LF and a UTF-8
byte order mark is dropped; nothing else in the text changes.

--app picks one app from a solution with several (logical name, display name,
or part of the logical name). A solution with one app needs no --app.

--split-formulas moves App.Properties.Formulas out of App.pa.yaml into
"App Formulas.fx" (the formula without its leading "="). --split PROPERTY=FILE
does the same for another App property, e.g. --split StartScreen=StartScreen.fx;
repeat it for several. Split properties are removed from App.pa.yaml so the
formula lives in one place. The checker does not read .fx files, so leave the
split off when the goal is only an audit. Splitting needs PyYAML.

Exit status: 0 done, 2 usage or I/O error.

Also importable: list_apps(), read_src() and safe_relpath() are used by
check_canvas_yaml.py to check an export without writing it anywhere.
"""
from __future__ import annotations

import argparse
import io
import re
import sys
import zipfile
from pathlib import Path, PurePosixPath
from typing import NamedTuple
from xml.etree import ElementTree

# Studio's editor state; not app source.
SKIP_PREFIXES = ("_EditorState",)
# A .pa.yaml file larger than this is not a real source file (guards against a zip bomb).
MAX_ENTRY_BYTES = 50 * 1024 * 1024
SRC_ENTRY = re.compile(r"^Src[/\\](.+\.pa\.yaml)$", re.IGNORECASE)
DEFAULT_FORMULAS_FILE = "App Formulas.fx"


class ExtractError(Exception):
    """A problem with SOURCE or the request; reported without a traceback."""


class NoSourceError(ExtractError):
    """The app has no Src/*.pa.yaml (saved before Studio wrote YAML source)."""


class App(NamedTuple):
    name: str          # logical name: the .msapp file name without _DocumentUri.msapp
    display_name: str
    version: str       # AppVersion from the solution; "" for a bare .msapp
    entry: str | None  # the .msapp entry in a solution zip; None for a bare .msapp


# --- reading ------------------------------------------------------------------
def _open_zip(path: Path) -> zipfile.ZipFile:
    try:
        return zipfile.ZipFile(path)
    except (OSError, zipfile.BadZipFile) as exc:
        raise ExtractError(f"{path}: not a solution .zip or .msapp ({exc})") from exc


def _is_msapp(zf: zipfile.ZipFile) -> bool:
    return any(n.replace("\\", "/").startswith("Src/") for n in zf.namelist())


def _solution_info(zf: zipfile.ZipFile) -> dict[str, tuple[str, str]]:
    """Map logical name -> (display name, version) from customizations.xml, if present."""
    if "customizations.xml" not in zf.namelist():
        return {}
    try:
        with zf.open("customizations.xml") as fh:
            root = ElementTree.parse(fh).getroot()
    except ElementTree.ParseError:
        return {}
    info = {}
    for app in root.iter("CanvasApp"):
        name = (app.findtext("Name") or "").strip()
        if name:
            info[name] = ((app.findtext("DisplayName") or name).strip(), (app.findtext("AppVersion") or "").strip())
    return info


def list_apps(source: str | Path) -> list[App]:
    """The canvas apps in a solution .zip, or the one app in an .msapp."""
    path = Path(source)
    if path.is_dir():
        raise ExtractError(f"{path} is a folder; it is already unpacked (point the checker at it directly)")
    if not path.is_file():
        raise ExtractError(f"{path}: no such file")
    with _open_zip(path) as zf:
        msapps = [n for n in zf.namelist() if n.lower().endswith(".msapp")]
        if not msapps:
            if _is_msapp(zf):
                return [App(path.stem, path.stem, "", None)]
            raise ExtractError(f"{path}: no canvas apps (.msapp) in this file")
        info = _solution_info(zf)
    apps = []
    for entry in sorted(msapps):
        name = re.sub(r"_DocumentUri\.msapp$", "", PurePosixPath(entry.replace("\\", "/")).name, flags=re.IGNORECASE)
        name = re.sub(r"\.msapp$", "", name, flags=re.IGNORECASE)
        display, version = info.get(name, (name, ""))
        apps.append(App(name, display, version, entry))
    return apps


def select_app(apps: list[App], wanted: str | None) -> App:
    """Pick one app by logical name, display name, or part of the logical name."""
    names = ", ".join(a.name for a in apps)
    if wanted is None:
        if len(apps) == 1:
            return apps[0]
        raise ExtractError(f"the export has {len(apps)} apps; pick one with --app ({names})")
    w = wanted.lower()
    hits = [a for a in apps if w in (a.name.lower(), a.display_name.lower())]
    if not hits:
        hits = [a for a in apps if w in a.name.lower()]
    if len(hits) != 1:
        raise ExtractError(f"--app {wanted!r} matched {len(hits)} apps; apps in the export: {names}")
    return hits[0]


def safe_relpath(name: str) -> PurePosixPath | None:
    """The part of a Src/ entry below Src/, or None if it would escape the output folder.

    .msapp entries use backslashes as separators; both are accepted.
    """
    m = SRC_ENTRY.match(name)
    if not m:
        return None
    rel = PurePosixPath(m.group(1).replace("\\", "/"))
    if rel.is_absolute() or any(p in ("", ".", "..") or ":" in p for p in rel.parts):
        return None
    if rel.parts[0].startswith(SKIP_PREFIXES):
        return None
    return rel


def _is_skipped(name: str) -> bool:
    m = SRC_ENTRY.match(name)
    return bool(m) and m.group(1).replace("\\", "/").split("/")[0].startswith(SKIP_PREFIXES)


def _to_text(raw: bytes) -> str:
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    return raw.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")


def read_src(source: str | Path, app: App | None = None) -> dict[str, str]:
    """Src/*.pa.yaml of one app as {relative path: text}. `app` from list_apps(); None for a bare .msapp."""
    path = Path(source)
    with _open_zip(path) as outer:
        if app is not None and app.entry is not None:
            info = outer.getinfo(app.entry)
            if info.file_size > 20 * MAX_ENTRY_BYTES:
                raise ExtractError(f"{app.entry}: {info.file_size} bytes; too large to be an app")
            inner = zipfile.ZipFile(io.BytesIO(outer.read(info)))
        else:
            inner = outer
        out: dict[str, str] = {}
        unsafe: list[str] = []
        with inner:
            for info in inner.infolist():
                if info.is_dir() or not SRC_ENTRY.match(info.filename):
                    continue
                if _is_skipped(info.filename):
                    continue
                rel = safe_relpath(info.filename)
                if rel is None:
                    unsafe.append(info.filename)
                    continue
                if info.file_size > MAX_ENTRY_BYTES:
                    raise ExtractError(f"{info.filename}: {info.file_size} bytes; too large to be a source file")
                try:
                    out[str(rel)] = _to_text(inner.read(info))
                except UnicodeDecodeError as exc:
                    raise ExtractError(f"{info.filename}: not UTF-8 text ({exc})") from exc
    if unsafe:
        raise ExtractError(f"refusing entries that would be written outside the output folder: {', '.join(unsafe)}")
    if not out:
        raise NoSourceError(
            f"{app.name if app else path.name}: no Src/*.pa.yaml in this app. It may have been saved "
            "before Studio added YAML source; open it in Studio, save it, and export it again")
    return dict(sorted(out.items()))


# --- splitting App properties -------------------------------------------------
def _normalize_fx(text: str) -> str:
    lines = [ln.rstrip() for ln in text.replace("\r\n", "\n").split("\n")]
    while lines and not lines[-1]:
        lines.pop()
    return "\n".join(lines) + "\n"


def split_app_properties(app_yaml: str, wanted: dict[str, str]) -> tuple[str, dict[str, str], list[str]]:
    """Move App properties out of App.pa.yaml.

    `wanted` maps property name -> .fx file name. Returns the new App.pa.yaml
    text (only the split properties' lines are removed, so the rest keeps
    Studio's formatting), {file name: formula without its "="}, and the names
    of the App properties that were left in place.
    """
    try:
        import yaml
    except ImportError as exc:  # pragma: no cover - environment problem
        raise ExtractError("splitting App properties needs PyYAML: python3 -m pip install pyyaml") from exc

    try:
        root = yaml.compose(app_yaml)
    except yaml.YAMLError as exc:
        raise ExtractError(f"App.pa.yaml is not valid YAML, so nothing was split: {exc}") from exc

    def get(node, key):
        if isinstance(node, yaml.MappingNode):
            for k, v in node.value:
                if isinstance(k, yaml.ScalarNode) and k.value == key:
                    return k, v
        return None, None

    _, app = get(root, "App")
    props_key, props = get(app, "Properties")
    if not isinstance(props, yaml.MappingNode):
        return app_yaml, {}, []

    lines = app_yaml.split("\n")
    drop: set[int] = set()
    files: dict[str, str] = {}
    kept: list[str] = []
    for k, v in props.value:
        name = k.value if isinstance(k, yaml.ScalarNode) else str(k.value)
        if name not in wanted or not isinstance(v, yaml.ScalarNode):
            kept.append(name)
            continue
        files[wanted[name]] = _normalize_fx(re.sub(r"^=", "", v.value))
        # A block scalar ends at column 0 of the line after it.
        last = v.end_mark.line - 1 if v.end_mark.column == 0 else v.end_mark.line
        drop.update(range(k.start_mark.line, last + 1))
    if not files:
        return app_yaml, {}, kept
    if not kept:
        drop.add(props_key.start_mark.line)  # an empty Properties: would be null
    new = "\n".join(ln for i, ln in enumerate(lines) if i not in drop)
    return new, files, kept


# --- writing ------------------------------------------------------------------
def write_app(src: dict[str, str], out: Path, force: bool = False,
              split: dict[str, str] | None = None) -> tuple[list[Path], list[str]]:
    """Write `src` (from read_src) into `out`. Returns the files written and the App properties not split."""
    if out.exists() and not out.is_dir():
        raise ExtractError(f"{out} exists and is not a folder")
    if out.is_dir() and any(out.iterdir()) and not force:
        raise ExtractError(f"{out} is not empty; choose a new folder, or pass --force to overwrite the files the export has")

    files = dict(src)
    kept: list[str] = []
    if split and "App.pa.yaml" in files:
        files["App.pa.yaml"], fx, kept = split_app_properties(files["App.pa.yaml"], split)
        for name in fx:
            if PurePosixPath(name).name != name or name in ("", ".", ".."):
                raise ExtractError(f"--split file name {name!r} must be a plain file name")
        files.update(fx)

    root = out.resolve()
    written = []
    for rel, text in files.items():
        dest = (root / rel).resolve()
        if root != dest and root not in dest.parents:  # belt and braces; safe_relpath already checked
            raise ExtractError(f"refusing to write outside {out}: {rel}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8", newline="\n")
        written.append(dest)
    return written, kept


# --- command line -------------------------------------------------------------
def parse_split(values: list[str], formulas: bool) -> dict[str, str]:
    split = {"Formulas": DEFAULT_FORMULAS_FILE} if formulas else {}
    for v in values:
        prop, sep, file = v.partition("=")
        if not sep or not prop.strip() or not file.strip():
            raise ExtractError(f"--split {v!r}: use PROPERTY=FILE, e.g. StartScreen=StartScreen.fx")
        split[prop.strip()] = file.strip()
    return split


def parse_args(argv: list[str]) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Extract a canvas app's Src/*.pa.yaml from a solution .zip or .msapp.")
    ap.add_argument("source", metavar="SOURCE", help="solution .zip or app .msapp")
    ap.add_argument("--list", action="store_true", help="list the apps in SOURCE and stop")
    ap.add_argument("--out", metavar="DIR", help="folder to write the app's source into (new or empty)")
    ap.add_argument("--app", metavar="NAME", help="app to extract from a solution with several")
    ap.add_argument("--split-formulas", action="store_true", help=f'move App Formulas into "{DEFAULT_FORMULAS_FILE}"')
    ap.add_argument("--split", action="append", default=[], metavar="PROPERTY=FILE",
                    help="move another App property into its own .fx file (repeatable)")
    ap.add_argument("--force", action="store_true", help="write into a non-empty folder, overwriting the export's files")
    return ap.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    try:
        apps = list_apps(args.source)
        if args.list:
            for a in apps:
                print(f"{a.name}\t{a.display_name}\t{a.version}")
            return 0
        if not args.out:
            print("--out DIR is required (or use --list)", file=sys.stderr)
            return 2
        split = parse_split(args.split, args.split_formulas)
        app = select_app(apps, args.app)
        src = read_src(args.source, app)
        out = Path(args.out).expanduser()
        written, kept = write_app(src, out, force=args.force, split=split)
    except ExtractError as exc:
        print(f"extract_msapp: {exc}", file=sys.stderr)
        return 2
    print(f"{app.display_name} ({app.name}): wrote {len(written)} file(s) to {out}")
    if split and kept:
        print(f"App properties left in App.pa.yaml: {', '.join(kept)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
