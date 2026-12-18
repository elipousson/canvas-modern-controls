"""Tests for scripts/extract_msapp.py and the checker's .msapp/.zip input.

The exports here are tiny zips built in each test, shaped like Studio's:
backslash separators in .msapp entry names, a UTF-8 byte order mark, CRLF
line endings, and Studio's editor state next to the source.
"""
import importlib.util
import io
import zipfile
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "canvas-modern-controls" / "scripts"


def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ex = load("extract_msapp")
checker = load("check_canvas_yaml")

APP_YAML = (
    "App:\r\n"
    "  Properties:\r\n"
    "    Formulas: |-\r\n"
    "      =fxGreeting = \"Hello\";\r\n"
    "      fxTwo = 1 + 1;\r\n"
    "    OnStart: =Set(gblReady, true)\r\n"
    "    StartScreen: =Home\r\n"
)
HOME_YAML = "Screens:\r\n  Home:\r\n    Children:\r\n      - txt_Title:\r\n          Control: ModernText@1.0.0\r\n"
CLASSIC_YAML = "Screens:\n  Old:\n    Children:\n      - lbl_Title:\n          Control: Label@2.5.1\n"
CMP_YAML = "ComponentDefinitions:\n  cmp_Header:\n    DefinitionType: CanvasComponent\n"

BOM = b"\xef\xbb\xbf"


def msapp_bytes(extra=None, home=HOME_YAML):
    entries = {
        "Src\\App.pa.yaml": BOM + APP_YAML.encode(),
        "Src\\Home.pa.yaml": BOM + home.encode(),
        "Src\\Components\\cmp_Header.pa.yaml": CMP_YAML.encode(),
        "Src\\_EditorState.pa.yaml": b"EditorState: {}\n",
        "Header.json": b"{}",
        "Assets\\Images\\logo.png": b"\x89PNG",
    }
    entries.update(extra or {})
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    return buf.getvalue()


CUSTOMIZATIONS = """<?xml version="1.0" encoding="utf-8"?>
<ImportExportXml><CanvasApps>
  <CanvasApp><Name>dop_projectapp_a1</Name><DisplayName>Project App</DisplayName><AppVersion>2026-12-01T00:00:00Z</AppVersion></CanvasApp>
  <CanvasApp><Name>dop_projectappstaging_b2</Name><DisplayName>Project App - Staging</DisplayName><AppVersion>2026-12-02T00:00:00Z</AppVersion></CanvasApp>
</CanvasApps></ImportExportXml>"""


@pytest.fixture
def msapp(tmp_path):
    p = tmp_path / "Project App.msapp"
    p.write_bytes(msapp_bytes())
    return p


@pytest.fixture
def solution(tmp_path):
    p = tmp_path / "Solution_1_0_0_1.zip"
    with zipfile.ZipFile(p, "w") as zf:
        zf.writestr("customizations.xml", CUSTOMIZATIONS)
        zf.writestr("CanvasApps/dop_projectapp_a1_DocumentUri.msapp", msapp_bytes())
        zf.writestr("CanvasApps/dop_projectappstaging_b2_DocumentUri.msapp",
                    msapp_bytes(home=HOME_YAML.replace("ModernText", "Label").replace("@1.0.0", "@2.5.1")))
    return p


# --- listing and choosing -----------------------------------------------------
def test_lists_bare_msapp(msapp):
    [app] = ex.list_apps(msapp)
    assert app.name == "Project App" and app.entry is None


def test_lists_solution_apps_with_display_names(solution):
    apps = ex.list_apps(solution)
    assert [a.name for a in apps] == ["dop_projectapp_a1", "dop_projectappstaging_b2"]
    assert apps[1].display_name == "Project App - Staging"
    assert apps[0].version.startswith("2026-12-01")


def test_select_app_needs_app_when_several(solution):
    apps = ex.list_apps(solution)
    with pytest.raises(ex.ExtractError, match="pick one with --app"):
        ex.select_app(apps, None)
    assert ex.select_app(apps, "project app - staging").name == "dop_projectappstaging_b2"
    assert ex.select_app(apps, "dop_projectapp_a1").name == "dop_projectapp_a1"
    with pytest.raises(ex.ExtractError, match="matched 2 apps"):
        ex.select_app(apps, "projectapp")


def test_folder_and_non_zip_are_refused(tmp_path):
    with pytest.raises(ex.ExtractError, match="already unpacked"):
        ex.list_apps(tmp_path)
    bad = tmp_path / "notes.zip"
    bad.write_text("not a zip")
    with pytest.raises(ex.ExtractError, match="not a solution"):
        ex.list_apps(bad)


def test_zip_without_apps(tmp_path):
    p = tmp_path / "other.zip"
    with zipfile.ZipFile(p, "w") as zf:
        zf.writestr("readme.txt", "hi")
    with pytest.raises(ex.ExtractError, match="no canvas apps"):
        ex.list_apps(p)


