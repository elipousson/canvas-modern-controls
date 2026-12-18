"""Tests for scripts/app_templates.py and the checker's Templates.json checks.

The Templates.json here is a small hand-made one shaped like Studio's
(UsedTemplates with XML, PcfTemplates with PcfConversions), modelled on the
Baltimore CIP app's export of 2026-12-11.
"""
import importlib.util
import io
import json
import textwrap
import zipfile
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "canvas-modern-controls" / "scripts"


def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


at = load("app_templates")
checker = load("check_canvas_yaml")


def widget(name, version, props, includes=("X", "Y", "Width", "Height", "Visible", "AccessibleLabel")):
    """Template XML like Studio's: <property> for the control's own, includeProperty for common ones."""
    own = "".join(
        f'<property name="{n}" datatype="{dt}" defaultValue="{dv}" direction="{d}"><title>{n}</title></property>'
        for n, (dt, d, dv) in props.items())
    inc = "".join(f'<appMagic:includeProperty name="{n}" />' for n in includes)
    return (f'<widget xmlns="http://openajax.org/metadata" xmlns:appMagic="http://schemas.microsoft.com/appMagic" '
            f'name="{name}" version="{version}"><properties>{own}</properties>'
            f'<appMagic:includeProperties>{inc}</appMagic:includeProperties>'
            f'<appMagic:section><appMagic:property name="Text" /></appMagic:section></widget>')


TEMPLATES = {
    "UsedTemplates": [
        {"Name": "modernText", "Version": "1.0.0",
         "Template": widget("modernText", "1.0.0", {"Text": ("String", "in", "")})},
        {"Name": "modernTextInput", "Version": "1.1.2",
         "Template": widget("modernTextInput", "1.1.2", {
             "Default": ("String", "in", ""), "Placeholder": ("String", "", ""), "Text": ("String", "out", "")})},
        {"Name": "modernButton", "Version": "1.0.0",
         "Template": widget("modernButton", "1.0.0", {
             "Text": ("String", "in", ""),
             "Appearance": ("ButtonAppearance", "in", "%ButtonAppearance.RESERVED%.Primary")})},
        {"Name": "modernBadge", "Version": "1.0.0",
         "Template": widget("modernBadge", "1.0.0", {"Appearance": ("BadgeAppearance", "in", "")})},
        {"Name": "modernCombobox", "Version": "1.1.2",
         "Template": widget("modernCombobox", "1.1.2", {"ItemDisplayText": ("string", "", ""),
                                                        "Items": ("Array", "", "")})},
        {"Name": "icon", "Version": "2.5.0", "Template": widget("icon", "2.5.0", {"Icon": ("Icon", "", "")})},
        {"Name": "PowerAppsOneGridTemplate_dataField", "Version": "1.5.0",
         "Template": widget("dataField", "1.5.0", {"FieldName": ("String", "", "")})},
        {"Name": "broken", "Version": "1.0.0", "Template": "<widget"},
    ],
    "PcfTemplates": [
        {"Name": "PowerAppsOneGrid", "Version": "1.0.278",
         "PcfConversions": [{"From": "1.0.183", "To": "1.0.184",
                             "Action": [{"Name": "DefaultSelectedItems", "Type": "remove"}]}]},
        {"Name": "PowerApps_CoreControls_Toolbar", "Version": "2.0.5", "PcfConversions": []},
        {"Name": "Microsoft_CoreControls_Button", "Version": "1.5.13", "PcfConversions": []},
    ],
    "ComponentTemplates": [],
}


@pytest.fixture
def tfile(tmp_path):
    p = tmp_path / "Templates.json"
    p.write_text(json.dumps(TEMPLATES), encoding="utf-8")
    return p


def screen(body):
    return "Screens:\n  S:\n    Children:\n" + textwrap.indent(textwrap.dedent(body).strip("\n"), "      ") + "\n"


def run(tmp_path, tfile, body, *flags):
    f = tmp_path / "new.yml"
    f.write_text(screen(body), encoding="utf-8")
    code = checker.main(["--no-a11y", "--no-notes", "--templates", str(tfile), *flags, str(f)])
    return code


