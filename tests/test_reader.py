import os
from pathlib import Path

import pytest

from pbikit.reader import load_model, load_pbix

SAMPLE = os.environ.get("PBIKIT_SAMPLE")


def test_missing_pbix_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_pbix(tmp_path / "yok.pbix")


def test_wrong_extension_raises(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("x", encoding="utf-8")
    with pytest.raises(ValueError):
        load_pbix(f)


def test_load_model_dispatches_json(sample_model, tmp_path):
    from pbikit.model import write_snapshot

    snap = tmp_path / "model.json"
    write_snapshot(sample_model, snap)
    assert load_model(snap).to_dict() == sample_model.to_dict()


@pytest.mark.skipif(not SAMPLE, reason="PBIKIT_SAMPLE ortam değişkeni tanımlı değil")
def test_real_pbix_loads():
    """Gerçek bir .pbix ile uçtan uca okuma testi (dosya repoya eklenmez)."""
    model = load_pbix(SAMPLE)
    assert model.source == Path(SAMPLE).name
    assert model.tables
