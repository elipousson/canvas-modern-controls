"""Tests for scripts/export_sync.py and extract_msapp.py's sync of an existing folder."""
import importlib.util
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "canvas-modern-controls" / "scripts"


def load(name):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


sync = load("export_sync")
ex = load("extract_msapp")

HEADER = ("# ************************************************************************************************\n"
          "# Warning: YAML source code for Canvas Apps should only be used to review changes made within Power Apps Studio.\n"
          "# \n")
APP = HEADER + "App:\n  Properties:\n    Formulas: =fxTwo = 1 + 1;\n    Theme: =PowerAppsTheme\n"
HOME = HEADER + """Screens:
  Home:
    Properties:
      Fill: =RGBA(255, 255, 255, 1)
    Children:
      - txt_Title:
          Control: ModernText@1.0.0
          Properties:
            Text: ="Projects"
            X: =10
      - btn_Save:
          Control: ModernButton@1.0.0
          Properties:
            Text: ="Save"
            OnSelect: =SubmitForm(frm_Project)
"""
NAV = HEADER + "ComponentDefinitions:\n  Navigation Sidebar:\n    DefinitionType: CanvasComponent\n    Properties:\n      Fill: =Color.White\n"
PLACEHOLDER = HEADER + "ComponentDefinitions:\n  Component1:\n    DefinitionType: CanvasComponent\n"


def msapp(path, files=None):
    entries = {"Src\\App.pa.yaml": APP, "Src\\Home.pa.yaml": HOME,
               "Src\\Components\\Navigation Sidebar.pa.yaml": NAV,
               "Src\\Components\\Component1.pa.yaml": PLACEHOLDER, "Header.json": "{}"}
    entries.update(files or {})
    with zipfile.ZipFile(path, "w") as zf:
        for name, text in entries.items():
            if text is not None:
                zf.writestr(name, text)
    return path


def run(*args):
    return ex.main([str(a) for a in args])


@pytest.fixture
def app_dir(tmp_path):
    """An app folder extracted from the export once, with formulas split."""
    export = msapp(tmp_path / "App.msapp")
    out = tmp_path / "app"
    assert run(export, "--out", out, "--split-formulas", "--no-summary") == 0
    return out


# --- text helpers ---------------------------------------------------------------
def test_studio_header_is_dropped_and_own_comments_are_not():
    assert sync.strip_studio_header(HOME).startswith("Screens:")
    mine = "# my note\nScreens: {}\n"
    assert sync.strip_studio_header(mine) == mine


def test_normalize_fx_ignores_whitespace_outside_strings_and_trailing_semicolon():
    assert sync.normalize_fx('=If(x,\n   "a  b",  y);') == sync.normalize_fx('=If(x, "a  b", y)')
    assert sync.normalize_fx('="a  b"') != sync.normalize_fx('="a b"')


# --- property comparison ----------------------------------------------------------
def body(text):
    return sync.strip_studio_header(text)


def test_formatting_only_is_not_a_change():
    reformatted = body(HOME).replace('Text: ="Projects"', "Text: |-\n              =\"Projects\"")
    assert not sync.has_real_changes(sync.diff_yaml(body(HOME), reformatted, {}))


def test_changed_added_and_removed_properties():
    new = body(HOME).replace('="Save"', '="Save project"').replace("      Fill: =RGBA(255, 255, 255, 1)\n", "")
    new = new.replace("            X: =10\n", "            X: =10\n            Y: =5\n")
    changes = {(c.change, c.control, c.prop) for c in sync.diff_yaml(body(HOME), new, {})}
    assert ("changed", "btn_Save", "Properties > Text") in changes
    assert ("removed", "Home", "Properties > Fill") in changes
    assert ("added", "txt_Title", "Properties > Y") in changes


def test_removed_default_is_not_counted():
    defaults = sync.merge_defaults(sync.STUDIO_DEFAULTS)
    new = body(HOME).replace("            X: =10\n", "")
    old = body(HOME).replace("X: =10", "X: =0")
    changes = sync.diff_yaml(old, new, defaults)
    assert [c.change for c in changes] == ["default"]
    assert not sync.has_real_changes(changes)


