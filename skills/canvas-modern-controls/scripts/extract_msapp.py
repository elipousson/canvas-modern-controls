#!/usr/bin/env python3
"""Extract a canvas app's source from an export: YAML, Studio's files, a data catalog.

Usage:
    python3 -I extract_msapp.py SOURCE --list
    python3 -I extract_msapp.py SOURCE --out DIR [--app NAME] [--split-formulas]
                                [--split PROPERTY=FILE ...] [--flows]
                                [--no-catalog] [--no-studio-files]
                                [--summary PATH | --no-summary]
                                [--apply [--yes] [--include-format]] [--diff]
                                [--all-changes] [--force]

SOURCE is a solution .zip (Solutions > Export) or an app's .msapp (File > Save
as > This computer, or the CanvasApps/ folder of an unpacked solution). An
.msapp is a zip file, so no Microsoft tooling is needed.

--list prints the apps in SOURCE (logical name, display name, version).
--app picks one app from a solution with several (logical name, display name,
or part of the logical name). A solution with one app needs no --app.

--out DIR that is new or empty gets everything below. A DIR that already has
files is synced instead: each screen, component and .fx file is compared with
the export's (export_sync.py) and a dry run is printed; --apply writes the new
and changed files, asking for each (--yes: don't ask; --include-format: also
the files that differ only in formatting), and stops when DIR has uncommitted
git changes. --force writes every file without asking, even over uncommitted
changes. Nothing is deleted, a screen goes to the file that already defines it,
and comment lines at the top of a file are kept. Settings come from
DIR/export-settings.yaml (see export_sync.py).

  *.pa.yaml, Components/   the app's Src/ files: App.pa.yaml, one file per
                           screen, one per component. Line endings become LF,
                           a byte order mark and Studio's warning comment are
                           dropped; nothing else changes. Studio's editor
                           state and its empty Screen1 and Component1 are left
                           out.
  export-settings.yaml     on the first extraction: the app and --split
                           options used, so a later run needs neither.
  References/, Properties.json, Header.json
                           Studio's own files, copied unchanged, one file
                           each as Studio keeps them (--no-studio-files: skip).
  export-catalog.json      what formulas can name, digested from
                           References/DataSources.json (--no-catalog: skip):
                           each table with its columns (the name formulas use,
                           internal name, type, read-only), Dataverse choices,
                           each flow and connector added to the app with its
                           inputs in call order, what it returns, and a `call`
                           line such as UploadProjectFile.Run(ProjectID,
                           EstimateID, {file: ...}) (required inputs
                           positional, optional ones in a last record); from a
                           solution, the environment variables (no secret
                           values) and the variable each table is bound to.
  flows/                   with --flows (a solution .zip only): every cloud
                           flow as flows/<name>.json, unchanged apart from
                           indentation, and flows/index.json with each flow's
                           state, trigger, inputs, returned fields, actions,
                           connections, whether it is added to the app, and
                           which files call <flow>.Run(.
  export-summary.md        unless --no-summary or --summary PATH: the export
                           file and its modified time, the solution version,
                           when the app was last saved in Studio, when and by
                           which version of this script it was extracted, the
                           screen size, a map of the files, and warnings (a
                           flow called but not added to the app, errors Studio
                           saved with the app).

--summary PATH writes the summary somewhere other than DIR, for a project that
keeps no Markdown in its app folder: PATH is a .md file, or an existing folder
to put export-summary.md in. Like --out, an existing file there is replaced
only with --force. The summary then says where DIR is, relative to itself.

--split-formulas moves App.Properties.Formulas out of App.pa.yaml into
"App Formulas.fx" (the formula without its leading "="). --split PROPERTY=FILE
does the same for another App property, e.g. --split StartScreen=StartScreen.fx;
repeat it for several. Split properties are removed from App.pa.yaml so the
formula lives in one place. The checker does not read .fx files, so leave the
split off when the goal is only an audit. Splitting needs PyYAML.

Exit status: 0 done (a dry run too), 1 uncommitted changes stopped --apply,
2 usage or I/O error.

Also importable: list_apps(), read_src() and safe_relpath() are used by
check_canvas_yaml.py to check an export without writing it anywhere;
read_data_sources(), read_environment_variables(), read_solution_flows(),
read_studio_files() and read_solution_manifest() return the data above.
"""
from __future__ import annotations

__version__ = "0.1.0"

import argparse
import io
import json
import os
import re
import sys
import zipfile
import zlib
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Iterable, Iterator, NamedTuple
from xml.etree import ElementTree

# Studio's editor state; not app source.
SKIP_PREFIXES = ("_EditorState",)
# A .pa.yaml file larger than this is not a real source file (guards against a zip bomb).
MAX_ENTRY_BYTES = 50 * 1024 * 1024
# A solution's customizations.xml and an app's .msapp can legitimately be larger.
MAX_XML_BYTES = 4 * MAX_ENTRY_BYTES
MAX_APP_BYTES = 20 * MAX_ENTRY_BYTES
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


def _read_entry(zf: zipfile.ZipFile, entry: str | zipfile.ZipInfo, limit: int = MAX_ENTRY_BYTES) -> bytes:
    """An entry's bytes. Oversized or corrupt entries (a truncated download, a bad
    CRC) raise ExtractError rather than a zipfile traceback."""
    info = entry if isinstance(entry, zipfile.ZipInfo) else zf.getinfo(entry)
    if info.file_size > limit:
        raise ExtractError(f"{info.filename}: {info.file_size} bytes; too large to read")
    try:
        return zf.read(info)
    except (zipfile.BadZipFile, zlib.error, EOFError, OSError) as exc:
        raise ExtractError(f"{info.filename}: can't be read; the export may be damaged ({exc})") from exc


def _is_msapp(zf: zipfile.ZipFile) -> bool:
    return any(n.replace("\\", "/").startswith("Src/") for n in zf.namelist())


