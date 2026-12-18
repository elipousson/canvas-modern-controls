#!/usr/bin/env python3
"""Report and upgrade the control versions a canvas app's YAML uses.

Usage:
    python3 -I control_versions.py PATH ...
    python3 -I control_versions.py --upgrade NAME[,NAME...]|all [--to VERSION] [--write] PATH ...

PATH is a .pa.yaml / .yml file or a folder searched recursively. All PATHs
together are treated as one app. (To report on an .msapp or solution .zip, use
check_canvas_yaml.py --versions, which reads exports.)

With no --upgrade, prints each control type, the versions the app uses and the
newest version in references/control-versions.json.

--upgrade rewrites `Control: NAME@old` to the newest known version (or --to) in
every file at once, so the app never mixes versions. It refuses when the list
says the move renames properties (update those in Studio instead) and warns
when the move hasn't been checked in Studio. Without --write it only prints
what it would change.

This edits text, not the app. For files synced from Studio, update the control
in Studio first (it updates every instance and migrates properties), sync, and
use this only for YAML that isn't in an app yet or to catch files up.

Exit status: 0 done (or nothing to do), 1 refused, 2 usage or I/O error.
Standard library only.
"""
from __future__ import annotations

import argparse
import functools
import json
import os
import re
import sys
import tempfile
from collections import Counter
from pathlib import Path
from typing import Iterable, NamedTuple

HERE = Path(__file__).resolve().parent
VERSIONS_PATH = HERE.parent / "references" / "control-versions.json"

# `Control: Name@1.2.3`, optionally quoted, as Studio writes it (one per line).
CONTROL_LINE = re.compile(
    r"""^(?P<pre>\s*(?:-\s+)?Control:\s*["']?)(?P<name>[A-Za-z][\w/]*)@(?P<version>\d+(?:\.\d+)*)(?P<post>["']?\s*(?:\#.*)?)$"""
)
SAME, UNCHECKED, RENAMES = "same", "unchecked", "renames"


class Use(NamedTuple):
    path: Path
    line: int  # 1-based
    name: str
    version: str


class Known(NamedTuple):
    latest: str
    seen: str
    source: str
    older: dict[str, str]

    def describe(self) -> str:
        return f"{self.source}, {self.seen}" if self.seen else self.source


def vkey(version: str) -> tuple[int, ...]:
    return tuple(int(p) for p in version.split("."))


@functools.cache
def load_known(path: Path = VERSIONS_PATH) -> dict[str, Known]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return {
        name: Known(e["latest"], e.get("seen", ""), e.get("source", ""), dict(e.get("older", {})))
        for name, e in data["controls"].items()
    }


def scan_text(path: Path, text: str) -> list[Use]:
    out = []
    for n, raw in enumerate(text.split("\n"), 1):
        m = CONTROL_LINE.match(raw.rstrip("\r"))
        if m:
            out.append(Use(path, n, m["name"], m["version"]))
    return out


def scan_files(files: Iterable[Path]) -> tuple[list[Use], list[str]]:
    uses: list[Use] = []
    errors: list[str] = []
    for f in files:
        try:
            uses += scan_text(f, f.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError) as exc:
            errors.append(f"{f}: cannot read: {exc}")
    return uses, errors


def versions_in_use(uses: Iterable[Use]) -> dict[str, Counter]:
    by_name: dict[str, Counter] = {}
    for u in uses:
        by_name.setdefault(u.name, Counter())[u.version] += 1
    return by_name


def app_version(counts: Counter) -> str:
    """The version an app is on: the most used one; on a tie, the older (Studio binds the older template)."""
    return min(counts, key=lambda v: (-counts[v], vkey(v)))


def status(name: str, used: str, known: dict[str, Known]) -> str:
    k = known.get(name)
    if k is None:
        return "not in the list"
    if vkey(used) == vkey(k.latest):
        return "newest known"
    if vkey(used) > vkey(k.latest):
        return f"newer than the list ({k.latest}); add it to control-versions.json"
    return f"{k.latest} available ({k.describe()}; move is {k.older.get(used, UNCHECKED)})"


def table(uses: list[Use], known: dict[str, Known] | None = None) -> list[str]:
    known = load_known() if known is None else known
    rows = []
    for name, counts in sorted(versions_in_use(uses).items()):
        mixed = "  MIXED VERSIONS" if len(counts) > 1 else ""
        for v in sorted(counts, key=vkey):
            rows.append(f"  {name}@{v} x{counts[v]}: {status(name, v, known)}{mixed}")
    return rows


# --- upgrade ----------------------------------------------------------------
class Plan(NamedTuple):
    edits: dict[Path, str]          # file -> new text
    changes: list[str]              # human-readable lines
    warnings: list[str]
    refusals: list[str]