def test_settings_and_template_defaults_are_merged():
    defaults = sync.merge_defaults(sync.STUDIO_DEFAULTS, {"modernbutton": {"Width": ["=96"]}},
                                   {"ModernButton": {"Height": "=40"}})
    assert "=96" in defaults["modernbutton"]["Width"] and "=40" in defaults["modernbutton"]["Height"]


def test_renamed_control_is_found():
    new = body(HOME).replace("btn_Save:", "btn_Save_1:")
    changes = sync.diff_yaml(body(HOME), new, {})
    assert [(c.change, c.old, c.new) for c in changes] == [("renamed", "btn_Save", "btn_Save_1")]


def test_version_upgrade_and_blank_formula_are_described():
    new = body(HOME).replace("ModernText@1.0.0", "ModernText@1.0.2").replace(
        "OnSelect: =SubmitForm(frm_Project)", "OnSelect: =")
    lines = sync.describe_changes(sync.diff_yaml(body(HOME), new, {}))
    assert "upgraded ModernText@1.0.0 -> @1.0.2 (1 control)" in lines
    assert any("btn_Save.OnSelect" in ln and "check in Studio" in ln for ln in lines)


def test_invalid_yaml_counts_as_changed():
    assert sync.diff_yaml("Screens: [", body(HOME), {}) is None
    assert sync.has_real_changes(None)


def test_choose_file_prefers_the_file_that_defines_the_name():
    index = {"Navigation Sidebar": "cmp_NavigationSidebar.yml", "ReviewPanel": "cmp_ReviewPanel.yml"}
    assert sync.choose_file("Navigation Sidebar", "Components/Navigation Sidebar.pa.yaml", index, {}) \
        == "cmp_NavigationSidebar.yml"
    assert sync.choose_file("review_panel", "x.pa.yaml", index, {}) == "cmp_ReviewPanel.yml"
    assert sync.choose_file("New Screen", "New Screen.pa.yaml", index, {"New Screen": "screens/new.pa.yaml"}) \
        == "screens/new.pa.yaml"
    assert sync.choose_file("Other", "Other.pa.yaml", index, {}) == "Other.pa.yaml"


# --- settings ---------------------------------------------------------------------
def test_settings_are_checked(tmp_path):
    (tmp_path / sync.SETTINGS_FILE).write_text("app: x\nsplits: {}\n")
    with pytest.raises(sync.SyncError, match="unknown setting"):
        sync.read_settings(tmp_path)
    (tmp_path / sync.SETTINGS_FILE).write_text("split:\n  Formulas: ../escape.fx\n")
    with pytest.raises(sync.SyncError, match="plain file name"):
        sync.read_settings(tmp_path)
    (tmp_path / sync.SETTINGS_FILE).write_text("file_names:\n  Home: /etc/home.yml\n")
    with pytest.raises(sync.SyncError, match="relative path"):
        sync.read_settings(tmp_path)
    assert sync.read_settings(tmp_path / "missing") == {}


def test_bad_settings_exit_2(app_dir, tmp_path, capsys):
    (app_dir / sync.SETTINGS_FILE).write_text("ignore: Home\n")
    assert run(tmp_path / "App.msapp", "--out", app_dir) == 2
    assert "ignore must be a list" in capsys.readouterr().err


# --- the command line ---------------------------------------------------------------
def test_first_extraction_writes_settings_and_skips_placeholders(app_dir):
    files = sorted(p.relative_to(app_dir).as_posix() for p in app_dir.rglob("*") if p.is_file())
    assert files == ["App Formulas.fx", "App.pa.yaml", "Components/Navigation Sidebar.pa.yaml", "Header.json",
                     "Home.pa.yaml", "export-catalog.json", "export-settings.yaml"]
    settings = sync.read_settings(app_dir)
    assert settings["app"] == "App" and settings["split"] == {"Formulas": "App Formulas.fx"}
    assert (app_dir / "Home.pa.yaml").read_text().startswith("Screens:")