# --- reading ------------------------------------------------------------------
def test_read_src_normalizes_and_skips_editor_state(msapp):
    src = ex.read_src(msapp)
    assert list(src) == ["App.pa.yaml", "Components/cmp_Header.pa.yaml", "Home.pa.yaml"]
    assert src["Home.pa.yaml"].startswith("Screens:\n")  # no BOM, LF
    assert "\r" not in src["App.pa.yaml"]


def test_read_src_from_solution(solution):
    app = ex.select_app(ex.list_apps(solution), "staging")
    assert "Label@2.5.1" in ex.read_src(solution, app)["Home.pa.yaml"]


def test_msapp_without_yaml_source(tmp_path):
    p = tmp_path / "old.msapp"
    with zipfile.ZipFile(p, "w") as zf:
        zf.writestr("Src\\_EditorState.pa.yaml", "x")
        zf.writestr("Controls\\1.json", "{}")
    with pytest.raises(ex.ExtractError, match="no Src/"):
        ex.read_src(p)


@pytest.mark.parametrize("entry", ["Src\\..\\..\\evil.pa.yaml", "Src/../evil.pa.yaml", "Src\\C:\\evil.pa.yaml"])
def test_entries_that_escape_are_refused(tmp_path, entry):
    p = tmp_path / "bad.msapp"
    p.write_bytes(msapp_bytes(extra={entry: b"x: 1\n"}))
    with pytest.raises(ex.ExtractError, match="outside the output folder"):
        ex.read_src(p)


# --- splitting ----------------------------------------------------------------
def test_split_formulas_keeps_other_properties():
    text = APP_YAML.replace("\r\n", "\n")
    new, files, kept = ex.split_app_properties(text, {"Formulas": "App Formulas.fx"})
    assert files == {"App Formulas.fx": 'fxGreeting = "Hello";\nfxTwo = 1 + 1;\n'}
    assert kept == ["OnStart", "StartScreen"]
    assert new == "App:\n  Properties:\n    OnStart: =Set(gblReady, true)\n    StartScreen: =Home\n"


def test_split_last_property_and_all_properties():
    text = APP_YAML.replace("\r\n", "\n")
    new, files, kept = ex.split_app_properties(
        text, {"Formulas": "App Formulas.fx", "OnStart": "OnStart.fx", "StartScreen": "StartScreen.fx"})
    assert files["StartScreen.fx"] == "Home\n"
    assert kept == []
    assert new == "App:\n"


def test_split_without_matching_property_changes_nothing():
    text = APP_YAML.replace("\r\n", "\n")
    assert ex.split_app_properties(text, {"ConfirmExitMessage": "x.fx"}) == (text, {}, ["Formulas", "OnStart", "StartScreen"])


# --- writing and the command line ---------------------------------------------
def test_cli_writes_app_and_splits(msapp, tmp_path, capsys):
    out = tmp_path / "app"
    assert ex.main([str(msapp), "--out", str(out), "--split-formulas", "--split", "StartScreen=StartScreen.fx"]) == 0
    assert sorted(p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()) == [
        "App Formulas.fx", "App.pa.yaml", "Components/cmp_Header.pa.yaml", "Header.json", "Home.pa.yaml",
        "StartScreen.fx", "export-catalog.json", "export-settings.yaml", "export-summary.md"]
    assert "Formulas" not in (out / "App.pa.yaml").read_text()
    assert "left in App.pa.yaml: OnStart" in capsys.readouterr().out


def test_cli_compares_non_empty_folder_and_writes_only_with_apply(msapp, tmp_path):
    out = tmp_path / "app"
    out.mkdir()
    (out / "mine.txt").write_text("keep")
    assert ex.main([str(msapp), "--out", str(out)]) == 0  # a dry run
    assert not (out / "Home.pa.yaml").exists()
    assert ex.main([str(msapp), "--out", str(out), "--force"]) == 0
    assert (out / "mine.txt").read_text() == "keep" and (out / "Home.pa.yaml").exists()


def test_cli_needs_out_or_list(msapp, solution, capsys):
    assert ex.main([str(msapp)]) == 2
    assert ex.main([str(solution), "--list"]) == 0
    assert "dop_projectappstaging_b2\tProject App - Staging" in capsys.readouterr().out


def test_cli_rejects_bad_split(msapp, tmp_path):
    assert ex.main([str(msapp), "--out", str(tmp_path / "a"), "--split", "StartScreen"]) == 2
    assert ex.main([str(msapp), "--out", str(tmp_path / "b"), "--split", "StartScreen=../x.fx"]) == 2


# --- checker input ------------------------------------------------------------
def test_checker_reads_msapp(tmp_path, capsys):
    p = tmp_path / "Old.msapp"
    p.write_bytes(msapp_bytes(extra={"Src\\Old.pa.yaml": CLASSIC_YAML.encode()}))
    assert checker.main([str(p)]) == 1
    out = capsys.readouterr().out
    assert "Old/Old.pa.yaml:5:" in out and "4 file(s) checked" in out


