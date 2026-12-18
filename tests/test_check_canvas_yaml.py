"""Tests for skills/canvas-modern-controls/scripts/check_canvas_yaml.py.

Each rule gets a minimal screen that triggers it. Run: python3 -m pytest tests
"""
import importlib.util
import textwrap
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[1] / "skills" / "canvas-modern-controls"
spec = importlib.util.spec_from_file_location("checker", SKILL / "scripts" / "check_canvas_yaml.py")
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


def screen(*controls: str) -> str:
    """A one-screen app whose Children are the given control snippets (4-space indented)."""
    body = "\n".join(textwrap.indent(textwrap.dedent(c).strip("\n"), "      ") for c in controls)
    return f"Screens:\n  S:\n    Children:\n{body}\n"


def run(tmp_path, text, name="s.yml"):
    f = tmp_path / name
    f.write_text(text, encoding="utf-8")
    ctx = checker.Context([f])
    return checker.check_file(f, ctx)


def messages(findings, severity):
    return [m for _, s, m in findings if s == severity]


def one(snippet):
    return screen(snippet)


@pytest.mark.parametrize("control", ["Label@2.5.1", "Form@2.4.4", "Classic/Icon@2.5.0", "Rectangle@2.3.0"])
def test_classic_controls_are_problems(tmp_path, control):
    f = run(tmp_path, one(f"- x_A:\n    Control: {control}"))
    assert any("classic control" in m for m in messages(f, "problem"))


def test_header_and_table_are_not_classic(tmp_path):
    f = run(tmp_path, one("- h_A:\n    Control: Header@0.0.44\n- t_A:\n    Control: Table@1.0.278"))
    assert not messages(f, "problem")


def test_previous_version_is_note_not_problem(tmp_path):
    f = run(tmp_path, one("- t_A:\n    Control: Text@0.0.51\n    Properties:\n      Text: =\"x\""))
    assert messages(f, "note") and not messages(f, "problem")


def test_old_property_name_on_modern_control(tmp_path):
    f = run(tmp_path, one("- t_A:\n    Control: ModernText@1.0.0\n    Properties:\n      FontColor: =Black"))
    assert any("FontColor" in m for m in messages(f, "problem"))


def test_textinput_hinttext_but_numberinput_ok(tmp_path):
    f = run(tmp_path, one(
        "- a_A:\n    Control: ModernTextInput@1.1.2\n    Properties:\n      HintText: =\"x\"\n"
        "- n_A:\n    Control: ModernNumberInput@1.1.2\n    Properties:\n      HintText: =\"x\""))
    assert len([m for m in messages(f, "problem") if "HintText" in m]) == 1


def test_layout_property_on_manual_layout_only(tmp_path):
    f = run(tmp_path, one(
        "- g_A:\n    Control: GroupContainer@1.5.0\n    Variant: ManualLayout\n    Properties:\n      LayoutGap: =8\n"
        "- g_B:\n    Control: GroupContainer@1.5.0\n    Variant: AutoLayout\n    Properties:\n      LayoutGap: =8"))
    assert [m for m in messages(f, "problem") if "ManualLayout" in m] and len(messages(f, "problem")) == 1


def test_self_reference(tmp_path):
    f = run(tmp_path, one("- g_A:\n    Control: GroupContainer@1.5.0\n    Properties:\n      Height: =Self.Height"))
    assert any("circular" in m for m in messages(f, "problem"))


def test_tablist_default_must_be_record(tmp_path):
    bad = one("- t_A:\n    Control: ModernTabList@1.0.2\n    Properties:\n      Default: =\"Details\"")
    good = one("- t_A:\n    Control: ModernTabList@1.0.2\n    Properties:\n      Default: |-\n        ={Value: \"Details\"}")
    assert any("record" in m for m in messages(run(tmp_path, bad), "problem"))
    assert not any("record" in m for m in messages(run(tmp_path, good, "g.yml"), "problem"))


def test_unknown_fluent_icon(tmp_path):
    f = run(tmp_path, one("- b_A:\n    Control: ModernButton@1.0.0\n    Properties:\n      Icon: =\"NopeNotAnIcon\""))
    assert any("FluentIcon" in m for m in messages(f, "problem"))


def test_plain_formula_with_colon_is_pa1001(tmp_path):
    f = run(tmp_path, one("- b_A:\n    Control: ModernButton@1.0.0\n    Properties:\n      Items: =[{Value: \"x\"}]"))
    assert any("PA1001" in m for m in messages(f, "problem"))


def test_plain_formula_with_hash_comment(tmp_path):
    f = run(tmp_path, one("- b_A:\n    Control: ModernButton@1.0.0\n    Properties:\n      Text: =Concatenate(a) #oops"))
    assert any("' #'" in m for m in messages(f, "problem"))


def test_component_rules(tmp_path):
    text = textwrap.dedent("""\
        ComponentDefinitions:
          cmp_A:
            CustomProperties:
              OnDone:
                PropertyKind: Event
                Default: =
            Children:
              - lbl_X:
                  Control: ModernText@1.0.0
                  Properties:
                    Text: =locName
        """)
    f = run(tmp_path, text)
    msgs = messages(f, "problem")
    assert any("PA2231" in m for m in msgs) and any("UpdateContext/loc*" in m for m in msgs)


