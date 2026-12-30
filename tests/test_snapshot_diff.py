import copy
from dataclasses import replace

from pbikit.diffing import diff_snapshots
from pbikit.model import Measure, ModelSnapshot, read_snapshot, write_snapshot


def test_snapshot_roundtrip(sample_model, tmp_path):
    path = tmp_path / "model.json"
    write_snapshot(sample_model, path)
    assert read_snapshot(path).to_dict() == sample_model.to_dict()


def test_snapshot_is_order_independent(sample_model):
    shuffled = ModelSnapshot(
        source=sample_model.source,
        tables=list(reversed(sample_model.tables)),
        columns=list(reversed(sample_model.columns)),
        measures=list(reversed(sample_model.measures)),
        relationships=list(reversed(sample_model.relationships)),
        queries=list(reversed(sample_model.queries)),
        model_size_bytes=sample_model.model_size_bytes,
    )
    assert shuffled.to_dict() == sample_model.to_dict()


def test_snapshot_file_uses_lf_and_utf8(sample_model, tmp_path):
    path = tmp_path / "model.json"
    write_snapshot(sample_model, path)
    raw = path.read_bytes()
    assert b"\r\n" not in raw
    assert raw.endswith(b"\n")
    raw.decode("utf-8")  # geçerli UTF-8 olmalı


def test_snapshot_file_masks_secrets(sample_model, tmp_path):
    # Snapshot Git'e girebilir; şifre değeri dosyada açık metin olmamalı.
    path = tmp_path / "model.json"
    write_snapshot(sample_model, path)
    text = path.read_text(encoding="utf-8")
    assert "gizli123" not in text
    assert "Password=***" in text


def test_lint_still_flags_secret_key_from_snapshot(sample_model, tmp_path):
    from pbikit.lint import lint

    path = tmp_path / "model.json"
    write_snapshot(sample_model, path)
    rules = {f.rule for f in lint(read_snapshot(path))}
    assert "QUERY_SECRET" in rules


def test_from_dict_rejects_missing_source():
    import pytest

    with pytest.raises(ValueError):
        ModelSnapshot.from_dict({"tables": []})


def test_identical_models_have_no_diff(sample_model):
    assert diff_snapshots(sample_model, copy.deepcopy(sample_model)) == []


def test_added_removed_changed(sample_model):
    new = copy.deepcopy(sample_model)
    new.measures = [m for m in new.measures if m.name != "Empty"]
    new.measures.append(Measure("Sales", "Yeni", "COUNTROWS(Sales)"))
    new.measures = [
        replace(m, expression="SUM(Sales[Amount]) * 1") if m.name == "Total Sales" else m
        for m in new.measures
    ]

    lines = diff_snapshots(sample_model, new)

    assert "- Measure: Sales[Empty]" in lines
    assert "+ Measure: Sales[Yeni]" in lines
    assert "~ Measure: Sales[Total Sales]" in lines


def test_relationship_change_detected(sample_model):
    new = copy.deepcopy(sample_model)
    new.relationships[0] = replace(new.relationships[0], cross_filter="Both")
    lines = diff_snapshots(sample_model, new)
    assert any(line.startswith("~ İlişki:") for line in lines)