# --- parsing ---------------------------------------------------------------------
def test_reads_properties_directions_and_types(tfile):
    t = at.read_templates_file(tfile)
    ti = t["moderntextinput"]
    assert (ti.name, ti.version) == ("modernTextInput", "1.1.2")
    assert ti.props["Text"].direction == "out" and ti.props["Default"].direction == "in"
    assert {"X", "AccessibleLabel", "Placeholder"} <= set(ti.props)
    assert t["modernbutton"].props["Appearance"].datatype == "ButtonAppearance"


def test_names_map_to_yaml_controls(tfile):
    t = at.read_templates_file(tfile)
    assert at.control_key("Classic/Icon@2.5.0") == "icon" and "icon" in t
    assert t["table"].name == "PowerAppsOneGrid" and t["table"].props is None
    assert t["table"].conversions[0]["To"] == "1.0.184"
    assert t["tabledatafield"].version == "1.5.0"
    assert t["toolbar"].version == "2.0.5"
    assert t["broken"].props is None  # bad XML: version only
    assert "button" not in t  # Microsoft_CoreControls_Button is not Classic/Button or Button@0.0.x


def test_enum_types_exclude_plain_types(tfile):
    a = at.load_app_templates(tfile)
    assert {"ButtonAppearance", "BadgeAppearance", "Icon"} <= a.enums
    assert not {"String", "string", "Array"} & a.enums


def test_cli_summary(tfile, capsys):
    assert at.main([str(tfile)]) == 0
    out = capsys.readouterr().out
    assert "modernTextInput@1.1.2 (" in out and "PowerAppsOneGrid@1.0.278 (PCF, 1 conversion step(s))" in out
    assert at.main([]) == 2


# --- checker -----------------------------------------------------------------------
def test_unknown_property_output_and_wrong_enum(tmp_path, tfile, capsys):
    assert run(tmp_path, tfile, """
        - txt_A:
            Control: ModernTextInput@1.1.2
            Properties:
              Text: ="Preset"
              Tooltip: ="x"
        - btn_A:
            Control: ModernButton@1.0.0
            Properties:
              Appearance: =BadgeAppearance.Filled
        """) == 1
    out = capsys.readouterr().out
    assert "Text is an output of modernTextInput@1.1.2" in out
    assert "Tooltip isn't a property of modernTextInput@1.1.2" in out
    assert "Appearance takes ButtonAppearance values in modernButton@1.0.0, not BadgeAppearance" in out


def test_valid_yaml_passes(tmp_path, tfile, capsys):
    assert run(tmp_path, tfile, """
        - btn_A:
            Control: ModernButton@1.0.0
            Properties:
              Text: ="Go"
              Appearance: =ButtonAppearance.Primary
              FillPortions: =1
              LayoutMinWidth: =100
              AlignInContainer: =AlignInContainer.Start
        - cmb_A:
            Control: ModernCombobox@1.1.2
            Properties:
              Items: =cmp_Lookup.Items
              ItemDisplayText: =ThisItem.Value
        - tbl_A:
            Control: Table@1.0.278
            Children:
              - col_A:
                  Control: TableDataField@1.5.0
                  Properties:
                    HeaderText: ="Name"
        - cmp_A:
            Control: CanvasComponent
            ComponentName: cmp_Lookup
            Properties:
              Anything: =1
        """) == 0
    out = capsys.readouterr().out
    assert "isn't a property" not in out and "0 problem(s)" in out


def test_hand_rules_are_not_doubled(tmp_path, tfile, capsys):
    run(tmp_path, tfile, """
        - txt_A:
            Control: ModernTextInput@1.1.2
            Properties:
              HintText: ="x"
              FontColor: =Color.Red
        """)
    out = capsys.readouterr().out
    assert out.count("HintText") == 1 and out.count("FontColor") == 1


def test_found_in_extracted_folder(tmp_path, capsys):
    app = tmp_path / "app"
    (app / "References").mkdir(parents=True)
    (app / "References" / "Templates.json").write_text(json.dumps(TEMPLATES), encoding="utf-8")
    (app / "Home.pa.yaml").write_text(screen("""
        - lbl_A:
            Control: ModernText@1.0.0
            Properties:
              Tooltip: ="x"
        """), encoding="utf-8")
    assert checker.main(["--no-a11y", "--no-notes", str(app)]) == 1
    captured = capsys.readouterr()
    assert "checking controls against the app's templates" in captured.err
    assert "Tooltip isn't a property of modernText@1.0.0" in captured.out


