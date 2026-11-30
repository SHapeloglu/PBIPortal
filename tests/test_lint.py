from conftest import AUTO, SECRET_VALUE

from pbikit.lint import SEVERITY_RANK, lint


def _rules(findings):
    return {f.rule for f in findings}


def test_expected_rules_fire(sample_model):
    found = _rules(lint(sample_model))
    assert {
        "MEASURE_EMPTY",
        "MEASURE_NO_DESCRIPTION",
        "MEASURE_NO_FOLDER",
        "TABLE_DEFAULT_NAME",
        "TABLE_NOT_RELATED",
        "RELATIONSHIP_MANY_TO_MANY",
        "RELATIONSHIP_BIDIRECTIONAL",
        "RELATIONSHIP_INACTIVE",
        "QUERY_SECRET",
        "QUERY_HARDCODED_HOST",
    } <= found


def test_secret_value_is_never_reported(sample_model):
    text = " ".join(f"{f.location} {f.message}" for f in lint(sample_model))
    assert SECRET_VALUE not in text
    assert "password" in text  # yalnızca anahtar adı raporlanır


def test_auto_tables_are_ignored(sample_model):
    assert not any(AUTO in f.location for f in lint(sample_model))


def test_findings_sorted_by_severity(sample_model):
    ranks = [SEVERITY_RANK[f.severity] for f in lint(sample_model)]
    assert ranks == sorted(ranks, reverse=True)


def test_clean_model_has_no_errors():
    from pbikit.model import Column, Measure, ModelSnapshot, Relationship

    model = ModelSnapshot(
        source="temiz.pbix",
        tables=["Satis", "Musteri"],
        columns=[Column("Satis", "Tutar"), Column("Musteri", "Id")],
        measures=[Measure("Satis", "Toplam", "SUM(Satis[Tutar])", "Temel", "Toplam tutar")],
        relationships=[Relationship("Satis", "Id", "Musteri", "Id", True, "M:1", "Single")],
    )
    assert not [f for f in lint(model) if f.severity == "error"]
