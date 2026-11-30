"""pbikit MCP sunucusu: Claude gibi bir istemcinin Power BI modellerini araç olarak incelemesi.

Araçlar (hepsi salt okunur, yerel bir dosya yolu alır):
  inspect_model   model özeti
  lint_model      denetim bulguları (JSON)
  document_model  Markdown model belgesi
  list_measures   measure listesi (TSV)
  diff_models     iki model arasındaki farklar

Çalıştırma: pbikit-mcp  (stdio taşıyıcısı; istemci yapılandırmasında komut olarak verilir).
Kurulum: pip install -e ".[mcp]"
"""

from __future__ import annotations

import json

from .diffing import diff_snapshots
from .docs import render_markdown
from .lint import lint
from .reader import load_model
from .summary import summary_lines
from .tsv import measures_tsv

# Dönen metin çok uzunsa istemciyi boğmamak için kırpılır.
MAX_CHARS = 60_000


def _limit(text: str) -> str:
    if len(text) <= MAX_CHARS:
        return text
    return text[:MAX_CHARS] + f"\n\n[... çıktı {MAX_CHARS} karakterde kırpıldı; toplam {len(text)} karakter]"


def inspect_model_text(path: str) -> str:
    return "\n".join(summary_lines(load_model(path)))


def lint_model_text(path: str) -> str:
    findings = lint(load_model(path))
    return _limit(json.dumps([f.to_dict() for f in findings], ensure_ascii=False, indent=2))


def document_model_text(path: str) -> str:
    model = load_model(path)
    return _limit(render_markdown(model, lint(model)))


def list_measures_text(path: str) -> str:
    return _limit(measures_tsv(load_model(path)))


def diff_models_text(old: str, new: str) -> str:
    lines = diff_snapshots(load_model(old), load_model(new))
    return _limit("\n".join(lines) if lines else "Fark yok.")


def build_server():
    """FastMCP sunucusunu kurar. mcp paketi yoksa açık bir hata verir."""
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError as exc:  # pragma: no cover - yalnızca mcp kurulu değilse
        raise RuntimeError("MCP desteği için: pip install -e \".[mcp]\"") from exc

    server = FastMCP("pbikit")

    @server.tool()
    def inspect_model(path: str) -> str:
        """Power BI modelinin (.pbix, .json anlık görüntü veya TMDL/PBIP klasörü) özetini döndürür."""
        return inspect_model_text(path)

    @server.tool()
    def lint_model(path: str) -> str:
        """Modeli denetler; bulguları JSON listesi olarak döndürür (rule, severity, location, message)."""
        return lint_model_text(path)

    @server.tool()
    def document_model(path: str) -> str:
        """Modelin Markdown belgesini döndürür (measure DAX'ları, ilişkiler, sorgular, bulgular)."""
        return document_model_text(path)

    @server.tool()
    def list_measures(path: str) -> str:
        """Tüm measure'ları TSV olarak döndürür (Table, Measure, Folder, FormatString, Formula)."""
        return list_measures_text(path)

    @server.tool()
    def diff_models(old: str, new: str) -> str:
        """İki modeli karşılaştırır; +, - ve ~ ile eklenen, silinen ve değişen öğeleri listeler."""
        return diff_models_text(old, new)

    return server


def main() -> None:
    build_server().run()


if __name__ == "__main__":
    main()
