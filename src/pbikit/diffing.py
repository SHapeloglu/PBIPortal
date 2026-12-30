"""İki model anlık görüntüsü arasındaki farkları satır satır raporlar.

Çıktı biçimi: "+" eklendi, "-" silindi, "~" değişti.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .model import ModelSnapshot


def _compare(
    label: str,
    old: dict[Any, Any],
    new: dict[Any, Any],
    fmt: Callable[[Any], str],
) -> list[str]:
    lines: list[str] = []
    for key in sorted(set(old) | set(new)):
        if key not in new:
            lines.append(f"- {label}: {fmt(key)}")
        elif key not in old:
            lines.append(f"+ {label}: {fmt(key)}")
        elif old[key] != new[key]:
            lines.append(f"~ {label}: {fmt(key)}")
    return lines


def diff_snapshots(old: ModelSnapshot, new: ModelSnapshot) -> list[str]:
    lines: list[str] = []
    lines += _compare(
        "Kolon",
        {(c.table, c.name): c.dtype for c in old.columns},
        {(c.table, c.name): c.dtype for c in new.columns},
        lambda k: f"{k[0]}[{k[1]}]",
    )
    lines += _compare(
        "Measure",
        {(m.table, m.name): (m.expression, m.folder, m.description) for m in old.measures},
        {(m.table, m.name): (m.expression, m.folder, m.description) for m in new.measures},
        lambda k: f"{k[0]}[{k[1]}]",
    )
    lines += _compare(
        "İlişki",
        {r.key(): (r.active, r.cardinality, r.cross_filter) for r in old.relationships},
        {r.key(): (r.active, r.cardinality, r.cross_filter) for r in new.relationships},
        lambda k: f"{k[0]}[{k[1]}] -> {k[2]}[{k[3]}]",
    )
    lines += _compare(
        "Sorgu",
        {q.table: q.expression for q in old.queries},
        {q.table: q.expression for q in new.queries},
        lambda k: str(k),
    )
    return lines