def test_checker_reads_every_app_in_solution(solution, capsys):
    assert checker.main([str(solution)]) == 1
    out = capsys.readouterr().out
    assert "dop_projectappstaging_b2/Home.pa.yaml:5:" in out
    # The clean app has no problems; only the "newer version known" note.
    assert not [l for l in out.splitlines() if l.startswith("dop_projectapp_a1/") and ": note: " not in l]
    assert "6 file(s) checked" in out


def test_checker_reports_bad_export(tmp_path, capsys):
    p = tmp_path / "other.zip"
    with zipfile.ZipFile(p, "w") as zf:
        zf.writestr("readme.txt", "hi")
    assert checker.main([str(p)]) == 2
    assert "no canvas apps" in capsys.readouterr().err


def test_checker_skips_apps_without_source(tmp_path, capsys):
    old = io.BytesIO()
    with zipfile.ZipFile(old, "w") as zf:
        zf.writestr("Src\\_EditorState.pa.yaml", "x")
        zf.writestr("Controls\\1.json", "{}")
    p = tmp_path / "Mixed_1_0_0_1.zip"
    with zipfile.ZipFile(p, "w") as zf:
        zf.writestr("CanvasApps/cat_sample_c3_DocumentUri.msapp", old.getvalue())
        zf.writestr("CanvasApps/dop_projectapp_a1_DocumentUri.msapp", msapp_bytes())
    assert checker.main([str(p)]) == 0
    captured = capsys.readouterr()
    assert "skipped cat_sample_c3" in captured.err
    assert "3 file(s) checked" in captured.out


# --- data sources, environment variables, flows --------------------------------
import json  # noqa: E402

WADL = """<application xmlns="http://wadl.dev.java.net/2009/02" xmlns:siena="http://schemas.microsoft.com/MicrosoftProjectSiena/WADL/2014/11" xmlns:service="urn:flows">
  <grammars><jsonTypes xmlns="http://schemas.microsoft.com/MicrosoftProjectSiena/WADL/2014/11">
    <base64Binary name="File_bytes_def" />
    <object name="File_def"><property name="name" type="string" /><property name="contentBytes" typeRef="File_bytes_def" /></object>
    <object name="ResponseActionOutput"><property name="link" type="string" /></object>
  </jsonTypes></grammars>
  <resources><resource path="/{connectionId}/triggers/manual/run">
    <method name="POST" id="Run"><request>
      <param style="query" name="api-version" type="xs:string" required="true" fixed="2015-02-01-preview" />
      <representation mediaType="application/json">
        <param style="plain" name="text" type="xs:string" required="true"><doc title="ProjectID" /></param>
        <param style="plain" name="file" type="service:File_def"><doc title="File Content" /></param>
        <param style="plain" name="text_1" type="xs:string" required="true"><doc title="EstimateID" /></param>
      </representation>
    </request>
    <response><representation mediaType="application/json" element="service:ResponseActionOutput" /></response>
    </method>
  </resource></resources>
</application>"""

SP_META = json.dumps({"schema": {"items": {"properties": {
    "ID": {"title": "ID", "type": "integer", "format": "int64", "x-ms-permission": "read-only"},
    "Title": {"title": "Title", "type": "string", "x-ms-permission": "read-write"},
    "SettingName": {"title": "Setting Name", "type": "string"},
}}}})

DV_TABLE = json.dumps({"EntityMetadata": json.dumps({"Attributes": [
    {"LogicalName": "cr_title", "AttributeType": "String", "IsPrimaryName": True,
     "RequiredLevel": {"Value": "ApplicationRequired"}, "IsValidForCreate": True, "IsValidForUpdate": True,
     "DisplayName": {"UserLocalizedLabel": {"Label": "Title"}}},
    {"LogicalName": "cr_virtual", "AttributeType": "String", "DisplayName": {"UserLocalizedLabel": None}},
    {"LogicalName": "createdon", "AttributeType": "DateTime", "IsValidForCreate": False, "IsValidForUpdate": False,
     "DisplayName": {"UserLocalizedLabel": {"Label": "Created On"}}},
]})})

DATA_SOURCES = {"DataSources": [
    {"Type": "ConnectedDataSourceInfo", "Name": "App Settings", "ApiId": "/providers/microsoft.powerapps/apis/shared_sharepointonline",
     "DatasetName": "https://example.sharepoint.com/sites/x", "TableName": "list-guid", "IsWritable": True,
     "ConnectedDataSourceInfoNameMapping": {"ID": "ID", "Title": "Title", "SettingName": "Name (SettingName)"},
     "DataEntityMetadataJson": {"list-guid": SP_META}},
    {"Type": "NativeCDSDataSourceInfo", "Name": "Ideas", "LogicalName": "cr_idea", "EntitySetName": "cr_ideas",
     "IsWritable": True, "TableDefinition": DV_TABLE, "NativeCDSDataSourceInfoNameMapping": {"cr_title": "Title"}},
    {"Type": "OptionSetInfo", "Name": "cr_idea_statuscode", "DisplayName": "Status Reason (Ideas)",
     "RelatedEntityName": "Ideas", "RelatedColumnInvariantName": "statuscode",
     "OptionSetInfoNameMapping": {"1": "Active", "2": "Inactive"}},
    {"Type": "StaticDataSourceInfo", "Name": "ComboBoxSample", "IsSampleData": True},
    {"Type": "ViewInfo", "Name": "default.cds_cr_idea_views"},
    {"Type": "ServiceInfo", "Name": "UploadProjectFile", "ApiId": "/providers/microsoft.powerapps/apis/shared_logicflows",
     "WorkflowEntityId": "aaaa-1111", "WadlMetadata": {"WadlXml": WADL}},
    {"Type": "ServiceInfo", "Name": "Broken", "ApiId": "/apis/shared_logicflows", "WadlMetadata": {"WadlXml": "<not xml"}},
]}