def test_rerun_with_no_changes_writes_nothing(app_dir, tmp_path, capsys):
    capsys.readouterr()
    assert run(tmp_path / "App.msapp", "--out", app_dir) == 0
    out = capsys.readouterr().out
    assert "0 changed, 0 new, 0 formatting only, 4 unchanged, 0 local-only" in out
    assert "Dry run" in out


def test_changes_are_reported_then_applied_keeping_own_comments(app_dir, tmp_path, capsys):
    home = app_dir / "Home.pa.yaml"
    home.write_text("# Notes kept by hand\n" + home.read_text())
    (app_dir / "Old.pa.yaml").write_text("Screens:\n  Old:\n    Properties:\n      Fill: =Color.Red\n")
    export = msapp(tmp_path / "App2.msapp", {"Src\\Home.pa.yaml": HOME.replace('="Save"', '="Save project"'),
                                             "Src\\New.pa.yaml": HEADER + "Screens:\n  New:\n    Properties: {}\n"})
    capsys.readouterr()
    assert run(export, "--out", app_dir) == 0
    out = capsys.readouterr().out
    assert "changed     Home.pa.yaml" in out and 'btn_Save.Text: ="Save" -> ="Save project"' in out
    assert "new         New.pa.yaml" in out and "local-only  Old.pa.yaml" in out
    assert '="Save"' in home.read_text()  # the dry run wrote nothing
    assert run(export, "--out", app_dir, "--apply", "--yes") == 0
    text = home.read_text()
    assert text.startswith("# Notes kept by hand\nScreens:") and '="Save project"' in text
    assert (app_dir / "New.pa.yaml").exists() and (app_dir / "Old.pa.yaml").exists()


def test_renamed_local_file_keeps_its_name(app_dir, tmp_path):
    nav = app_dir / "Components" / "Navigation Sidebar.pa.yaml"
    nav.rename(app_dir / "cmp_NavigationSidebar.yml")
    export = msapp(tmp_path / "App2.msapp", {
        "Src\\Components\\Navigation Sidebar.pa.yaml": NAV.replace("Color.White", "Color.Black")})
    assert run(export, "--out", app_dir, "--apply", "--yes") == 0
    assert "Color.Black" in (app_dir / "cmp_NavigationSidebar.yml").read_text()
    assert not nav.exists()


def test_settings_pick_the_app_and_ignore_screens(tmp_path, capsys):
    solution = tmp_path / "Solution.zip"
    one, two = msapp(tmp_path / "a.msapp"), msapp(tmp_path / "b.msapp", {"Src\\Home.pa.yaml": HOME.replace("Projects", "B")})
    with zipfile.ZipFile(solution, "w") as zf:
        zf.writestr("customizations.xml", "<ImportExportXml><CanvasApps>"
                    "<CanvasApp><Name>dop_a_1</Name><DisplayName>A</DisplayName></CanvasApp>"
                    "<CanvasApp><Name>dop_b_2</Name><DisplayName>B</DisplayName></CanvasApp>"
                    "</CanvasApps></ImportExportXml>")
        zf.writestr("CanvasApps/dop_a_1_DocumentUri.msapp", one.read_bytes())
        zf.writestr("CanvasApps/dop_b_2_DocumentUri.msapp", two.read_bytes())
    out = tmp_path / "b"
    assert run(solution, "--out", out, "--app", "dop_b_2", "--no-summary") == 0
    (out / sync.SETTINGS_FILE).write_text("app: dop_b_2\nignore:\n  - Home\n")
    (out / "Home.pa.yaml").write_text("Screens:\n  Home:\n    Properties: {}\n")
    capsys.readouterr()
    assert run(solution, "--out", out, "--no-summary") == 0  # no --app needed
    printed = capsys.readouterr().out
    assert "B (dop_b_2)" in printed and "Home.pa.yaml" not in printed


def test_apply_without_a_terminal_needs_yes(app_dir, tmp_path, capsys, monkeypatch):
    export = msapp(tmp_path / "App2.msapp", {"Src\\Home.pa.yaml": HOME.replace("Projects", "Items")})
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False, raising=False)
    assert run(export, "--out", app_dir, "--apply") == 2
    assert "pass --yes" in capsys.readouterr().err


