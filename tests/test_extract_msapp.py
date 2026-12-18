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
        "App Formulas.fx", "App.pa.yaml", "Components/cmp_Header.pa.yaml", "Home.pa.yaml", "StartScreen.fx"]
    assert "Formulas" not in (out / "App.pa.yaml").read_text()
    assert "left in App.pa.yaml: OnStart" in capsys.readouterr().out


def test_cli_refuses_non_empty_folder_without_force(msapp, tmp_path):
    out = tmp_path / "app"
    out.mkdir()
    (out / "mine.txt").write_text("keep")
    assert ex.main([str(msapp), "--out", str(out)]) == 2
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
    assert "dop_projectapp_a1/Home.pa.yaml" not in out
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