def plan_upgrade(files: list[Path], names: set[str] | None, to: str | None,
                 known: dict[str, Known] | None = None) -> Plan:
    """Work out every edit first, so nothing is written if any part is refused."""
    known = load_known() if known is None else known
    uses, errors = scan_files(files)
    refusals = list(errors)
    warnings: list[str] = []
    in_use = versions_in_use(uses)
    targets: dict[str, str] = {}
    for name in sorted(in_use if names is None else names):
        if name not in in_use:
            warnings.append(f"{name}: not used in these files")
            continue
        k = known.get(name)
        target = to or (k.latest if k else None)
        if target is None:
            refusals.append(f"{name}: not in control-versions.json; pass --to VERSION")
            continue
        for v in in_use[name]:
            if vkey(v) > vkey(target):
                refusals.append(f"{name}@{v} is newer than {target}; not downgrading")
            elif vkey(v) < vkey(target):
                move = k.older.get(v, UNCHECKED) if k and vkey(target) == vkey(k.latest) else UNCHECKED
                if move == RENAMES:
                    refusals.append(f"{name}@{v} -> {target} renames properties; update it in Studio "
                                    "(references/updates-2026.md)")
                elif move != SAME:
                    warnings.append(f"{name}@{v} -> {target} hasn't been checked in Studio; "
                                    "paste one screen and check it before relying on it")
        if all(vkey(v) == vkey(target) for v in in_use[name]):
            continue
        targets[name] = target

    edits: dict[Path, str] = {}
    changes: list[str] = []
    if not refusals:
        for f in sorted({u.path for u in uses if u.name in targets}):
            lines = f.read_text(encoding="utf-8").split("\n")
            n_changed = Counter()
            for i, raw in enumerate(lines):
                m = CONTROL_LINE.match(raw.rstrip("\r"))
                if m and m["name"] in targets and m["version"] != targets[m["name"]]:
                    cr = "\r" if raw.endswith("\r") else ""
                    lines[i] = f"{m['pre']}{m['name']}@{targets[m['name']]}{m['post']}{cr}"
                    n_changed[f"{m['name']}@{m['version']} -> {targets[m['name']]}"] += 1
            if n_changed:
                edits[f] = "\n".join(lines)
                changes += [f"{f}: {k} (x{n})" for k, n in sorted(n_changed.items())]
    return Plan(edits, changes, warnings, refusals)


def write_atomic(path: Path, text: str) -> None:
    mode = path.stat().st_mode & 0o7777
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        os.chmod(tmp, mode)
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


# --- command line -------------------------------------------------------------
def collect(paths: Iterable[str]) -> tuple[list[Path], list[str]]:
    files: set[Path] = set()
    errors: list[str] = []
    for raw in paths:
        p = Path(raw)
        if p.is_file() and p.suffix.lower() in (".msapp", ".zip"):
            errors.append(f"{raw}: exports are read-only here; use check_canvas_yaml.py --versions, "
                          "or extract_msapp.py first")
        elif p.is_dir():
            files.update(p.rglob("*.yml"))
            files.update(p.rglob("*.pa.yaml"))
        elif p.is_file():
            files.add(p)
        else:
            errors.append(f"{raw}: no such file or directory")
    return sorted(files), errors


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Report or upgrade control versions in canvas YAML.")
    ap.add_argument("paths", nargs="+", metavar="PATH", help="file or folder (searched recursively); all together are one app")
    ap.add_argument("--upgrade", metavar="NAMES", help="comma-separated control types (ModernText,ModernTextInput) or 'all'")
    ap.add_argument("--to", metavar="VERSION", help="target version (default: newest in control-versions.json); needs one control type")
    ap.add_argument("--write", action="store_true", help="write the changes (default: print them only)")
    args = ap.parse_args(argv)

    files, errors = collect(args.paths)
    for err in errors:
        print(err, file=sys.stderr)
    if errors:
        return 2
    if not files:
        print("no .yml or .pa.yaml files found", file=sys.stderr)
        return 2

    if not args.upgrade:
        uses, errs = scan_files(files)
        for err in errs:
            print(err, file=sys.stderr)
        print(f"{len(files)} file(s), {len(uses)} control(s)")
        print("\n".join(table(uses)))
        return 2 if errs else 0

    names = None if args.upgrade.strip() == "all" else {n.strip() for n in args.upgrade.split(",") if n.strip()}
    if args.to and (names is None or len(names) != 1):
        print("--to needs exactly one control type in --upgrade", file=sys.stderr)
        return 2
    plan = plan_upgrade(files, names, args.to)
    for w in plan.warnings:
        print(f"warning: {w}")
    if plan.refusals:
        for r in plan.refusals:
            print(f"refused: {r}")
        print("nothing written")
        return 1
    if not plan.changes:
        print("nothing to upgrade")
        return 0
    print("\n".join(plan.changes))
    if not args.write:
        print("dry run: pass --write to apply")
        return 0
    for path, text in plan.edits.items():
        write_atomic(path, text)
    print(f"wrote {len(plan.edits)} file(s). If these files are synced from Studio, this didn't "
          "change the app: update the control in Studio too, then sync.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