FLOW_JSON = {"properties": {
    "connectionReferences": {"shared_sharepointonline": {}},
    "definition": {
        "triggers": {"manual": {"type": "Request", "kind": "PowerAppV2", "inputs": {"schema": {
            "properties": {"text": {"title": "ProjectID", "type": "string"},
                           "file": {"title": "File Content", "type": "object"}},
            "required": ["text"]}}}},
        "actions": {
            "Compose": {"type": "Compose", "inputs": "@triggerBody()"},
            "Scope": {"type": "Scope", "actions": {
                "Create_file": {"type": "OpenApiConnection", "inputs": {"host": {
                    "apiId": "/providers/Microsoft.PowerApps/apis/shared_sharepointonline", "operationId": "CreateFile"}}}}},
            "Condition": {"type": "If", "actions": {}, "else": {"actions": {
                "Respond": {"type": "Response", "inputs": {"schema": {"properties": {"link": {"type": "string"}}}}}}}},
        }}}}


def env_var(schema, display, type_code, parameter=None, value=None, secret=False):
    xml = (f'<environmentvariabledefinition schemaname="{schema}"><displayname default="{display}" />'
           f"<type>{type_code}</type><secretstore>{1 if secret else 0}</secretstore>"
           + (f"<apiid>/providers/microsoft.powerapps/apis/shared_sharepointonline</apiid><parameterkey>{parameter}</parameterkey>" if parameter else "")
           + "</environmentvariabledefinition>")
    files = {f"environmentvariabledefinitions/{schema}/environmentvariabledefinition.xml": xml}
    if value is not None:
        files[f"environmentvariabledefinitions/{schema}/environmentvariablevalues.json"] = json.dumps(
            {"environmentvariablevalues": {"environmentvariablevalue": {"value": value}}})
    return files


@pytest.fixture
def full_solution(tmp_path):
    app = msapp_bytes(extra={
        "References\\DataSources.json": BOM + json.dumps(DATA_SOURCES).encode(),
        "Src\\Upload.pa.yaml": b"Screens:\n  Upload:\n    Properties:\n      OnVisible: =UploadProjectFile.Run(1, 2)\n",
        "Src\\Cleanup.pa.yaml": b"Screens:\n  Cleanup:\n    Properties:\n      OnVisible: ='Nightly / cleanup'.Run()\n",
        "Header.json": json.dumps({"DocVersion": "1.349", "LastSavedDateTimeUTC": "12/03/2026 21:55:19"}).encode(),
        "Properties.json": json.dumps({"DocumentLayoutWidth": 1366, "DocumentLayoutHeight": 768,
                                       "DocumentLayoutOrientation": "landscape", "DocumentLayoutScaleToFit": False,
                                       "ParserErrorCount": 1, "BindingErrorCount": 2,
                                       "LibraryDependencies": json.dumps([{"LibraryLogicalName": "cr_library"}])}).encode(),
    })
    p = tmp_path / "Full_1_0_0_1.zip"
    custom = """<ImportExportXml><Workflows>
      <Workflow WorkflowId="{AAAA-1111}" Name="UploadProjectFile"><JsonFileName>/Workflows/UploadProjectFile-AAAA.json</JsonFileName><StateCode>1</StateCode></Workflow>
      <Workflow WorkflowId="{BBBB-2222}" Name="Nightly / cleanup"><JsonFileName>/Workflows/Nightly-BBBB.json</JsonFileName><StateCode>0</StateCode></Workflow>
      <Workflow WorkflowId="{CCCC-3333}" Name="Business rule"><JsonFileName>/Workflows/missing.xaml</JsonFileName></Workflow>
    </Workflows><CanvasApps><CanvasApp><Name>cr_app_1</Name><DisplayName>The App</DisplayName></CanvasApp></CanvasApps></ImportExportXml>"""
    with zipfile.ZipFile(p, "w") as zf:
        zf.writestr("customizations.xml", custom)
        zf.writestr("solution.xml", "<ImportExportXml><SolutionManifest><UniqueName>FullSolution</UniqueName>"
                    '<LocalizedNames><LocalizedName description="Full Solution" languagecode="1033" /></LocalizedNames>'
                    "<Version>1.0.0.1</Version><Managed>0</Managed></SolutionManifest></ImportExportXml>")
        zf.writestr("CanvasApps/cr_app_1_DocumentUri.msapp", app)
        zf.writestr("Workflows/UploadProjectFile-AAAA.json", json.dumps(FLOW_JSON))
        zf.writestr("Workflows/Nightly-BBBB.json", json.dumps({"properties": {"definition": {
            "triggers": {"Recurrence": {"type": "Recurrence"}}, "actions": {}}}}))
        for files in (env_var("cr_Site", "Site", "100000004", "dataset", "https://example.sharepoint.com/sites/x"),
                      env_var("cr_AppSettings", "App Settings", "100000004", "table", "list-guid"),
                      env_var("cr_ApiKey", "API Key", "100000005", value="should-not-appear", secret=True)):
            for name, text in files.items():
                zf.writestr(name, text)
    return p


