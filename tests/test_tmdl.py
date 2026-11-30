from pathlib import Path

import pytest

from pbikit.lint import lint
from pbikit.reader import load_model
from pbikit.tmdl import load_tmdl, parse_tmdl, resolve_definition

FIXTURE = Path(__file__).parent / "fixtures" / "Satis.SemanticModel"


@pytest.fixture(scope="module")
def model():
    return load_tmdl(FIXTURE)


def test_tables_from_files_and_model_refs(model):
    assert model.tables == ["Customer", "Sales"]
    assert model.source == "Satis.SemanticModel"


def test_columns_and_quoted_names(model):
    cols = {(c.table, c.name): c.dtype for c in model.columns}
    assert cols[("Customer", "Customer Name")] == "string"  # tırnaklı ad
    assert cols[("Sales", "Amount")] == "decimal"


def test_measures_with_description_folder_and_format(model):
    by_name = {m.name: m for m in model.measures}
    total = by_name["Total Sales"]
    assert total.expression == "SUM(Sales[Amount])"
    assert total.folder == "Temel"
    assert total.format_string == "#,##0.00"
    assert total.description == "Toplam satis tutari"


def test_multiline_backtick_measure(model):
    margin = next(m for m in model.measures if m.name == "Margin %")
    assert margin.expression == "DIVIDE([Total Profit], [Total Sales])"
    assert margin.format_string == "0.00%"
    assert margin.folder is None


def test_relationships_active_cardinality_and_filter(model):
    rels = {r.active: r for r in model.relationships}
    assert rels[True].cardinality == "M:1"
    assert rels[True].cross_filter == "Single"
    assert rels[False].cross_filter == "Both"  # bothDirections -> Both
    assert rels[False].from_table == "Sales"
    assert rels[False].to_column == "CustomerId"


def test_partition_m_source_is_captured(model):
    q = {x.table: x.expression for x in model.queries}
    assert q["Sales"].splitlines()[0] == "let"
    assert 'Sql.Database("localhost", "satis")' in q["Customer"]


def test_lint_runs_on_tmdl_model(model):
    rules = {f.rule for f in lint(model)}
    assert "QUERY_HARDCODED_HOST" in rules
    assert "RELATIONSHIP_INACTIVE" in rules
    assert "RELATIONSHIP_BIDIRECTIONAL" in rules


def test_load_model_accepts_definition_and_model_folder():
    assert load_tmdl(FIXTURE / "definition").tables == ["Customer", "Sales"]
    assert load_model(FIXTURE).tables == ["Customer", "Sales"]


def test_pbip_file_resolves_sibling_model(tmp_path):
    (tmp_path / "Satis.pbip").write_text("{}", encoding="utf-8")
    target = tmp_path / "Satis.SemanticModel"
    (target / "definition").mkdir(parents=True)
    definition, source = resolve_definition(tmp_path / "Satis.pbip")
    assert definition == target / "definition"
    assert source == "Satis.SemanticModel"


def test_pbip_without_model_raises(tmp_path):
    (tmp_path / "Bos.pbip").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError):
        resolve_definition(tmp_path / "Bos.pbip")


def test_missing_path_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_tmdl(tmp_path / "yok")


def test_non_model_directory_raises(tmp_path):
    with pytest.raises(ValueError):
        load_tmdl(tmp_path)


def test_parse_preserves_doc_comment_and_flag():
    nodes = parse_tmdl("table T\n\t/// Aciklama\n\tcolumn C\n\t\tisHidden\n")
    col = nodes[0].children[0]
    assert col.name == "C"
    assert col.doc == "Aciklama"
    assert col.children[0].kind == "flag"


# TMDL kılavuzundaki "Import Table" örneği (sekmelerle girintili).
GUIDELINE_IMPORT_TABLE = "\n".join(
    [
        "table Customer",
        "",
        "\t/// Total number of customers",
        "\tmeasure '# Customers' = COUNTROWS(Customer)",
        "\t\tformatString: #,##0",
        "",
        "\tcolumn CustomerId",
        "\t\tdataType: int64",
        "\t\tisHidden",
        "\t\tsummarizeBy: none",
        "\t\tsourceColumn: CustomerId",
        "",
        "\tcolumn 'Customer Name'",
        "\t\tdataType: string",
        "\t\tsourceColumn: CustomerName",
        "",
        "\tpartition Customer = m",
        "\t\tmode: import",
        "\t\tsource =",
        "\t\t\tlet",
        '\t\t\t\tSource = Sql.Database(#"Server", #"Database"),',
        '\t\t\t\tCustomer = Source{[Schema="dbo", Item="Customer"]}[Data]',
        "\t\t\tin",
        "\t\t\t\tCustomer",
        "",
    ]
)


def test_guideline_import_table_example():
    from pbikit.model import ModelSnapshot
    from pbikit.tmdl import _collect

    model = ModelSnapshot(source="kilavuz")
    _collect(parse_tmdl(GUIDELINE_IMPORT_TABLE), model)

    assert model.tables == ["Customer"]
    assert len(model.measures) == 1
    assert model.measures[0].name == "# Customers"
    assert model.measures[0].description == "Total number of customers"
    assert model.measures[0].format_string == "#,##0"
    assert [(c.name, c.dtype) for c in model.columns] == [
        ("CustomerId", "int64"),
        ("Customer Name", "string"),
    ]
    assert model.queries[0].expression.splitlines()[0] == "let"
    assert 'Sql.Database(#"Server"' in model.queries[0].expression