class Export:
    """An export opened once for a whole run.

    The solution .zip or .msapp stays open, and each app's inner .msapp,
    customizations.xml and the app's JSON files are read at most once. Use it as
    a context manager. Every public read_* function also takes a plain path and
    then opens (and closes) an Export of its own.
    """

    def __init__(self, source: str | Path) -> None:
        self.path = Path(source)
        if self.path.is_dir():
            raise ExtractError(f"{self.path} is a folder; it is already unpacked (point the checker at it directly)")
        if not self.path.is_file():
            raise ExtractError(f"{self.path}: no such file")
        self.zip = _open_zip(self.path)
        self.names = self.zip.namelist()
        self.name_set = set(self.names)
        self._apps: dict[str, zipfile.ZipFile] = {}
        self._json: dict[tuple[str | None, str], object] = {}
        self._customizations: ElementTree.Element | str | None = None
        self._customizations_read = False

    def __enter__(self) -> "Export":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def close(self) -> None:
        for inner in self._apps.values():
            inner.close()
        self._apps.clear()
        self.zip.close()

    @property
    def is_solution(self) -> bool:
        return "customizations.xml" in self.name_set

    def app_zip(self, app: App | None) -> zipfile.ZipFile:
        """The app's .msapp as an open zip: the export itself, or its entry in a solution."""
        if app is None or app.entry is None:
            return self.zip
        if app.entry not in self._apps:
            data = _read_entry(self.zip, app.entry, MAX_APP_BYTES)
            try:
                self._apps[app.entry] = zipfile.ZipFile(io.BytesIO(data))
            except zipfile.BadZipFile as exc:
                raise ExtractError(f"{app.entry}: not a valid .msapp; the export may be damaged ({exc})") from exc
        return self._apps[app.entry]

    def app_json(self, app: App | None, name: str):
        """A JSON file of the app's .msapp, parsed once; None if absent. Bad JSON raises ValueError."""
        key = (app.entry if app else None, name.replace("\\", "/").lower())
        if key not in self._json:
            self._json[key] = _read_json(self.app_zip(app), name)
        return self._json[key]

    def customizations(self) -> ElementTree.Element | None:
        """The solution's customizations.xml, parsed once; None for an .msapp."""
        if not self._customizations_read:
            self._customizations_read = True
            if self.is_solution:
                try:
                    self._customizations = ElementTree.fromstring(
                        _read_entry(self.zip, "customizations.xml", MAX_XML_BYTES))
                except ElementTree.ParseError as exc:
                    self._customizations = f"customizations.xml: {exc}"
        if isinstance(self._customizations, str):
            raise ExtractError(self._customizations)
        return self._customizations


@contextmanager
def _as_export(source: str | Path | Export) -> Iterator[Export]:
    """`source` itself if it is already an open Export; otherwise one opened for this call."""
    if isinstance(source, Export):
        yield source
    else:
        with Export(source) as export:
            yield export


def _solution_info(export: Export) -> dict[str, tuple[str, str]]:
    """Map logical name -> (display name, version) from customizations.xml, if present."""
    try:
        root = export.customizations()
    except ExtractError:
        return {}
    if root is None:
        return {}
    info = {}
    for app in root.iter("CanvasApp"):
        name = (app.findtext("Name") or "").strip()
        if name:
            info[name] = ((app.findtext("DisplayName") or name).strip(), (app.findtext("AppVersion") or "").strip())
    return info


def list_apps(source: str | Path | Export) -> list[App]:
    """The canvas apps in a solution .zip, or the one app in an .msapp."""
    with _as_export(source) as export:
        path = export.path
        msapps = [n for n in export.names if n.lower().endswith(".msapp")]
        if not msapps:
            if _is_msapp(export.zip):
                return [App(path.stem, path.stem, "", None)]
            raise ExtractError(f"{path}: no canvas apps (.msapp) in this file")
        info = _solution_info(export)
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


def _read_json(zf: zipfile.ZipFile, name: str):
    """A JSON entry, matching / or \\ separators; None if absent."""
    want = name.replace("\\", "/").lower()
    for info in zf.infolist():
        if info.filename.replace("\\", "/").lower() == want:
            return json.loads(_read_entry(zf, info).decode("utf-8-sig"))
    return None


def read_src(source: str | Path | Export, app: App | None = None) -> dict[str, str]:
    """Src/*.pa.yaml of one app as {relative path: text}. `app` from list_apps(); None for a bare .msapp."""
    out: dict[str, str] = {}
    unsafe: list[str] = []
    with _as_export(source) as export:
        path = export.path
        inner = export.app_zip(app)
        for info in inner.infolist():
            if info.is_dir() or not SRC_ENTRY.match(info.filename) or _is_skipped(info.filename):
                continue
            rel = safe_relpath(info.filename)
            if rel is None:
                unsafe.append(info.filename)
                continue
            try:
                out[str(rel)] = _to_text(_read_entry(inner, info))
            except UnicodeDecodeError as exc:
                raise ExtractError(f"{info.filename}: not UTF-8 text ({exc})") from exc
    if unsafe:
        raise ExtractError(f"refusing entries that would be written outside the output folder: {', '.join(unsafe)}")
    if not out:
        raise NoSourceError(
            f"{app.name if app else path.name}: no Src/*.pa.yaml in this app. It may have been saved "
            "before Studio added YAML source; open it in Studio, save it, and export it again")
    return dict(sorted(out.items()))


# --- data sources (References/DataSources.json) -------------------------------
WADL_NS = "{http://wadl.dev.java.net/2009/02}"
SIENA_NS = "{http://schemas.microsoft.com/MicrosoftProjectSiena/WADL/2014/11}"
FLOW_API = "shared_logicflows"
# Environment variable types (environmentvariabledefinition.xml <type>).
ENV_VAR_TYPES = {
    "100000000": "String", "100000001": "Number", "100000002": "Boolean",
    "100000003": "JSON", "100000004": "Data source", "100000005": "Secret",
}
CATALOG_FILE = "export-catalog.json"
SUMMARY_FILE = "export-summary.md"
FLOWS_DIR = "flows"
REFERENCES_DIR = "References"
# Top-level .msapp files copied unchanged next to the source.
STUDIO_TOP_FILES = ("Properties.json", "Header.json")


def _api_name(api_id: str | None) -> str:
    return (api_id or "").rstrip("/").split("/")[-1]


def _sharepoint_like_table(ds: dict) -> dict:
    """A connector table (SharePoint, SQL, Excel, ...): columns from the connector's schema."""
    mapping = ds.get("ConnectedDataSourceInfoNameMapping") or {}
    schema_props: dict = {}
    for raw in (ds.get("DataEntityMetadataJson") or {}).values():
        try:
            meta = json.loads(raw) if isinstance(raw, str) else raw
            schema_props = meta["schema"]["items"]["properties"]
        except (ValueError, KeyError, TypeError):
            pass
    columns = []
    for internal in dict.fromkeys([*mapping, *schema_props]):
        prop = schema_props.get(internal, {})
        col = {"name": mapping.get(internal, prop.get("title", internal)), "internal": internal}
        if "type" in prop:
            col["type"] = prop["type"]
        if "format" in prop:
            col["format"] = prop["format"]
        if prop.get("x-ms-permission") == "read-only":
            col["read_only"] = True
        columns.append(col)
    table = {"name": ds["Name"], "connector": _api_name(ds.get("ApiId")),
             "dataset": ds.get("DatasetName"), "table": ds.get("TableName"),
             "writable": ds.get("IsWritable"), "columns": columns}
    return {k: v for k, v in table.items() if v is not None}


def _label(node) -> str | None:
    try:
        return node["UserLocalizedLabel"]["Label"]
    except (KeyError, TypeError):
        return None