def test_data_sources_tables_choices_and_flows(full_solution):
    app = ex.list_apps(full_solution)[0]
    ds = ex.read_data_sources(full_solution, app)
    assert [t["name"] for t in ds["tables"]] == ["App Settings", "Ideas"]
    sp = ds["tables"][0]
    assert sp["connector"] == "shared_sharepointonline" and sp["table"] == "list-guid"
    assert {"name": "Name (SettingName)", "internal": "SettingName", "type": "string"} in sp["columns"]
    assert {"name": "ID", "internal": "ID", "type": "integer", "format": "int64", "read_only": True} in sp["columns"]
    dv = ds["tables"][1]
    assert dv["columns"] == [
        {"name": "Created On", "internal": "createdon", "type": "DateTime", "read_only": True},
        {"name": "Title", "internal": "cr_title", "type": "String", "required": True, "primary_name": True}]
    assert ds["choices"] == [{"name": "Status Reason (Ideas)", "table": "Ideas", "column": "statuscode",
                              "options": ["Active", "Inactive"]}]
    flow = next(f for f in ds["flows"] if f["name"] == "UploadProjectFile")
    assert flow["call"] == "UploadProjectFile.Run(ProjectID, EstimateID, {file: ...})"
    assert [i["name"] for i in flow["inputs"]] == ["text", "file", "text_1"]  # api-version is fixed, so left out
    assert flow["inputs"][1]["type"] == {"name": "string", "contentBytes": "base64Binary"}
    assert flow["returns"] == {"link": "string"}
    assert next(f for f in ds["flows"] if f["name"] == "Broken") == {"name": "Broken", "connector": "shared_logicflows"}


def test_environment_variables_hide_secrets(full_solution):
    env = {v["schema_name"]: v for v in ex.read_environment_variables(full_solution)}
    assert env["cr_Site"]["value"].startswith("https://") and env["cr_Site"]["type"] == "Data source"
    assert env["cr_ApiKey"]["type"] == "Secret" and "value" not in env["cr_ApiKey"]


def test_cli_writes_data_sources_by_default_and_flows_on_request(full_solution, tmp_path, capsys):
    out = tmp_path / "app"
    assert ex.main([str(full_solution), "--out", str(out), "--flows"]) == 0
    ds = json.loads((out / "export-catalog.json").read_text())
    assert ds["app"] == "cr_app_1"
    assert ds["tables"][0]["environment_variable"] == "cr_AppSettings"
    assert "should-not-appear" not in (out / "export-catalog.json").read_text()
    index = json.loads((out / "flows" / "index.json").read_text())
    assert [f["file"] for f in index] == ["Nightly_cleanup.json", "UploadProjectFile.json"]
    upload = index[1]
    assert upload["added_to_app"] is True and index[0]["added_to_app"] is False
    assert upload["called_from"] == ["Upload.pa.yaml"] and index[0]["called_from"] == ["Cleanup.pa.yaml"]
    assert upload["state"] == "on" and index[0]["state"] == "off"
    assert [a["name"] for a in upload["actions"]] == ["Compose", "Scope", "Scope > Create_file", "Condition", "Condition > else > Respond"]
    assert upload["actions"][2]["operation"] == "shared_sharepointonline/CreateFile"
    assert upload["returns"] == {"link": "string"}
    assert json.loads((out / "flows" / "UploadProjectFile.json").read_text()) == FLOW_JSON
    captured = capsys.readouterr()
    assert "2 table(s), 2 flow(s) added to the app" in captured.out
    assert "Nightly / cleanup.Run( is in Cleanup.pa.yaml, but no flow by that name is added" in captured.err
    assert "UploadProjectFile.Run(" not in captured.err


def test_cli_no_data_sources_and_flows_need_a_solution(msapp, tmp_path):
    out = tmp_path / "a"
    assert ex.main([str(msapp), "--out", str(out), "--no-catalog"]) == 0
    assert not (out / "export-catalog.json").exists()
    assert ex.main([str(msapp), "--out", str(tmp_path / "b"), "--flows"]) == 2
    assert not (tmp_path / "b").exists()


def test_msapp_without_references_gives_empty_lists(msapp):
    assert ex.read_data_sources(msapp) == {"tables": [], "flows": []}
    assert ex.read_environment_variables(msapp) == []


