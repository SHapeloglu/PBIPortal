from conftest import AUTO, SECRET_VALUE

from pbikit.docs import render_markdown
from pbikit.lint import lint
from pbikit.model import Column, Measure, ModelSnapshot


def test_docs_have_expected_sections(sample_model):
    md = render_markdown(sample_model, lint(sample_model))
    assert md.startswith("# satis.pbix")
    assert "## Özet" in md
    assert "## Denetim bulguları" in md
    assert "## Tablolar" in md
    assert "## Measure'lar" in md
    assert "## İlişkiler" in md
    assert "#### Total Sales" in md
    assert "M:M" in md


def test_docs_never_contain_secret_value(sample_model):
    md = render_markdown(sample_model, lint(sample_model))
    assert SECRET_VALUE not in md
    assert "Password=***" in md


def test_auto_tables_are_listed_but_not_detailed(sample_model):
    md = render_markdown(sample_model)
    assert "## Otomatik tablolar" in md
    assert f"`{AUTO}`" in md
    assert f"### {AUTO}" not in md


def test_without_findings_section_is_omitted(sample_model):
    assert "## Denetim bulguları" not in render_markdown(sample_model)


def test_pipes_are_escaped_in_tables():
    model = ModelSnapshot(source="a.pbix", tables=["T"], columns=[Column("T", "a|b", "string")])
    md = render_markdown(model)
    assert "a\\|b" in md


def test_measure_without_description_renders():
    model = ModelSnapshot(
        source="a.pbix",
        tables=["T"],
        measures=[Measure("T", "X", "1", folder=None, description=None)],
    )
    md = render_markdown(model)
    assert "#### X" in md
    assert "Klasör" not in md