def _dataverse_table(ds: dict) -> dict:
    mapping = ds.get("NativeCDSDataSourceInfoNameMapping") or {}
    attrs = []
    try:
        td = ds["TableDefinition"]
        td = json.loads(td) if isinstance(td, str) else td
        em = td["EntityMetadata"]
        em = json.loads(em) if isinstance(em, str) else em
        attrs = em.get("Attributes", [])
    except (ValueError, KeyError, TypeError):
        pass
    columns = []
    for a in attrs:
        logical = a.get("LogicalName")
        name = mapping.get(logical) or _label(a.get("DisplayName"))
        if not logical or not name:
            continue  # virtual columns with no name formulas can use
        col = {"name": name, "internal": logical, "type": a.get("AttributeType")}
        level = (a.get("RequiredLevel") or {}).get("Value")
        if level in ("ApplicationRequired", "SystemRequired"):
            col["required"] = True
        if a.get("IsValidForCreate") is False and a.get("IsValidForUpdate") is False:
            col["read_only"] = True
        if a.get("IsPrimaryName"):
            col["primary_name"] = True
        columns.append(col)
    table = {"name": ds["Name"], "connector": "dataverse", "table": ds.get("LogicalName"),
             "entity_set": ds.get("EntitySetName"), "writable": ds.get("IsWritable"),
             "columns": sorted(columns, key=lambda c: c["name"].lower())}
    return {k: v for k, v in table.items() if v is not None}


def _choice(ds: dict) -> dict:
    return {"name": ds.get("DisplayName", ds["Name"]), "table": ds.get("RelatedEntityName"),
            "column": ds.get("RelatedColumnInvariantName"),
            "options": list((ds.get("OptionSetInfoNameMapping") or {}).values())}


def _wadl_types(root) -> dict[str, dict]:
    """jsonTypes objects in a WADL: {type name: {property: type or nested type name}}."""
    types: dict[str, dict] = {}
    for jt in root.iter(f"{SIENA_NS}jsonTypes"):
        for obj in jt:
            if obj.tag == f"{SIENA_NS}object":
                types[obj.get("name")] = {p.get("name"): p.get("type") or p.get("typeRef")
                                          for p in obj if p.tag == f"{SIENA_NS}property"}
            elif obj.get("name"):
                types[obj.get("name")] = obj.tag.replace(SIENA_NS, "")
    return types


def _wadl_shape(type_name: str | None, types: dict, depth: int = 0):
    """A readable shape for a WADL type: "string", or {field: shape} for a record."""
    if not type_name:
        return None
    local = type_name.split(":")[-1]
    found = types.get(local)
    if isinstance(found, dict) and depth < 4:
        return {k: _wadl_shape(v, types, depth + 1) for k, v in found.items()}
    if isinstance(found, str):
        return found
    return local


def _service(ds: dict) -> dict:
    """A flow or connector: its operations, with inputs in call order and the response fields."""
    out = {"name": ds["Name"], "connector": _api_name(ds.get("ApiId"))}
    xml = (ds.get("WadlMetadata") or {}).get("WadlXml")
    if not xml:
        return out
    try:
        root = ElementTree.fromstring(xml)
    except ElementTree.ParseError:
        return out
    types = _wadl_types(root)
    ops = []
    for method in root.iter(f"{WADL_NS}method"):
        inputs = []
        for rep in method.iter(f"{WADL_NS}representation"):
            if rep.get("element"):
                continue  # a response
            for p in rep.iter(f"{WADL_NS}param"):
                doc = p.find(f"{WADL_NS}doc")
                item = {"name": p.get("name"), "type": _wadl_shape(p.get("type"), types),
                        "required": p.get("required") == "true"}
                if doc is not None and doc.get("title"):
                    item["title"] = doc.get("title")
                inputs.append(item)
        request = method.find(f"{WADL_NS}request")
        for p in (request.findall(f"{WADL_NS}param") if request is not None else []):
            if p.get("style") == "query" and not p.get("fixed"):  # a connector's query options
                inputs.append({"name": p.get("name"), "type": _wadl_shape(p.get("type"), types),
                               "required": p.get("required") == "true"})
        returns = None
        for resp in method.iter(f"{WADL_NS}response"):
            for rep in resp.iter(f"{WADL_NS}representation"):
                if rep.get("element"):
                    returns = _wadl_shape(rep.get("element"), types)
        op = {"operation": method.get("id"), "inputs": inputs}
        if returns:
            op["returns"] = returns
        op["call"] = _call(ds["Name"], method.get("id"), inputs)
        ops.append(op)
    if out["connector"] == FLOW_API and len(ops) == 1:
        out.update({k: v for k, v in ops[0].items() if k != "operation"})
        if ds.get("WorkflowEntityId"):
            out["workflow_id"] = ds["WorkflowEntityId"]
    else:
        out["operations"] = ops
    return out


def _call(source: str, op: str | None, inputs: list[dict]) -> str:
    """How a formula calls the operation: required inputs in order, optional ones in a last record."""
    name = source if re.fullmatch(r"[A-Za-z_]\w*", source) else "'" + source.replace("'", "''") + "'"
    req = [i.get("title") or i["name"] for i in inputs if i["required"]]
    opt = [i["name"] for i in inputs if not i["required"]]
    args = list(req) + (["{" + ", ".join(f"{o}: ..." for o in opt) + "}"] if opt else [])
    return f"{name}.{op or 'Run'}({', '.join(args)})"


def read_data_sources(source: str | Path | Export, app: App | None = None) -> dict:
    """What the app's formulas can name: tables and their columns, choices, flows and connectors.

    Read from the .msapp's References/DataSources.json; sample data Studio adds
    for new controls is left out. Missing or unreadable metadata gives empty lists.
    """
    with _as_export(source) as export:
        try:
            raw = export.app_json(app, "References/DataSources.json") or {}
        except ValueError:
            raw = {}
    tables, choices, flows, connectors = [], [], [], []
    entries = raw.get("DataSources") if isinstance(raw, dict) else None
    for ds in entries if isinstance(entries, list) else []:
        if not isinstance(ds, dict):
            continue
        kind = ds.get("Type")
        try:
            if ds.get("IsSampleData") or kind in ("StaticDataSourceInfo", "ViewInfo"):
                continue
            if kind == "ConnectedDataSourceInfo":
                tables.append(_sharepoint_like_table(ds))
            elif kind == "NativeCDSDataSourceInfo":
                tables.append(_dataverse_table(ds))
            elif kind == "OptionSetInfo":
                choices.append(_choice(ds))
            elif kind == "ServiceInfo":
                svc = _service(ds)
                (flows if svc["connector"] == FLOW_API else connectors).append(svc)
        except (KeyError, TypeError, AttributeError):
            continue  # an entry in a shape this script doesn't know; skip it rather than fail
    out = {"tables": sorted(tables, key=lambda t: t["name"].lower())}
    if choices:
        out["choices"] = sorted(choices, key=lambda c: c["name"].lower())
    out["flows"] = sorted(flows, key=lambda f: f["name"].lower())
    if connectors:
        out["connectors"] = sorted(connectors, key=lambda c: c["name"].lower())
    return out