def test_references_are_copied_unchanged(full_solution, tmp_path):
    out = tmp_path / "app"
    assert ex.main([str(full_solution), "--out", str(out)]) == 0
    copied = (out / "References" / "DataSources.json").read_bytes()
    assert copied == BOM + json.dumps(DATA_SOURCES).encode()  # byte order mark and all
    assert ex.main([str(full_solution), "--out", str(tmp_path / "b"), "--no-studio-files"]) == 0
    assert not (tmp_path / "b" / "References").exists()
    assert (tmp_path / "b" / "export-catalog.json").exists()


def test_references_that_escape_are_refused(tmp_path):
    p = tmp_path / "bad.msapp"
    p.write_bytes(msapp_bytes(extra={"References\\..\\..\\evil.json": b"{}"}))
    with pytest.raises(ex.ExtractError, match="outside the output folder"):
        ex.read_studio_files(p)
    assert ex.main([str(p), "--out", str(tmp_path / "out")]) == 2
    assert not (tmp_path / "out").exists()


def test_studio_top_files_copied_unchanged(full_solution, tmp_path):
    out = tmp_path / "app"
    assert ex.main([str(full_solution), "--out", str(out)]) == 0
    assert json.loads((out / "Properties.json").read_text())["ParserErrorCount"] == 1
    assert json.loads((out / "Header.json").read_text())["DocVersion"] == "1.349"


def test_export_summary(full_solution, tmp_path, capsys):
    out = tmp_path / "app"
    assert ex.main([str(full_solution), "--out", str(out), "--flows", "--split-formulas"]) == 0
    md = (out / "export-summary.md").read_text()
    assert md.startswith("# The App: export summary\n")
    assert "| Solution | Full Solution (`FullSolution`), version 1.0.0.1, unmanaged |" in md
    assert "| Last saved in Studio | 2026-12-03 21:55:19 UTC |" in md
    assert f"by `extract_msapp.py` {ex.__version__}" in md
    assert "(usually when it was downloaded, not exported)" in md
    assert "- Screen size: 1366 x 768, landscape, scale to fit off" in md
    assert "`cr_library`" in md
    assert "- Formula files: `App Formulas.fx`" in md
    assert "| App Settings | shared_sharepointonline | 3 | cr_AppSettings |" in md
    assert "- `UploadProjectFile.Run(ProjectID, EstimateID, {file: ...})` returns link" in md
    assert "1 parser error(s) and 2 binding error(s)" in md
    assert "Nightly / cleanup.Run( is in Cleanup.pa.yaml" in md
    assert "binding error(s)" in capsys.readouterr().err


def test_summary_for_bare_msapp_without_extras(msapp, tmp_path):
    out = tmp_path / "app"
    assert ex.main([str(msapp), "--out", str(out), "--no-catalog", "--no-studio-files"]) == 0
    md = (out / "export-summary.md").read_text()
    assert "| Solution |" not in md and "## Tables" not in md and "## Warnings" not in md
    assert not (out / "Header.json").exists()


# --- where the summary goes -----------------------------------------------------
def test_no_summary(msapp, tmp_path):
    out = tmp_path / "app"
    assert ex.main([str(msapp), "--out", str(out), "--no-summary"]) == 0
    assert not (out / "export-summary.md").exists()


def test_summary_and_no_summary_are_exclusive(msapp, tmp_path):
    with pytest.raises(SystemExit):
        ex.main([str(msapp), "--out", str(tmp_path / "a"), "--no-summary", "--summary", str(tmp_path / "s.md")])


def test_summary_elsewhere_points_back_to_the_app(msapp, tmp_path):
    out, docs = tmp_path / "repo" / "app", tmp_path / "repo" / "docs"
    assert ex.main([str(msapp), "--out", str(out), "--summary", str(docs / "app-export.md")]) == 0
    assert not (out / "export-summary.md").exists()
    md = (docs / "app-export.md").read_text()
    assert "| App folder | `../app/` (file paths below are relative to it) |" in md
    assert "`Home.pa.yaml`" in md
    # An existing folder gets export-summary.md inside it
    assert ex.main([str(msapp), "--out", str(tmp_path / "b"), "--summary", str(docs)]) == 0
    assert (docs / "export-summary.md").exists()


def test_summary_path_is_not_overwritten_without_force(msapp, tmp_path):
    target = tmp_path / "notes.md"
    target.write_text("mine")
    assert ex.main([str(msapp), "--out", str(tmp_path / "a"), "--summary", str(target)]) == 2
    assert target.read_text() == "mine" and not (tmp_path / "a").exists()  # checked before anything is written
    assert ex.main([str(msapp), "--out", str(tmp_path / "b"), "--summary", str(target), "--force"]) == 0
    assert target.read_text().startswith("# Project App: export summary")


