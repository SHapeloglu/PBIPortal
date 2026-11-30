"""Model özeti: CLI ve MCP tarafından ortak kullanılır."""

from __future__ import annotations

from .model import ModelSnapshot, is_auto_table


def summary_lines(model: ModelSnapshot) -> list[str]:
    columns = [c for c in model.columns if not is_auto_table(c.table)]
    lines = [
        f"Dosya: {model.source}",
        f"Tablolar: {len(model.user_tables())} (otomatik tarih tabloları hariç)",
        f"Kolonlar: {len(columns)}",
        f"Measure'lar: {len(model.measures)}",
        f"İlişkiler: {len(model.relationships)}",
        f"Power Query sorguları: {len(model.queries)}",
    ]
    if model.model_size_bytes is not None:
        lines.append(f"Model boyutu: {model.model_size_bytes:,} bayt")
    lines += [f"  - {t}" for t in model.user_tables()]
    return lines