# --- solution: environment variables and flows ---------------------------------
def read_environment_variables(source: str | Path | Export) -> list[dict]:
    """Environment variable definitions in a solution (values left out for secrets)."""
    out = []
    with _as_export(source) as export:
        if not export.is_solution:
            return out
        zf, names = export.zip, export.name_set
        for name in export.names:
            parts = name.split("/")
            if len(parts) != 3 or parts[0].lower() != "environmentvariabledefinitions" \
                    or parts[2].lower() != "environmentvariabledefinition.xml":
                continue
            try:
                root = ElementTree.fromstring(_read_entry(zf, name))
            except ElementTree.ParseError:
                continue
            type_code = (root.findtext("type") or "").strip()
            var = {
                "schema_name": root.get("schemaname") or parts[1],
                "display_name": (root.find("displayname").get("default")
                                 if root.find("displayname") is not None else None),
                "type": ENV_VAR_TYPES.get(type_code, type_code or None),
                "connector": _api_name(root.findtext("apiid")) or None,
                "parameter": root.findtext("parameterkey"),
                "parent": root.findtext("parentdefinitionid/schemaname"),
            }
            secret = (root.findtext("secretstore") or "0").strip() == "1" or type_code == "100000005"
            values = f"{parts[0]}/{parts[1]}/environmentvariablevalues.json"
            if not secret and values in names:
                try:
                    v = json.loads(_read_entry(zf, values).decode("utf-8-sig"))
                    var["value"] = v["environmentvariablevalues"]["environmentvariablevalue"]["value"]
                except (ValueError, KeyError, TypeError):
                    pass
            out.append({k: v for k, v in var.items() if v is not None})
    return sorted(out, key=lambda v: (v.get("display_name") or v["schema_name"]).lower())


def _dict(x) -> dict:
    return x if isinstance(x, dict) else {}


def _flow_actions(actions, prefix: str = "") -> list[dict]:
    """Every action in a flow definition, nested ones (in scopes, conditions, loops) included."""
    out = []
    for name, act in _dict(actions).items():
        act = _dict(act)
        item = {"name": prefix + name, "type": act.get("type")}
        host = _dict(_dict(act.get("inputs")).get("host"))
        if host.get("operationId"):
            item["operation"] = f"{_api_name(host.get('apiId') or host.get('connectionName'))}/{host['operationId']}"
        out.append(item)
        out += _flow_actions(act.get("actions"), f"{prefix}{name} > ")
        out += _flow_actions(_dict(act.get("else")).get("actions"), f"{prefix}{name} > else > ")
        for case, body in _dict(act.get("cases")).items():
            out += _flow_actions(_dict(body).get("actions"), f"{prefix}{name} > {case} > ")
        out += _flow_actions(_dict(act.get("default")).get("actions"), f"{prefix}{name} > default > ")
    return out


def _flow_response(actions):
    """The fields a flow returns to Power Apps (its Response action's body schema)."""
    for act in _dict(actions).values():
        act = _dict(act)
        if act.get("type") == "Response":
            props = _dict(_dict(_dict(act.get("inputs")).get("schema")).get("properties"))
            return {k: _dict(v).get("type") for k, v in props.items()} or None
        branches = [act.get("actions"), _dict(act.get("else")).get("actions"),
                     _dict(act.get("default")).get("actions"),
                     *(_dict(c).get("actions") for c in _dict(act.get("cases")).values())]
        for branch in branches:
            nested = _flow_response(branch)
            if nested:
                return nested
    return None


def read_solution_flows(source: str | Path | Export) -> list[dict]:
    """Cloud flows in a solution: {name, id, state, file text, summary}."""
    flows = []
    with _as_export(source) as export:
        root = export.customizations()
        if root is None:
            raise ExtractError(f"{export.path.name}: flows are only in a solution .zip, not in an .msapp")
        zf, names = export.zip, export.name_set
        for wf in root.iter("Workflow"):
            json_file = (wf.findtext("JsonFileName") or "").lstrip("/")
            if json_file not in names:
                continue  # classic workflows and business rules have no JSON definition
            try:
                doc = json.loads(_read_entry(zf, json_file).decode("utf-8-sig"))
            except ValueError as exc:
                raise ExtractError(f"{json_file}: not valid JSON ({exc})") from exc
            if not isinstance(doc, dict):
                raise ExtractError(f"{json_file}: not a flow definition (expected a JSON object)")
            props = _dict(doc.get("properties"))
            dfn = _dict(props.get("definition"))
            trig_name, trig = next(iter(_dict(dfn.get("triggers")).items()), (None, {}))
            trig = _dict(trig)
            schema = _dict(_dict(trig.get("inputs")).get("schema"))
            required = set(r for r in schema.get("required") or [] if isinstance(r, str))
            inputs = [{"name": k, "title": _dict(v).get("title"), "type": _dict(v).get("type"),
                       "required": k in required}
                      for k, v in _dict(schema.get("properties")).items()]
            workflow_id = (wf.get("WorkflowId") or "").strip("{}").lower()
            summary = {
                # Power Automate always names a flow; fall back for a hand-edited file
                "name": wf.get("Name") or workflow_id or PurePosixPath(json_file).stem,
                "workflow_id": workflow_id,
                "state": "on" if (wf.findtext("StateCode") or "").strip() == "1" else "off",
                "trigger": trig_name,
                "trigger_type": trig.get("type"),
                "trigger_kind": trig.get("kind"),
                "inputs": inputs,
                "returns": _flow_response(dfn.get("actions")),
                "actions": _flow_actions(dfn.get("actions")),
                "connections": sorted(_dict(props.get("connectionReferences")).keys()),
            }
            flows.append({"summary": {k: v for k, v in summary.items() if v not in (None, [])},
                          "json": json.dumps(doc, indent=2, ensure_ascii=False) + "\n"})
    return sorted(flows, key=lambda f: f["summary"]["name"].lower())


def _safe_file_name(name: str) -> str:
    cleaned = re.sub(r"[^\w.-]+", "_", name).strip("._")
    return cleaned or "flow"


# Power Fx names that are never a flow.
BUILT_IN_NAMES = frozenset({"Self", "Parent", "ThisItem", "ThisRecord", "App", "Host"})
RUN_CALL = re.compile(r"(?:'((?:[^']|'')+)'|(?<![\w.'])([A-Za-z_]\w*))\.Run\(")


# A string ("" escapes a quote; may span lines), a quoted name ('' escapes;
# one line), or a comment. Strings and names are matched so a // inside one,
# such as "https://...", isn't taken for a comment.
_FX_TOKEN = re.compile(r'"(?:[^"]|"")*"|\'(?:[^\'\n]|\'\')*\'|//[^\n]*|/\*[\s\S]*?\*/')


def code_only(text: str) -> str:
    """Text with Power Fx comments removed and string contents emptied ("").

    Quoted names ('My Flow') are kept and the line count is unchanged, so a
    `.Run(` left over is a real call, not one inside a comment or a string.
    """
    def keep(m: re.Match) -> str:
        tok = m.group(0)
        if tok.startswith("'"):
            return tok
        return ('""' if tok.startswith('"') else "") + "\n" * tok.count("\n")
    return _FX_TOKEN.sub(keep, text)


def run_calls(src: dict[str, str]) -> dict[str, list[str]]:
    """Names called as <name>.Run( in the source, with the files that call them.

    Flows are called this way. Comments and strings are ignored, and so are
    names the source defines itself (a control or component with a Run property).
    """
    defined: set[str] = set()
    for text in src.values():
        defined.update(m.group(1).strip("'\"") for m in re.finditer(r"^[ \t]*-?[ \t]*('[^']+'|\"[^\"]+\"|[\w ]+):", text, re.M))
    calls: dict[str, set[str]] = {}
    for rel, text in src.items():
        for m in RUN_CALL.finditer(code_only(text)):
            name = m.group(1).replace("''", "'") if m.group(1) else m.group(2)
            if name not in defined and name not in BUILT_IN_NAMES:
                calls.setdefault(name, set()).add(rel)
    return {k: sorted(v) for k, v in calls.items()}