def test_summary_path_must_be_markdown_and_not_an_export_file(msapp, tmp_path):
    assert ex.main([str(msapp), "--out", str(tmp_path / "a"), "--summary", str(tmp_path / "x.txt")]) == 2
    out = tmp_path / "b"
    assert ex.main([str(msapp), "--out", str(out), "--split-formulas", "--split", "OnStart=Notes.md",
                    "--summary", str(out / "Notes.md")]) == 2
    assert not out.exists()


# --- a bare .msapp (no solution around it) ---------------------------------------
def test_bare_msapp_flags_flow_calls_without_flows_option(tmp_path, capsys):
    app = tmp_path / "Bare.msapp"
    app.write_bytes(msapp_bytes(extra={
        "References\\DataSources.json": json.dumps(DATA_SOURCES).encode(),
        "Src\\Calls.pa.yaml": (b"Screens:\n  Calls:\n    Properties:\n      OnVisible: |-\n"
                                b"        =UploadProjectFile.Run(1, 2);\n"
                                b"        'Send Report'.Run(\"x\");\n"
                                b"        cmp_Runner.Run(1)\n"
                                b"    Children:\n      - cmp_Runner:\n          Control: CanvasComponent\n"),
    }))
    out = tmp_path / "app"
    assert ex.main([str(app), "--out", str(out)]) == 0
    err = capsys.readouterr().err
    assert "Send Report.Run( is in Calls.pa.yaml, but no flow by that name is added" in err
    assert "UploadProjectFile.Run(" not in err  # added to the app
    assert "cmp_Runner" not in err  # defined in the source, so not a flow
    md = (out / "export-summary.md").read_text()
    assert "This came from an `.msapp`, which holds only the app." in md
    assert "Send Report.Run(" in md
    cat = json.loads((out / "export-catalog.json").read_text())
    assert "environment_variables" not in cat and "environment_variable" not in cat["tables"][0]


def test_run_calls():
    src = {"a.pa.yaml": "=Flow1.Run(); 'It''s A Flow'.Run(); Self.Run(); x.y.Run()",
           "b.pa.yaml": "- Flow1:\n    Control: X\n=Flow2.Run()"}
    assert ex.run_calls(src) == {"It's A Flow": ["a.pa.yaml"], "Flow2": ["b.pa.yaml"]}


# --- robustness: damaged or unusual exports ----------------------------------
def solution_with_flows(tmp_path, workflows, name="Flows_1_0_0_1.zip"):
    """A solution with one app and the given flows: [(Workflow attributes, file name, JSON text)]."""
    p = tmp_path / name
    xml = "".join(f"<Workflow {attrs}><JsonFileName>/Workflows/{fn}</JsonFileName><StateCode>1</StateCode></Workflow>"
                  for attrs, fn, _ in workflows)
    with zipfile.ZipFile(p, "w") as zf:
        zf.writestr("customizations.xml", f"<ImportExportXml><Workflows>{xml}</Workflows></ImportExportXml>")
        zf.writestr("CanvasApps/a_DocumentUri.msapp", msapp_bytes())
        for _, fn, body in workflows:
            zf.writestr(f"Workflows/{fn}", body)
    return p


EMPTY_FLOW = json.dumps({"properties": {"definition": {"triggers": {}, "actions": {}}}})


def test_flow_named_index_keeps_its_file(tmp_path):
    p = solution_with_flows(tmp_path, [('WorkflowId="{A}" Name="index"', "a.json", EMPTY_FLOW),
                                       ('WorkflowId="{B}" Name="Report"', "b.json", EMPTY_FLOW),
                                       ('WorkflowId="{C}" Name="report"', "c.json", EMPTY_FLOW)])
    out = tmp_path / "app"
    assert ex.main([str(p), "--out", str(out), "--flows"]) == 0
    index = json.loads((out / "flows" / "index.json").read_text())
    files = [f["file"] for f in index]
    assert "index.json" not in files and len({f.lower() for f in files}) == 3
    for f in files:
        assert (out / "flows" / f).exists()


def test_flow_without_name_or_object_json(tmp_path):
    p = solution_with_flows(tmp_path, [('WorkflowId="{D1}"', "d.json", EMPTY_FLOW)])
    [flow] = ex.read_solution_flows(p)
    assert flow["summary"]["name"] == "d1"  # falls back to the workflow id
    p = solution_with_flows(tmp_path, [('WorkflowId="{E}" Name="Odd"', "e.json", "[]")], name="Odd.zip")
    with pytest.raises(ex.ExtractError, match="not a flow definition"):
        ex.read_solution_flows(p)


@pytest.mark.parametrize("body", ['[]', '{"DataSources": null}', '{"DataSources": ["x", 3, null]}'])
def test_odd_data_sources_json_is_skipped(tmp_path, body):
    p = tmp_path / "odd.msapp"
    p.write_bytes(msapp_bytes(extra={"References\\DataSources.json": body.encode()}))
    assert ex.read_data_sources(p) == {"tables": [], "flows": []}