def test_studio_exported_event_default_is_a_warning_not_a_problem(tmp_path):
    text = textwrap.dedent("""\
        ComponentDefinitions:
          cmp_A:
            CustomProperties:
              OnDone:
                PropertyKind: Event
                ReturnType: None
                Default: =
              Count:
                PropertyKind: Input
                Default: =
            Children: []
        """)
    f = run(tmp_path, text)
    assert not any("OnDone" in m for m in messages(f, "problem"))
    assert any("OnDone" in m and "PA2231" in m for m in messages(f, "warn"))
    assert any("Count" in m and "PA2231" in m for m in messages(f, "problem"))


def test_classic_button_out_of_tab_order_is_flagged(tmp_path):
    f = run(tmp_path, one("- btn_A:\n    Control: Classic/Button@2.2.0\n    Properties:\n      Text: =\"Go\"\n      TabIndex: =-1"))
    assert any("Missing tab stop" in m for m in messages(f, "a11y"))


def test_classic_button_without_label_is_not_asked_for_one(tmp_path):
    f = run(tmp_path, one("- btn_A:\n    Control: Classic/Button@2.2.0\n    Properties:\n      Text: =\"\""))
    assert not any("accessible label" in m for m in messages(f, "a11y"))


def test_classic_child_in_gallery(tmp_path):
    f = run(tmp_path, one("- gal_A:\n    Control: Gallery@2.15.0\n    Children:\n      - lbl_A:\n          Control: Label@2.5.1"))
    assert any("gallery template" in m for m in messages(f, "problem"))


def test_lint_warnings(tmp_path):
    f = run(tmp_path, one(
        "- b_A:\n    Control: ModernButton@1.0.0\n    Properties:\n      AccessibleLabel: =Self.Text\n"
        "      OnSelect: |-\n        =ForAll(Items, Patch(Src, ThisItem, {A: 1}));\n        Set(n, CountRows(gal_A.AllItems))"))
    w = messages(f, "warn")
    assert any("ForAll" in m for m in w) and any("AllItemsCount" in m for m in w)


def test_forall_mutator_in_string_or_first_arg_is_ignored():
    assert not checker.has_mutating_forall(checker.strip_formula('ForAll(Filter(Src, Patch = 1), Notify("Patch(x)"))'))
    assert checker.has_mutating_forall('ForAll(Items, Collect(c, ThisItem))')


def test_cross_file_reference(tmp_path):
    (tmp_path / "other.yml").write_text(screen("- btn_Elsewhere:\n    Control: ModernButton@1.0.0"), encoding="utf-8")
    mine = tmp_path / "mine.yml"
    mine.write_text(screen("- btn_Mine:\n    Control: ModernButton@1.0.0\n    Properties:\n      Text: =btn_Elsewhere.Text"), encoding="utf-8")
    f = checker.check_file(mine, checker.Context([mine]))
    assert any("btn_Elsewhere" in m for m in messages(f, "warn"))


def test_accessibility_rules(tmp_path):
    f = run(tmp_path, one(
        "- b_A:\n    Control: ModernButton@1.0.0\n"
        "- b_B:\n    Control: ModernButton@1.0.0\n    Properties:\n      AccessibleLabel: =Self.Text\n      TabIndex: =3\n      FocusedBorderThickness: =0\n"
        "- i_A:\n    Control: ModernIcon@1.1.1\n    Properties:\n      AccessibleLabel: =\"x\"\n"
        "- t_A:\n    Control: ModernText@1.0.0\n    Properties:\n      Text: =\"hi\"\n      AccessibleLabel: =Self.Text\n      OnSelect: =Back()"))
    a = messages(f, "a11y")
    for expected in ("Missing accessible label", "above 0", "Focus isn't showing", "decorative", "not keyboard reachable"):
        assert any(expected in m for m in a), expected
    assert not messages(f, "problem")


def test_text_without_text_needs_no_label(tmp_path):
    f = run(tmp_path, one("- t_A:\n    Control: ModernText@1.0.0\n    Properties:\n      Text: =\"\""))
    assert not messages(f, "a11y")


def test_unreadable_file_is_a_problem_not_a_crash(tmp_path):
    bad = tmp_path / "bad.yml"
    bad.write_bytes(b"\xff\xfe nope")
    assert any("cannot read" in m for m in messages(checker.check_file(bad, checker.Context([bad])), "problem"))


def test_empty_file_is_clean(tmp_path):
    assert run(tmp_path, "") == []


def test_fragment_list_is_checked(tmp_path):
    f = run(tmp_path, "- x_A:\n    Control: Label@2.5.1\n")
    assert messages(f, "problem")