def read_studio_files(source: str | Path | Export, app: App | None = None) -> dict[str, bytes]:
    """Studio's own files from the .msapp, unchanged: {relative path: bytes}.

    References/ (DataSources.json, Templates.json, Themes.json,
    ModernThemes.json, Resources.json, ...) plus Properties.json and
    Header.json. Studio keeps them as separate files; they are copied as they
    are, not merged or reformatted.
    """
    out: dict[str, bytes] = {}
    top = {n.lower(): n for n in STUDIO_TOP_FILES}
    with _as_export(source) as export:
        zf = export.app_zip(app)
        for info in zf.infolist():
            name = info.filename.replace("\\", "/")
            if not info.is_dir() and name.lower() in top:
                out[top[name.lower()]] = _read_entry(zf, info)
                continue
            if info.is_dir() or not name.lower().startswith(REFERENCES_DIR.lower() + "/"):
                continue
            rel = PurePosixPath(name).relative_to(PurePosixPath(name).parts[0])
            if not rel.parts or any(p in ("", ".", "..") or ":" in p for p in rel.parts):
                raise ExtractError(f"refusing an entry that would be written outside the output folder: {info.filename}")
            out[f"{REFERENCES_DIR}/{rel}"] = _read_entry(zf, info)
    return dict(sorted(out.items()))


def reference_files(source: str | Path | Export, app: App | None, *, catalog: bool = True,
                    flows: bool = False, studio_files: bool = True,
                    src: dict[str, str] | None = None) -> tuple[dict[str, str | bytes], list[str]]:
    """The extra files to write next to the app's source, and warnings.

    Returns ({relative path: text, or bytes to copy unchanged}, [warning]).
    `src` (from read_src) is searched for "<name>.Run(": a name that isn't a
    flow added to the app gives a warning (this needs only the .msapp), and
    with `flows` it fills each flow's `called_from`.
    """
    with _as_export(source) as export:
        return _reference_files(export, app, catalog=catalog, flows=flows, studio_files=studio_files, src=src)


def _reference_files(source: Export, app: App | None, *, catalog: bool, flows: bool, studio_files: bool,
                     src: dict[str, str] | None) -> tuple[dict[str, str | bytes], list[str]]:
    files: dict[str, str | bytes] = {}
    if studio_files:
        files.update(read_studio_files(source, app))
    warnings: list[str] = []
    props = _app_json(source, app, "Properties.json")
    if any(isinstance(props.get(k), int) and props[k] > 0 for k in ("ParserErrorCount", "BindingErrorCount")):
        warnings.append(f"Studio saved this app with {props.get('ParserErrorCount', 0)} parser error(s) and "
                        f"{props.get('BindingErrorCount', 0)} binding error(s); Studio's App checker lists them")
    ds = read_data_sources(source, app)
    added = {f.get("workflow_id", "") for f in ds["flows"]}
    known = {f["name"] for f in ds["flows"]} | {c["name"] for c in ds.get("connectors", [])}
    calls = run_calls(src or {})
    for name, where in sorted(calls.items()):
        if name not in known:
            warnings.append(f"{name}.Run( is in {', '.join(where)}, but no flow by that name is added to this "
                            "app (Data > Add data > Power Automate), so that formula fails")
    if catalog:
        env = read_environment_variables(source)
        if env:
            # A table bound to a "table" variable takes the variable's display name.
            by_name = {v.get("display_name"): v["schema_name"] for v in env if v.get("parameter") == "table"}
            for t in ds["tables"]:
                if t["name"] in by_name:
                    t["environment_variable"] = by_name[t["name"]]
            ds["environment_variables"] = env
        body = {"generated_by": f"extract_msapp.py {__version__}",
                "app": app.name if app else source.path.stem, **ds}
        files[CATALOG_FILE] = json.dumps(body, indent=2, ensure_ascii=False) + "\n"
    if flows:
        index = []
        # Lower case: macOS and Windows treat "Report.json" and "report.json" as one file.
        used = {"index.json"}
        for f in read_solution_flows(source):
            s = f["summary"]
            base = _safe_file_name(s["name"])
            file, n = f"{base}.json", 2
            while file.lower() in used:
                file, n = f"{base}_{n}.json", n + 1
            used.add(file.lower())
            files[f"{FLOWS_DIR}/{file}"] = f["json"]
            is_added = s.get("workflow_id") in added
            index.append({**s, "file": file, "added_to_app": is_added, "called_from": calls.get(s["name"], [])})
        files[f"{FLOWS_DIR}/index.json"] = json.dumps(index, indent=2, ensure_ascii=False) + "\n"
    return files, warnings


# --- export summary ----------------------------------------------------------
def read_solution_manifest(source: str | Path | Export) -> dict | None:
    """Name, version and managed state from a solution's solution.xml; None for an .msapp."""
    with _as_export(source) as export:
        if "solution.xml" not in export.name_set:
            return None
        try:
            root = ElementTree.fromstring(_read_entry(export.zip, "solution.xml"))
        except ElementTree.ParseError:
            return None
    m = root.find("SolutionManifest")
    if m is None:
        return None
    label = m.find("LocalizedNames/LocalizedName")
    return {
        "name": (m.findtext("UniqueName") or "").strip(),
        "display_name": label.get("description") if label is not None else None,
        "version": (m.findtext("Version") or "").strip(),
        "managed": (m.findtext("Managed") or "").strip() == "1",
    }


def _app_json(source: str | Path | Export, app: App | None, name: str) -> dict:
    """A JSON object from the app's .msapp; {} if it is absent, unreadable or not an object."""
    try:
        with _as_export(source) as export:
            got = export.app_json(app, name)
    except (ExtractError, ValueError):
        return {}
    return got if isinstance(got, dict) else {}


def _studio_time(text: str | None) -> str | None:
    """Header.json's "MM/DD/YYYY HH:MM:SS" (UTC) as ISO 8601; unparseable text as is."""
    if not text:
        return None
    try:
        return datetime.strptime(text, "%m/%d/%Y %H:%M:%S").strftime("%Y-%m-%d %H:%M:%S UTC")
    except ValueError:
        return text


def _md(text) -> str:
    """Text safe inside a Markdown table cell."""
    return str(text).replace("|", "\\|").replace("\n", " ")


