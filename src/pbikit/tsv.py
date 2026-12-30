"""Measure listesini Excel/Google Sheets'e yapıştırılabilir TSV olarak üretir.

Sütunlar: Table, Measure, Folder, FormatString, Formula. Alanlardaki sekme ve satır
sonları boşluğa çevrilir; böylece satır ve sütun yapısı bozulmaz.
(Tabular Editor C# betiği ExportMeasures.csx ile aynı biçim.)
"""

from __future__ import annotations

from .model import ModelSnapshot

HEADER = ["Table", "Measure", "Folder", "FormatString", "Formula"]


def _clean(value: str | None) -> str:
    if not value:
        return ""
    return value.replace("\r\n", " ").replace("\r", " ").replace("\n", " ").replace("\t", " ")


def measures_tsv(model: ModelSnapshot) -> str:
    rows = ["\t".join(HEADER)]
    for m in sorted(model.measures, key=lambda m: (m.table, m.name)):
        rows.append(
            "\t".join(
                [
                    _clean(m.table),
                    _clean(m.name),
                    _clean(m.folder),
                    _clean(m.format_string),
                    _clean(m.expression),
                ]
            )
        )
    return "\n".join(rows) + "\n"