def test_apply_asks_for_each_file(app_dir, tmp_path, monkeypatch):
    export = msapp(tmp_path / "App2.msapp", {"Src\\Home.pa.yaml": HOME.replace("Projects", "Items"),
                                             "Src\\New.pa.yaml": HEADER + "Screens:\n  New:\n    Properties: {}\n"})
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True, raising=False)
    answers = iter(["n", "y"])  # changed files come first: Home, then New
    monkeypatch.setattr("builtins.input", lambda prompt: next(answers))
    assert run(export, "--out", app_dir, "--apply") == 0
    assert "Projects" in (app_dir / "Home.pa.yaml").read_text()
    assert (app_dir / "New.pa.yaml").exists()


def test_formatting_only_files_are_written_only_when_asked(app_dir, tmp_path):
    reformatted = HOME.replace('Text: ="Projects"', 'Text: |-\n              ="Projects"')
    export = msapp(tmp_path / "App2.msapp", {"Src\\Home.pa.yaml": reformatted})
    assert run(export, "--out", app_dir, "--apply", "--yes") == 0
    assert "|-" not in (app_dir / "Home.pa.yaml").read_text()
    assert run(export, "--out", app_dir, "--apply", "--yes", "--include-format") == 0
    assert "|-" in (app_dir / "Home.pa.yaml").read_text()


@pytest.mark.skipif(subprocess.run(["git", "--version"], capture_output=True).returncode != 0, reason="no git")
def test_uncommitted_changes_stop_apply_unless_force(app_dir, tmp_path, capsys):
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
    subprocess.run(["git", "init", "-q"], cwd=app_dir, check=True)
    subprocess.run([*git, "add", "-A"], cwd=app_dir, check=True)
    subprocess.run([*git, "commit", "-qm", "app"], cwd=app_dir, check=True)
    (app_dir / "Home.pa.yaml").write_text((app_dir / "Home.pa.yaml").read_text() + "# edited\n")
    export = msapp(tmp_path / "App2.msapp", {"Src\\Home.pa.yaml": HOME.replace("Projects", "Items")})
    assert run(export, "--out", app_dir, "--apply", "--yes") == 1
    assert "uncommitted changes" in capsys.readouterr().out
    assert run(export, "--out", app_dir, "--force") == 0
    assert "Items" in (app_dir / "Home.pa.yaml").read_text()


def test_flows_setting_writes_flows_outside_the_folder(tmp_path):
    flow = '{"properties": {"definition": {"triggers": {}, "actions": {}}}}'
    solution = tmp_path / "Solution.zip"
    with zipfile.ZipFile(solution, "w") as zf:
        zf.writestr("customizations.xml", "<ImportExportXml><CanvasApps><CanvasApp><Name>dop_a_1</Name>"
                    "<DisplayName>A</DisplayName></CanvasApp></CanvasApps><Workflows>"
                    "<Workflow Name='Notify' WorkflowId='{11111111-1111-1111-1111-111111111111}'>"
                    "<JsonFileName>/Workflows/Notify-11111111-1111-1111-1111-111111111111.json</JsonFileName>"
                    "<Category>5</Category><StateCode>1</StateCode></Workflow></Workflows></ImportExportXml>")
        zf.writestr("CanvasApps/dop_a_1_DocumentUri.msapp", msapp(tmp_path / "a.msapp").read_bytes())
        zf.writestr("Workflows/Notify-11111111-1111-1111-1111-111111111111.json", flow)
    out = tmp_path / "repo" / "app"
    assert run(solution, "--out", out, "--no-summary") == 0
    (out / sync.SETTINGS_FILE).write_text("app: dop_a_1\nflows: ../flows\n")
    assert run(solution, "--out", out, "--no-summary", "--apply", "--yes") == 0
    assert (tmp_path / "repo" / "flows" / "index.json").exists()
    assert not (out / "flows").exists()