def summary_path(out: Path, summary: str | None, *, force: bool = False,
                 taken: Iterable[str] = ()) -> Path:
    """Where to write the summary: DIR/export-summary.md, or --summary PATH.

    PATH is a .md file, or an existing folder (export-summary.md goes in it).
    Like --out, an existing summary outside DIR is only replaced with --force.
    `taken` holds the paths (relative to DIR) the export itself writes.
    """
    root = out.expanduser().resolve()
    if summary is None:
        path = root / SUMMARY_FILE
    else:
        path = Path(summary).expanduser()
        if path.is_dir():
            path = path / SUMMARY_FILE
        elif path.suffix.lower() != ".md":
            raise ExtractError(f"--summary {summary}: give a .md file or an existing folder")
        path = path.resolve()
    if root == path.parent or root in path.parents:
        rel = path.relative_to(root).as_posix()
        if rel in set(taken):
            raise ExtractError(f"the summary would overwrite {rel}, a file of the export")
    elif path.exists() and not force:
        raise ExtractError(f"{path} exists; choose another --summary path, or pass --force to replace it")
    return path


def build_summary(source: str | Path | Export, app: App, out: Path, written: list[Path],
                  extra: dict, warnings: list[str], kept: list[str],
                  extracted_at: datetime | None = None, summary_at: Path | None = None) -> str:
    """export-summary.md: where the export came from, what was written, and what to watch for.

    `summary_at` is where the summary will be written; when it is outside `out`,
    the summary says where the app folder is, relative to itself.
    """
    with _as_export(source) as export:
        header = _app_json(export, app, "Header.json")
        props = _app_json(export, app, "Properties.json")
        solution = read_solution_manifest(export)
        path = export.path
    extracted_at = extracted_at or datetime.now(timezone.utc)
    mtime = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)

    rows = [("Export file", f"`{path.name}`"),
            ("Export file modified", f"{mtime:%Y-%m-%d %H:%M} UTC (usually when it was downloaded, not exported)")]
    if solution:
        rows.append(("Solution", f"{solution['display_name'] or solution['name']} (`{solution['name']}`), "
                                 f"version {solution['version']}, {'managed' if solution['managed'] else 'unmanaged'}"))
    rows.append(("App", f"{app.display_name} (`{app.name}`)"))
    if header.get("LastSavedDateTimeUTC"):
        rows.append(("Last saved in Studio", _studio_time(header["LastSavedDateTimeUTC"])))
    if app.version:
        rows.append(("App version in solution", app.version))
    if header.get("DocVersion"):
        rows.append(("Studio document version", header["DocVersion"]))
    rows.append(("Extracted", f"{extracted_at:%Y-%m-%d %H:%M:%S} UTC by `extract_msapp.py` {__version__}"))
    root = out.expanduser().resolve()
    elsewhere = summary_at is not None and summary_at.parent != root and root not in summary_at.parents
    if elsewhere:
        rows.append(("App folder", f"`{Path(os.path.relpath(root, summary_at.parent)).as_posix()}/` "
                                   "(file paths below are relative to it)"))

    lines = [f"# {app.display_name}: export summary", "",
             f"Written by `extract_msapp.py` each time it extracts this app; don't edit it.", "",
             "| | |", "|---|---|"]
    lines += [f"| {k} | {_md(v)} |" for k, v in rows]
    if solution is None:
        lines += ["", "This came from an `.msapp`, which holds only the app. Environment variables, flow "
                      "definitions (`--flows`) and the solution's version are in a solution export "
                      "(Solutions > Export), so they aren't here."]

    if props:
        lines += ["", "## App settings (Properties.json)", ""]
        w, h = props.get("DocumentLayoutWidth"), props.get("DocumentLayoutHeight")
        if w and h:
            fit = "on" if props.get("DocumentLayoutScaleToFit") else "off"
            lines.append(f"- Screen size: {w} x {h}, {props.get('DocumentLayoutOrientation', '?')}, scale to fit {fit}")
        if props.get("AppDescription"):
            lines.append(f"- Description: {_md(props['AppDescription'])}")
        deps = props.get("LibraryDependencies") or []
        if isinstance(deps, str):  # Studio stores it as a JSON string
            try:
                deps = json.loads(deps)
            except ValueError:
                deps = []
        libs = list(dict.fromkeys(d.get("LibraryLogicalName") for d in deps if isinstance(d, dict))) \
            if isinstance(deps, list) else []  # one entry per component used, so drop repeats
        if libs:
            lines.append(f"- Component libraries: {', '.join(f'`{x}`' for x in libs if x)}")

    rels = sorted(p.relative_to(root).as_posix() for p in written if root in p.parents)
    screens = [r for r in rels if r.endswith(".pa.yaml") and "/" not in r and r != "App.pa.yaml"]
    components = [r for r in rels if r.startswith("Components/")]
    fx = [r for r in rels if r.endswith(".fx")]
    lines += ["", "## Files", ""]
    lines.append("- `App.pa.yaml`: App properties" + (f"; left in it: {', '.join(kept)}" if kept else ""))
    if fx:
        lines.append(f"- Formula files: {', '.join(f'`{r}`' for r in fx)}")
    lines.append(f"- Screens ({len(screens)}): {', '.join(f'`{r}`' for r in screens) or 'none'}")
    if components:
        lines.append(f"- Components ({len(components)}): `Components/`")
    if CATALOG_FILE in extra:
        lines.append(f"- `{CATALOG_FILE}`: tables, columns, choices, flows and connectors by the names formulas "
                     "use (a digest of `References/DataSources.json`)")
    if any(r.startswith(f"{REFERENCES_DIR}/") for r in extra):
        names = [r.split("/", 1)[1] for r in extra if r.startswith(f"{REFERENCES_DIR}/")]
        lines.append(f"- `{REFERENCES_DIR}/`: Studio's files, unchanged: {', '.join(names)}")
    top = [n for n in STUDIO_TOP_FILES if n in extra]
    if top:
        lines.append(f"- {', '.join(f'`{n}`' for n in top)}: Studio's files, unchanged")
    if f"{FLOWS_DIR}/index.json" in extra:
        lines.append(f"- `{FLOWS_DIR}/`: the solution's cloud flows; `{FLOWS_DIR}/index.json` summarizes each")

    if CATALOG_FILE in extra:
        cat = json.loads(extra[CATALOG_FILE])
        if cat.get("tables"):
            lines += ["", "## Tables", "", "| Name | Connector | Columns | Environment variable |", "|---|---|---|---|"]
            for t in cat["tables"]:
                lines.append(f"| {_md(t['name'])} | {_md(t.get('connector', ''))} | {len(t.get('columns', []))} "
                             f"| {_md(t.get('environment_variable', ''))} |")
        if cat.get("flows"):
            lines += ["", "## Flows added to the app", ""]
            for f in cat["flows"]:
                ret = f.get("returns")
                ret_text = f" returns {', '.join(ret)}" if isinstance(ret, dict) and ret else ""
                lines.append(f"- `{f.get('call', f['name'])}`{ret_text}")
        if cat.get("connectors"):
            lines += ["", "## Connectors", ""]
            lines += [f"- {_md(c['name'])} (`{c.get('connector', '')}`)" for c in cat["connectors"]]

    if warnings:
        lines += ["", "## Warnings", ""]
        lines += [f"- {_md(w)}" for w in warnings]
    return "\n".join(lines) + "\n"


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
    ap = argparse.ArgumentParser(
        description="Extract a canvas app's Src/*.pa.yaml from a solution .zip or .msapp, or sync a folder from it.")
    ap.add_argument("source", metavar="SOURCE", help="solution .zip or app .msapp")
    ap.add_argument("--list", action="store_true", help="list the apps in SOURCE and stop")
    ap.add_argument("--out", metavar="DIR",
                    help="folder to write the app's source into; one that has files is compared, not overwritten")
    ap.add_argument("--app", metavar="NAME", help="app to extract from a solution with several")
    ap.add_argument("--split-formulas", action="store_true", help=f'move App Formulas into "{DEFAULT_FORMULAS_FILE}"')
    ap.add_argument("--split", action="append", default=[], metavar="PROPERTY=FILE",
                    help="move another App property into its own .fx file (repeatable)")
    ap.add_argument("--no-catalog", action="store_true",
                    help=f"don't write {CATALOG_FILE} (tables, columns, choices, flows added to the app)")
    ap.add_argument("--no-studio-files", action="store_true",
                    help=f"don't copy Studio's {REFERENCES_DIR}/, Properties.json and Header.json")
    ap.add_argument("--flows", action="store_true",
                    help=f"also write the solution's cloud flows to {FLOWS_DIR}/ (a solution .zip only)")
    group = ap.add_mutually_exclusive_group()
    group.add_argument("--summary", metavar="PATH",
                       help=f"write the summary here (a .md file or an existing folder) instead of DIR/{SUMMARY_FILE}")
    group.add_argument("--no-summary", action="store_true", help=f"don't write {SUMMARY_FILE}")
    sync = ap.add_argument_group("syncing a folder that already has the app")
    sync.add_argument("--apply", action="store_true",
                      help="write the new and changed files, asking for each (y, n, a = all the rest, q = stop)")
    sync.add_argument("--yes", action="store_true", help="with --apply, don't ask")
    sync.add_argument("--include-format", action="store_true",
                      help="with --apply, also offer the files that differ only in formatting")
    sync.add_argument("--diff", action="store_true", help="print the line diff of each new or changed file")
    sync.add_argument("--all-changes", action="store_true", help="list every changed property, not the first 20 a file")
    ap.add_argument("--force", action="store_true",
                    help="write every file the export has without asking, even over uncommitted changes "
                         "(and replace an existing --summary file)")
    return ap.parse_args(argv)