# --- command line ---------------------------------------------------------
def test_main_recurses_and_exit_codes(tmp_path, capsys):
    deep = tmp_path / "a" / "b"
    deep.mkdir(parents=True)
    (deep / "x.yml").write_text(one("- x_A:\n    Control: Label@2.5.1"), encoding="utf-8")
    assert checker.main([str(tmp_path)]) == 1
    assert "1 file(s) checked" in capsys.readouterr().out
    (deep / "x.yml").write_text(one("- x_A:\n    Control: ModernText@1.0.0\n    Properties:\n      Text: =\"\""), encoding="utf-8")
    assert checker.main([str(tmp_path)]) == 0


def test_main_empty_dir_and_missing_path_exit_2(tmp_path, capsys):
    assert checker.main([str(tmp_path)]) == 2
    assert checker.main([str(tmp_path / "nope.yml")]) == 2


def test_main_rejects_unknown_flag(tmp_path):
    with pytest.raises(SystemExit) as exc:
        checker.main(["--bogus", str(tmp_path)])
    assert exc.value.code == 2


def test_hide_flags(tmp_path, capsys):
    f = tmp_path / "s.yml"
    f.write_text(one("- b_A:\n    Control: ModernButton@1.0.0"), encoding="utf-8")
    checker.main(["--no-a11y", str(f)])
    out = capsys.readouterr().out
    assert "a11y:" not in out and "0 accessibility warning" in out


def test_reference_screens_parse_cleanly():
    """The bundled samples are copied from a real app and keep some old controls (a Form@,
    a few non-Fluent icon names) on purpose, so only assert they parse and are readable."""
    screens = SKILL / "references" / "screens"
    ctx = checker.Context(sorted(screens.glob("*.yml")))
    for f in screens.glob("*.yml"):
        msgs = [m for _, _, m in checker.check_file(f, ctx)]
        assert not any("YAML syntax" in m or "cannot read" in m for m in msgs), f.name


def test_skill_md_sample_screen_is_clean(tmp_path):
    """The sample in SKILL.md is what Claude will copy; it must pass its own checker."""
    import re
    block = re.search(r"```yaml\n(.*?)```", (SKILL / "SKILL.md").read_text(), re.S).group(1)
    assert run(tmp_path, block, "sample.pa.yaml") == []


def test_borderradius_ok_on_card_but_not_elsewhere(tmp_path):
    card = run(tmp_path, one("- c_A:\n    Control: ModernCard@1.3.0\n    Properties:\n      BorderRadius: =8"))
    assert not any("BorderRadius" in m for m in messages(card, "problem"))
    other = run(tmp_path, one("- t_A:\n    Control: ModernText@1.0.0\n    Properties:\n      BorderRadius: =8"))
    assert any("BorderRadius" in m for m in messages(other, "problem"))


def test_new_interactive_controls_need_a_label(tmp_path):
    f = run(tmp_path, one(
        "- nav_A:\n    Control: ModernBreadcrumb@1.7.1\n"
        "- avg_A:\n    Control: ModernAvatarGroup@1.3.1\n"
        "- rte_A:\n    Control: RichTextEditor@2.7.1\n"
        "- gal_A:\n    Control: ModernCardGallery@1.1.0\n"
        "- per_A:\n    Control: ModernPersona@1.2.2\n"
        "- crd_A:\n    Control: ModernMetricCard@1.2.0"))
    labels = [m for m in messages(f, "a11y") if "accessible label" in m]
    assert len(labels) == 4
    assert not any("per_A" in m or "crd_A" in m for m in labels)
    assert not messages(f, "problem") and not messages(f, "note")


def test_avatar_group_presence_is_a_string(tmp_path):
    f = run(tmp_path, one(
        "- avg_A:\n    Control: ModernAvatarGroup@1.3.1\n    Properties:\n"
        "      AccessibleLabel: =\"Team\"\n      ItemPresence: =PresenceBadge.Available\n"
        "- per_A:\n    Control: ModernPersona@1.2.2\n    Properties:\n      Presence: =PresenceBadge.Available"))
    p = messages(f, "problem")
    assert len(p) == 1 and "ItemPresence" in p[0]


def test_spinner_appearance_enum(tmp_path):
    f = run(tmp_path, one(
        "- spn_A:\n    Control: ModernSpinner@1.1.0\n    Properties:\n      Appearance: =SpinnerAppearance.Inverted\n"
        "- spn_B:\n    Control: ModernSpinner@1.1.0\n    Properties:\n      Appearance: =SpinnerAppearance.Secondary"))
    p = messages(f, "problem")
    assert len(p) == 1 and "SpinnerAppearance.Secondary" in p[0]


def test_modern_form_variant_is_not_classic(tmp_path):
    f = run(tmp_path, one(
        "- frm_A:\n    Control: Form@2.4.4\n    Variant: Modern\n    Layout: Vertical\n    Children:\n"
        "      - crd_A:\n          Control: TypedDataCard@1.0.8\n          Variant: ModernTextualEdit\n"
        "- frm_B:\n    Control: Form@2.4.4\n    Layout: Vertical\n    Children:\n"
        "      - crd_B:\n          Control: TypedDataCard@1.0.8\n          Variant: ClassicTextualEdit"))
    p = messages(f, "problem")
    assert len(p) == 2 and all("frm_B" in m or "crd_B" in m for m in p)
