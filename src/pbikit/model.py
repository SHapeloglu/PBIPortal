"""Power BI modelinin pbixray'den bağımsız, sade veri yapıları.

Bu modül .pbix dosyası veya pbixray gerektirmez; böylece denetim, belgeleme ve
karşılaştırma mantığı her yerde ve testlerde çalışır. Bir model JSON "anlık
görüntü" (snapshot) olarak kaydedilebilir ve Git'te satır satır karşılaştırılabilir.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .security import mask_secrets

# Power BI her tarih kolonu için otomatik gizli tablo üretir (LocalDateTable_<guid>).
_AUTO_TABLE = re.compile(r"^(LocalDateTable|DateTableTemplate)_[0-9a-fA-F-]{36}$")


def is_auto_table(name: str) -> bool:
    """Power BI'ın otomatik oluşturduğu tarih tablosu mu?"""
    return bool(_AUTO_TABLE.match(name))


@dataclass(frozen=True)
class Column:
    table: str
    name: str
    dtype: str | None = None


@dataclass(frozen=True)
class Measure:
    table: str
    name: str
    expression: str
    folder: str | None = None
    description: str | None = None
    format_string: str | None = None  # .pbix okumada genellikle yok; TMDL'de var


@dataclass(frozen=True)
class Relationship:
    from_table: str
    from_column: str
    to_table: str
    to_column: str
    active: bool = True
    cardinality: str | None = None
    cross_filter: str | None = None

    def key(self) -> tuple[str, str, str, str]:
        return (self.from_table, self.from_column, self.to_table, self.to_column)


@dataclass(frozen=True)
class Query:
    """Bir tablonun Power Query (M) kaynak kodu."""

    table: str
    expression: str


@dataclass
class ModelSnapshot:
    source: str
    tables: list[str] = field(default_factory=list)
    columns: list[Column] = field(default_factory=list)
    measures: list[Measure] = field(default_factory=list)
    relationships: list[Relationship] = field(default_factory=list)
    queries: list[Query] = field(default_factory=list)
    model_size_bytes: int | None = None

    def user_tables(self) -> list[str]:
        """Otomatik tarih tabloları hariç tablo adları (sıralı)."""
        return sorted(t for t in self.tables if not is_auto_table(t))

    def to_dict(self) -> dict[str, Any]:
        """Kararlı sıralı bir sözlük üretir; aynı model her zaman aynı JSON'u verir.

        Power Query metinlerindeki gizli değerler (şifre, token) maskelenir: bu sözlük
        snapshot dosyasına yazılır ve Git'e girebilir.
        """
        return {
            "source": self.source,
            "model_size_bytes": self.model_size_bytes,
            "tables": sorted(self.tables),
            "columns": [asdict(c) for c in sorted(self.columns, key=lambda c: (c.table, c.name))],
            "measures": [asdict(m) for m in sorted(self.measures, key=lambda m: (m.table, m.name))],
            "relationships": [asdict(r) for r in sorted(self.relationships, key=Relationship.key)],
            "queries": [
                {**asdict(q), "expression": mask_secrets(q.expression)}
                for q in sorted(self.queries, key=lambda q: q.table)
            ],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ModelSnapshot:
        if not isinstance(data, dict) or "source" not in data:
            raise ValueError("Geçersiz model dosyası: 'source' alanı yok.")
        return cls(
            source=str(data["source"]),
            model_size_bytes=data.get("model_size_bytes"),
            tables=list(data.get("tables", [])),
            columns=[Column(**c) for c in data.get("columns", [])],
            measures=[Measure(**m) for m in data.get("measures", [])],
            relationships=[Relationship(**r) for r in data.get("relationships", [])],
            queries=[Query(**q) for q in data.get("queries", [])],
        )


def write_snapshot(model: ModelSnapshot, path: str | Path) -> None:
    """Modeli Git dostu JSON olarak yazar (UTF-8, LF satır sonu)."""
    text = json.dumps(model.to_dict(), ensure_ascii=False, indent=2) + "\n"
    Path(path).write_text(text, encoding="utf-8", newline="\n")


def read_snapshot(path: str | Path) -> ModelSnapshot:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return ModelSnapshot.from_dict(data)
