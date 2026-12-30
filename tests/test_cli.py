import json

from pbikit.cli import main
from pbikit.model import write_snapshot


def test_lint_exit_codes(sample_model, tmp_path, capsys):
    snap = tmp_path / "model.json"
    write_snapshot(sample_model, snap)

    # Örnek modelde hata düzeyinde bulgu var (sır içeren sorgu, boş measure).
    assert main(["lint", str(snap)]) == 1
    assert main(["lint", str(snap), "--fail-on", "never"]) == 0


def test_lint_json_output(sample_model, tmp_path, capsys):
    snap = tmp_path / "model.json"
    write_snapshot(sample_model, snap)
    main(["lint", str(snap), "--json", "--fail-on", "never"])
    data = json.loads(capsys.readouterr().out)
    assert isinstance(data, list)
    assert {"rule", "severity", "location", "message"} <= set(data[0])


def test_docs_writes_file(sample_model, tmp_path):
    snap = tmp_path / "model.json"
    out = tmp_path / "out" / "model.md"
    out.parent.mkdir()
    write_snapshot(sample_model, snap)
    assert main(["docs", str(snap), "-o", str(out)]) == 0
    text = out.read_text(encoding="utf-8")
    assert "# satis.pbix" in text
    assert "gizli123" not in text


def test_inspect_prints_summary(sample_model, tmp_path, capsys):
    snap = tmp_path / "model.json"
    write_snapshot(sample_model, snap)
    assert main(["inspect", str(snap)]) == 0
    out = capsys.readouterr().out
    assert "Measure'lar: 3" in out
    assert "İlişkiler: 3" in out


def test_diff_same_file_reports_no_change(sample_model, tmp_path, capsys):
    snap = tmp_path / "model.json"
    write_snapshot(sample_model, snap)
    assert main(["diff", str(snap), str(snap)]) == 0
    assert "Fark yok." in capsys.readouterr().out


def test_missing_file_returns_2(tmp_path, capsys):
    assert main(["inspect", str(tmp_path / "yok.pbix")]) == 2
    assert "Dosya bulunamadı" in capsys.readouterr().err


def test_unsupported_extension_returns_2(tmp_path):
    f = tmp_path / "rapor.txt"
    f.write_text("x", encoding="utf-8")
    assert main(["inspect", str(f)]) == 2


def test_invalid_json_returns_2(tmp_path):
    f = tmp_path / "bozuk.json"
    f.write_text("{not json", encoding="utf-8")
    assert main(["lint", str(f)]) == 2
