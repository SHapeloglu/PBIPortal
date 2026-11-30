"""Power BI dosyalarını ModelSnapshot'a çeviren okuyucu.

.pbix okuma pbixray ile yapılır. pbixray ağır bir bağımlılık olduğu için
yalnızca .pbix okunurken içe aktarılır.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from .model import Column, Measure, ModelSnapshot, Query, Relationship, read_snapshot


def _clean(value: Any) -> Any:
    """pandas/numpy değerlerini JSON ve Python tiplerine indirger; NaN'ı None yapar."""
    if value is None:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    if type(value).__module__ == "numpy" and hasattr(value, "item"):
        return value.item()
    return value


def _rows(frame: Any) -> list[dict[str, Any]]:
    if frame is None or len(frame) == 0:
        return []
    return [{k: _clean(v) for k, v in row.items()} for row in frame.to_dict("records")]


def _text(value: Any) -> str | None:
    return None if value is None else str(value)


def _flag(value: Any, default: bool = True) -> bool:
    if value is None:
        return default
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "evet"}
    return bool(value)


def load_pbix(path: str | Path) -> ModelSnapshot:
    """Bir .pbix dosyasını okuyup ModelSnapshot döndürür."""
    file = Path(path)
    if not file.is_file():
        raise FileNotFoundError(f"Dosya bulunamadı: {file}")
    if file.suffix.lower() != ".pbix":
        raise ValueError(f"Beklenen uzantı .pbix; gelen: {file.suffix or '(yok)'}")

    from pbixray import PBIXRay  # tembel içe aktarma: yalnızca .pbix okunurken

    try:
        model = PBIXRay(str(file))
    except Exception as exc:  # pbixray, bozuk dosyalarda çeşitli istisnalar atabiliyor
        raise ValueError(f"Power BI dosyası okunamadı: {exc}") from exc

    try:
        return ModelSnapshot(
            source=file.name,
            tables=[str(t) for t in model.tables],
            columns=[
                Column(
                    table=str(r["TableName"]),
                    name=str(r["ColumnName"]),
                    dtype=_text(r.get("PandasDataType")),
                )
                for r in _rows(model.schema)
            ],
            measures=[
                Measure(
                    table=str(r["TableName"]),
                    name=str(r["Name"]),
                    expression=_text(r.get("Expression")) or "",
                    folder=_text(r.get("DisplayFolder")),
                    description=_text(r.get("Description")),
                )
                for r in _rows(model.dax_measures)
            ],
            relationships=[
                Relationship(
                    from_table=str(r["FromTableName"]),
                    from_column=str(r["FromColumnName"]),
                    to_table=str(r["ToTableName"]),
                    to_column=str(r["ToColumnName"]),
                    active=_flag(r.get("IsActive")),
                    cardinality=_text(r.get("Cardinality")),
                    cross_filter=_text(r.get("CrossFilteringBehavior")),
                )
                for r in _rows(model.relationships)
            ],
            queries=[
                Query(table=str(r["TableName"]), expression=_text(r.get("Expression")) or "")
                for r in _rows(model.power_query)
            ],
            model_size_bytes=int(model.size) if model.size is not None else None,
        )
    finally:
        close = getattr(model, "close", None)
        if callable(close):
            close()


def load_model(path: str | Path) -> ModelSnapshot:
    """Desteklenen herhangi bir girdiyi yükler:

    - .pbix dosyası (pbixray ile)
    - .json anlık görüntü (pbikit snapshot çıktısı)
    - TMDL klasörü: *.SemanticModel, definition veya .pbip dosyası (düz metin)

    JSON ve TMDL girdileri pbixray gerektirmez; CI'da ve Git deposunda doğrudan çalışır.
    """
    from .tmdl import load_tmdl  # TMDL okuyucusu hafif; yine de tembel yüklenir

    file = Path(path)
    if file.suffix.lower() == ".json":
        if not file.is_file():
            raise FileNotFoundError(f"Dosya bulunamadı: {file}")
        return read_snapshot(file)
    if file.is_dir() or file.suffix.lower() == ".pbip":
        return load_tmdl(file)
    return load_pbix(file)
