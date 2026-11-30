from pathlib import Path

import pytest

from pbikit.tmdl import load_tmdl
from pbikit.tsv import measures_tsv

FIXTURE = Path(__file__).parent / "fixtures" / "Satis.SemanticModel"


def test_tsv_header_and_rows():
    text = measures_tsv(load_tmdl(FIXTURE))
    lines = text.splitlines()
    assert lines[0] == "Table\tMeasure\tFolder\tFormatString\tFormula"
    assert len(lines) == 1 + 3  # üç measure
    assert any(line.startswith("Sales\tMargin %\t\t0.00%\tDIVIDE(") for line in lines)


def test_tsv_each_row_has_five_columns():
    text = measures_tsv(load_tmdl(FIXTURE))
    assert all(len(line.split("\t")) == 5 for line in text.splitlines())


def test_tsv_cleans_tabs_and_newlines(sample_model):
    from pbikit.model import Measure

    sample_model.measures = [Measure("T", "X", "SUM(\n\tA[B])\r\n", None, None)]
    line = measures_tsv(sample_model).splitlines()[1]
    assert line.split("\t")[-1] == "SUM(  A[B]) "  # satır sonu ve sekme boşluğa çevrilir
    assert len(line.split("\t")) == 5


def test_tsv_empty_model_returns_header_only(sample_model):
    sample_model.measures = []
    assert measures_tsv(sample_model) == "Table\tMeasure\tFolder\tFormatString\tFormula\n"


# --- MCP ---------------------------------------------------------------------

mcp = pytest.importorskip("mcp", reason="mcp paketi kurulu değil")


def test_mcp_tools_are_registered():
    import asyncio

    from pbikit.mcp_server import build_server

    server = build_server()
    tools = asyncio.run(server.list_tools())
    names = {t.name for t in tools}
    assert {"inspect_model", "lint_model", "document_model", "list_measures", "diff_models"} <= names


def test_mcp_text_functions_on_tmdl_fixture():
    from pbikit.mcp_server import (
        document_model_text,
        inspect_model_text,
        lint_model_text,
        list_measures_text,
    )

    assert "Tablolar: 2" in inspect_model_text(str(FIXTURE))
    assert '"rule"' in lint_model_text(str(FIXTURE))
    assert "# Satis.SemanticModel" in document_model_text(str(FIXTURE))
    assert list_measures_text(str(FIXTURE)).startswith("Table\tMeasure")


def test_mcp_missing_path_is_reported():
    from pbikit.mcp_server import inspect_model_text

    with pytest.raises(FileNotFoundError):
        inspect_model_text("yok/boyle/bir/model.pbix")