def test_no_templates_means_no_template_checks(tmp_path, capsys):
    f = tmp_path / "x.yml"
    f.write_text(screen("- lbl_A:\n    Control: ModernText@1.0.0\n    Properties:\n      Whatever: =1"), encoding="utf-8")
    assert checker.main(["--no-a11y", "--no-notes", str(f)]) == 0
    assert "templates" not in capsys.readouterr().err


def test_bad_templates_file_is_skipped_with_a_message(tmp_path, capsys):
    bad = tmp_path / "Templates.json"
    bad.write_text("{not json", encoding="utf-8")
    assert run(tmp_path, bad, "- lbl_A:\n    Control: ModernText@1.0.0\n    Properties:\n      Text: =\"\"") == 0
    assert "template checks skipped" in capsys.readouterr().err


def msapp_with_templates(src: dict[str, str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for rel, text in src.items():
            zf.writestr(f"Src\\{rel}", text)
        zf.writestr("References\\Templates.json", b"\xef\xbb\xbf" + json.dumps(TEMPLATES).encode())
        zf.writestr("Header.json", "{}")
    return buf.getvalue()


def test_export_templates_are_used_automatically_and_with_app(tmp_path, capsys):
    good = screen("- lbl_A:\n    Control: ModernText@1.0.0\n    Properties:\n      Text: =\"hi\"")
    p = tmp_path / "Project.msapp"
    p.write_bytes(msapp_with_templates({"Home.pa.yaml": good, "App.pa.yaml": "App:\n  Properties: {}\n"}))
    assert checker.main(["--no-a11y", "--no-notes", str(p)]) == 0
    assert "checking controls against the app's templates (the export)" in capsys.readouterr().err

    new = tmp_path / "new.yml"
    new.write_text(screen("- txt_A:\n    Control: ModernTextInput@1.1.2\n    Properties:\n      Text: =\"x\""),
                   encoding="utf-8")
    assert checker.main(["--no-a11y", "--no-notes", "--app", str(p), str(new)]) == 1
    assert "Text is an output of modernTextInput@1.1.2" in capsys.readouterr().out


# --- versions from the templates ------------------------------------------------------
def test_template_version_wins_over_yaml(tmp_path, tfile, capsys):
    """The folder's YAML agrees with itself, but not with the app's template: repo drift."""
    assert run(tmp_path, tfile, """
        - lbl_A:
            Control: ModernText@1.0.2
            Properties:
              Text: ="a"
        - lbl_B:
            Control: ModernText@1.0.2
            Properties:
              Text: ="b"
        """) == 1
    out = capsys.readouterr().out
    assert out.count("but the app's template is ModernText@1.0.0 (Templates.json)") == 2
    assert "mostly uses" not in out


def test_app_versions_come_from_templates_even_for_types_no_yaml_uses(tmp_path, capsys):
    """The app's YAML has no icon, but its Templates.json has icon@2.5.0."""
    p = tmp_path / "Project.msapp"
    p.write_bytes(msapp_with_templates({
        "Home.pa.yaml": screen("- lbl_A:\n    Control: ModernText@1.0.0\n    Properties:\n      Text: =\"hi\""),
    }))
    new = tmp_path / "new.yml"
    new.write_text(screen("- lbl_N:\n    Control: ModernText@1.0.0\n    Properties:\n      Text: =\"hi\"\n"
                          "- ico_N:\n    Control: Classic/Icon@2.6.0\n"
                          "- btn_N:\n    Control: ModernButton@1.0.0\n    Properties:\n      Text: =\"Go\""),
                   encoding="utf-8")
    assert checker.main(["--no-a11y", "--app", str(p), str(new)]) == 1
    out = capsys.readouterr().out
    assert "Classic/Icon@2.6.0, but the app's template is Classic/Icon@2.5.0" in out
    assert "ModernText@1.0.0, but" not in out and "ModernButton@1.0.0, but" not in out
    assert "note:" not in out.replace("update note(s)", "")  # the app's versions aren't the snippet's to update