def _sync_module():
    import importlib.util
    path = Path(__file__).resolve().with_name("export_sync.py")
    if "export_sync" in sys.modules:
        return sys.modules["export_sync"]
    spec = importlib.util.spec_from_file_location("export_sync", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["export_sync"] = module  # dataclasses look their module up here
    spec.loader.exec_module(module)
    return module


def _templates_module():
    import importlib.util
    path = Path(__file__).resolve().with_name("app_templates.py")
    spec = importlib.util.spec_from_file_location("app_templates", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build_proposed(src: dict[str, str], split: dict[str, str], settings: dict, index: dict[str, str],
                   sync) -> tuple[dict[str, str], list[str], dict[str, str]]:
    """The app's files as they would be written: ({file: text}, App properties kept, {name: file})."""
    proposed: dict[str, str] = {}
    kept: list[str] = []
    names: dict[str, str] = {}
    ignore = set(settings.get("ignore") or [])
    file_names = settings.get("file_names") or {}
    for entry, text in src.items():
        text = sync.strip_studio_header(text)
        if entry == "App.pa.yaml":
            if split:
                text, fx, kept = split_app_properties(text, split)
                for name, body in fx.items():
                    if PurePosixPath(name).name != name or name in ("", ".", ".."):
                        raise ExtractError(f"split file name {name!r} must be a plain file name")
                    proposed[name] = body
            proposed[entry] = text
            continue
        _, defined = sync.defined_names(text)
        if not defined:
            proposed[entry] = text
            continue
        name = defined[0]
        if name in ignore or sync.is_placeholder(name, text):
            continue
        rel = sync.choose_file(name, entry, index, file_names)
        if rel in proposed:
            raise ExtractError(f"{name} and another screen or component would both be written to {rel}")
        proposed[rel] = text
        names[name] = rel
    return proposed, kept, names


def uncommitted(paths: list[Path]) -> list[str]:
    """`git status --porcelain` lines for these paths; [] outside a git repository."""
    import subprocess
    out = []
    for path in paths:
        if not path.exists():
            continue
        cwd = path if path.is_dir() else path.parent
        try:
            res = subprocess.run(["git", "status", "--porcelain", "--", "."], cwd=cwd,
                                 capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.SubprocessError):
            return []
        if res.returncode != 0:
            return []
        out += [ln for ln in res.stdout.splitlines() if ln.strip()]
    return out


def _ask(question: str) -> str:
    while True:
        try:
            answer = input(f"{question} [y/n/a/q] ").strip().lower()[:1]
        except EOFError:
            return "q"
        if answer in ("y", "n", "a", "q"):
            return answer


def _is_own_summary(path: Path) -> bool:
    try:
        return "Written by `extract_msapp.py`" in path.read_text(encoding="utf-8")[:500]
    except (OSError, UnicodeDecodeError):
        return False


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    sync = _sync_module()
    try:
        with Export(args.source) as export:
            apps = list_apps(export)
            if args.list:
                for a in apps:
                    print(f"{a.name}\t{a.display_name}\t{a.version}")
                return 0
            if not args.out:
                print("--out DIR is required (or use --list)", file=sys.stderr)
                return 2
            out = Path(args.out).expanduser()
            if out.exists() and not out.is_dir():
                raise ExtractError(f"{out} exists and is not a folder")
            fresh = not out.is_dir() or not any(out.iterdir())
            settings = sync.read_settings(out) if not fresh else {}
            split = {**(settings.get("split") or {}), **parse_split(args.split, args.split_formulas)}
            flows_dir = FLOWS_DIR if args.flows else settings.get("flows")
            if flows_dir is not None and not (args.flows or sync.safe_rel(flows_dir) or flows_dir.startswith("../")):
                raise ExtractError(f"flows: {flows_dir!r} must be a path relative to {out}")
            app = select_app(apps, args.app or settings.get("app"))
            src = read_src(export, app)
            extra, warnings = reference_files(export, app, catalog=not args.no_catalog, flows=flows_dir is not None,
                                              studio_files=not args.no_studio_files, src=src)
            index = sync.index_folder(out) if not fresh else {}
            proposed, kept, names = build_proposed(src, split, settings, index, sync)
            for rel in extra:
                if rel in proposed:
                    raise ExtractError(f"{rel} would overwrite a file of the app's source")
            summary = None
            if not args.no_summary:
                summary = summary_path(out, args.summary, force=True, taken=[*proposed, *extra])
                if summary.exists() and not args.force and not _is_own_summary(summary) and \
                        summary.parent.resolve() != out.resolve():
                    raise ExtractError(f"{summary} exists; choose another --summary path, or pass --force to replace it")

            def dest(rel: str) -> Path:
                if flows_dir is not None and rel.startswith(FLOWS_DIR + "/"):
                    return (out / flows_dir / rel[len(FLOWS_DIR) + 1:]).resolve()
                return (out / rel).resolve()

            generated = {rel: body for rel, body in extra.items()}
            if fresh:
                settings_text = sync.starter_settings(app.name, app.display_name, split, flows_dir is not None)
                plan = [sync.PlanItem(rel, "new", text) for rel, text in proposed.items()]
                chosen = list(proposed)
                generated[sync.SETTINGS_FILE] = settings_text
            else:
                templates_json = extra.get(f"{REFERENCES_DIR}/Templates.json")
                tdefaults = {}
                if templates_json is not None:
                    at = _templates_module()
                    raw = templates_json.decode("utf-8-sig") if isinstance(templates_json, bytes) else templates_json
                    try:
                        tdefaults = sync.template_defaults(at.read_templates(raw))
                    except (ValueError, KeyError, AttributeError, TypeError):
                        tdefaults = {}  # the checker reports a damaged Templates.json
                defaults = sync.merge_defaults(sync.STUDIO_DEFAULTS, tdefaults, settings.get("studio_defaults"))
                local_names = {n: f for n, f in index.items()
                               if n not in set(settings.get("ignore") or []) and not sync.STUDIO_PLACEHOLDERS.match(n)}
                plan = sync.plan_sync(proposed, out, defaults=defaults, fx_files=set(split.values()),
                                      index=index, local_names=local_names)
                chosen = None
            changed_generated = []
            for rel, body in generated.items():
                path = dest(rel)
                data = body.encode("utf-8") if isinstance(body, str) else body
                if not path.is_file() or path.read_bytes() != data:
                    changed_generated.append(rel)

            print(f"{app.display_name} ({app.name}) -> {out}")
            if fresh:
                print(f"  new folder: {len(proposed)} source file(s), {len(changed_generated)} other file(s)")
            else:
                _print_plan(plan, sync, out, limit=None if args.all_changes else 20, show_diff=args.diff)
                if changed_generated:
                    print(f"  generated, written with the app's files: {', '.join(sorted(_group(changed_generated)))}")
            if split and kept:
                print(f"  App properties left in App.pa.yaml: {', '.join(kept)}")

            if not fresh:
                offered = [i for i in plan if i.status in ("changed", "new")
                           or (i.status == "format" and (args.include_format or args.force))]
                if not (args.apply or args.force):
                    print("\n  Dry run: nothing written. --diff shows the lines; --apply writes, asking for each file.")
                    _print_warnings(warnings)
                    return 0
                dirty = uncommitted([out] + ([dest(FLOWS_DIR + "/x").parent] if flows_dir else []))
                if dirty and not args.force:
                    print(f"\n  {out} has uncommitted changes that writing could overwrite:\n    "
                          + "\n    ".join(dirty[:8]) + "\n  Commit or stash them, or rerun with --force.")
                    return 1
                chosen = []
                take_all = args.yes or args.force
                if offered and not take_all and not sys.stdin.isatty():
                    raise ExtractError("--apply asks before each file; pass --yes to write them all without asking")
                for item in offered:
                    if not take_all:
                        old = sync.normalize_text((out / item.file).read_text(encoding="utf-8-sig")) \
                            if (out / item.file).is_file() else ""
                        print("\n" + "\n".join(sync.unified_diff(item.file, old, item.text or "")))
                        answer = _ask(f"Write {item.file} ({item.status})?")
                        if answer == "q":
                            break
                        if answer == "n":
                            continue
                        if answer == "a":
                            take_all = True
                    chosen.append(item.file)

            texts = {i.file: i.text for i in plan if i.text is not None}
            written = []
            root = out.resolve()
            for rel in chosen:
                path = dest(rel)
                if root != path and root not in path.parents:
                    raise ExtractError(f"refusing to write outside {out}: {rel}")
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(texts[rel], encoding="utf-8", newline="\n")
                written.append(path)
            for rel in changed_generated:
                path = dest(rel)
                path.parent.mkdir(parents=True, exist_ok=True)
                body = generated[rel]
                if isinstance(body, bytes):
                    path.write_bytes(body)  # Studio's files are copied unchanged
                else:
                    path.write_text(body, encoding="utf-8", newline="\n")
            if summary is not None:
                app_files = [dest(rel) for rel in [*proposed, *extra]]
                summary.parent.mkdir(parents=True, exist_ok=True)
                summary.write_text(build_summary(export, app, out, app_files, extra, warnings, kept,
                                                 summary_at=summary), encoding="utf-8", newline="\n")
    except (ExtractError, sync.SyncError) as exc:
        print(f"extract_msapp: {exc}", file=sys.stderr)
        return 2
    print(f"\n  Wrote {len(written)} source file(s) and {len(changed_generated)} other file(s) to {out}")
    if CATALOG_FILE in extra:
        ds = json.loads(extra[CATALOG_FILE])
        print(f"  {CATALOG_FILE}: {len(ds['tables'])} table(s), {len(ds['flows'])} flow(s) added to the app"
              + (f", {len(ds['environment_variables'])} environment variable(s)" if "environment_variables" in ds else ""))
    if f"{FLOWS_DIR}/index.json" in extra:
        print(f"  flows: {len(json.loads(extra[FLOWS_DIR + '/index.json']))} flow(s) in the solution, "
              f"in {dest(FLOWS_DIR + '/index.json').parent}")
    if summary is not None:
        print(f"  summary: {summary}")
    if fresh:
        print(f"  {sync.SETTINGS_FILE}: the app and splits used; a later run with --out {out} compares instead")
    _print_warnings(warnings)
    return 0


def _group(rels: list[str]) -> set[str]:
    return {r.split("/")[0] + "/" if "/" in r else r for r in rels}


def _print_warnings(warnings: list[str]) -> None:
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)


def _print_plan(plan, sync, out: Path, *, limit: int | None, show_diff: bool) -> None:
    counts = {s: sum(1 for i in plan if i.status == s) for s in sync.STATUS_ORDER}
    print(f"  {counts['changed']} changed, {counts['new']} new, {counts['format']} formatting only, "
          f"{counts['same']} unchanged, {counts['local-only']} local-only")
    for item in plan:
        if item.status == "same":
            continue
        detail = {"local-only": "(not in the export; left alone)",
                  "format": "(formatting only; written with --include-format)"}.get(
            item.status, f"(lines +{item.added} -{item.removed})")
        print(f"    {item.status:<10}  {item.file} {detail}")
        if item.status == "changed" and item.file.endswith(".fx"):
            if item.added + item.removed <= 10:
                old = sync.normalize_text((out / item.file).read_text(encoding="utf-8-sig"))
                for ln in sync.unified_diff(item.file, old, item.text or "")[2:]:
                    if ln[:1] in "+-":
                        print(f"                  {ln.strip()}")
        elif item.status == "changed":
            if item.changes is None:
                print("                  (not valid YAML on one side; compare with --diff)")
            for ln in sync.describe_changes(item.changes, limit):
                print(f"                  {ln}")
        if show_diff and item.status in ("changed", "new"):
            old = sync.normalize_text((out / item.file).read_text(encoding="utf-8-sig")) \
                if (out / item.file).is_file() else ""
            print("\n".join(sync.unified_diff(item.file, old, item.text or "")))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