def test_switch_default_branch_is_walked():
    actions = {"Switch": {"type": "Switch", "cases": {"Case_1": {"actions": {"A": {"type": "Compose"}}}},
                          "default": {"actions": {"Respond": {"type": "Response", "inputs": {
                              "schema": {"properties": {"ok": {"type": "boolean"}}}}}}}}}
    assert [a["name"] for a in ex._flow_actions(actions)] == [
        "Switch", "Switch > Case_1 > A", "Switch > default > Respond"]
    assert ex._flow_response(actions) == {"ok": "boolean"}


def corrupt_crc(data: bytes, marker: bytes) -> bytes:
    raw = bytearray(data)
    raw[raw.find(marker)] ^= 0xFF
    return bytes(raw)


def stored_msapp():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as zf:
        zf.writestr("Src\\Home.pa.yaml", HOME_YAML)
    return buf.getvalue()


def test_damaged_exports_are_reported_not_tracebacks(tmp_path, capsys):
    bad_crc = tmp_path / "crc.msapp"
    bad_crc.write_bytes(corrupt_crc(stored_msapp(), b"Screens:"))
    with pytest.raises(ex.ExtractError, match="may be damaged"):
        ex.read_src(bad_crc)
    bad_inner = tmp_path / "inner.zip"
    with zipfile.ZipFile(bad_inner, "w") as zf:
        zf.writestr("CanvasApps/a_DocumentUri.msapp", b"not a zip")
    with pytest.raises(ex.ExtractError, match="not a valid .msapp"):
        ex.read_src(bad_inner, ex.list_apps(bad_inner)[0])
    assert ex.main([str(bad_crc), "--out", str(tmp_path / "o")]) == 2
    # The checker reports them as I/O errors (exit 2), not as lint problems (exit 1)
    assert checker.main([str(bad_crc)]) == 2
    assert checker.main([str(bad_inner)]) == 2
    assert "may be damaged" in capsys.readouterr().err


def test_run_calls_ignore_comments_and_strings():
    src = {"a.pa.yaml": '=A.Run(); // B.Run()\n  Notify("see https://x/C.Run(""q"")");\n'
                        '  /* D.Run(\n  */ \'E\'\'s Flow\'.Run()'}
    assert ex.run_calls(src) == {"A": ["a.pa.yaml"], "E's Flow": ["a.pa.yaml"]}
    assert ex.code_only(src["a.pa.yaml"]).count("\n") == src["a.pa.yaml"].count("\n")


def test_called_from_matches_the_warning_check(full_solution, tmp_path):
    out = tmp_path / "app"
    assert ex.main([str(full_solution), "--out", str(out), "--flows"]) == 0
    index = {f["name"]: f for f in json.loads((out / "flows" / "index.json").read_text())}
    assert index["Nightly / cleanup"]["called_from"] == ["Cleanup.pa.yaml"]


@pytest.mark.parametrize("name, quoted", [("Flow1", "Flow1"), ("2ndFlow", "'2ndFlow'"),
                                          ("My Flow", "'My Flow'"), ("Bob's", "'Bob''s'")])
def test_call_quotes_names_that_need_it(name, quoted):
    assert ex._call(name, "Run", []) == f"{quoted}.Run()"


def test_main_opens_the_export_once(full_solution, tmp_path, monkeypatch):
    """One extraction opens the solution once and decompresses the app's .msapp once."""
    opened, decompressed = [], []
    real_init, real_read = zipfile.ZipFile.__init__, zipfile.ZipFile.read

    def init(self, file, *args, **kwargs):
        if not hasattr(file, "read"):
            opened.append(file)
        real_init(self, file, *args, **kwargs)

    def read(self, name, *args, **kwargs):
        entry = name.filename if isinstance(name, zipfile.ZipInfo) else name
        if entry.lower().endswith(".msapp"):
            decompressed.append(entry)
        return real_read(self, name, *args, **kwargs)

    monkeypatch.setattr(zipfile.ZipFile, "__init__", init)
    monkeypatch.setattr(zipfile.ZipFile, "read", read)
    assert ex.main([str(full_solution), "--out", str(tmp_path / "app"), "--flows"]) == 0
    assert len(opened) == 1 and len(decompressed) == 1


def test_export_closes_and_read_functions_still_take_a_path(full_solution):
    with ex.Export(full_solution) as export:
        [app] = ex.list_apps(export)
        assert ex.read_src(export, app) == ex.read_src(full_solution, app)
    assert export.zip.fp is None  # closed on exit


def test_app_with_several_apps_needs_app_name(solution, tmp_path, capsys):
    new = tmp_path / "new.yml"
    new.write_text("Screens:\n  S:\n    Children:\n      - t_A:\n          Control: ModernText@1.0.0\n", encoding="utf-8")
    assert checker.main(["--app", str(solution), str(new)]) == 2
    assert "pick one with --app-name (dop_projectapp_a1, dop_projectappstaging_b2)" in capsys.readouterr().err
    assert checker.main(["--no-a11y", "--app", str(solution), "--app-name", "staging", str(new)]) == 0
    assert checker.main(["--app", str(solution), "--app-name", "projectapp", str(new)]) == 2  # matches both
