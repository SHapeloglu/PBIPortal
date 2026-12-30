"""Power BI modeli için denetim kuralları.

Her kural bir ModelSnapshot alır ve Finding üretir. Yeni bir kural eklemek için
@_rule ile süslenmiş bir fonksiyon yazmak yeterlidir.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass

from .model import ModelSnapshot
from .security import find_secret_keys

SEVERITY_RANK = {"error": 3, "warning": 2, "info": 1}


@dataclass(frozen=True)
class Finding:
    rule: str
    severity: str  # "error" | "warning" | "info"
    location: str
    message: str

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


RuleFn = Callable[[ModelSnapshot], Iterable[Finding]]
_RULES: list[RuleFn] = []


def _rule(fn: RuleFn) -> RuleFn:
    _RULES.append(fn)
    return fn


# --- Measure kuralları -------------------------------------------------------


@_rule
def measure_empty(model: ModelSnapshot) -> Iterable[Finding]:
    for m in model.measures:
        if not m.expression.strip():
            yield Finding("MEASURE_EMPTY", "error", f"{m.table}[{m.name}]", "Measure ifadesi boş.")


@_rule
def measure_no_description(model: ModelSnapshot) -> Iterable[Finding]:
    for m in model.measures:
        if not (m.description or "").strip():
            yield Finding(
                "MEASURE_NO_DESCRIPTION",
                "info",
                f"{m.table}[{m.name}]",
                "Açıklama (Description) eklenmemiş.",
            )


@_rule
def measure_no_folder(model: ModelSnapshot) -> Iterable[Finding]:
    for m in model.measures:
        if not (m.folder or "").strip():
            yield Finding(
                "MEASURE_NO_FOLDER",
                "info",
                f"{m.table}[{m.name}]",
                "Görüntüleme klasörü atanmamış.",
            )


# --- Tablo kuralları ---------------------------------------------------------

_DEFAULT_NAME = re.compile(r"^(Table|Tablo|Sheet|Sorgu|Query|Sayfa)\d*$", re.IGNORECASE)


@_rule
def default_table_names(model: ModelSnapshot) -> Iterable[Finding]:
    for t in model.user_tables():
        if _DEFAULT_NAME.match(t):
            yield Finding(
                "TABLE_DEFAULT_NAME",
                "info",
                t,
                "Tablo adı varsayılan görünüyor; anlamlı bir ad verin.",
            )


@_rule
def table_not_related(model: ModelSnapshot) -> Iterable[Finding]:
    user_tables = model.user_tables()
    if len(user_tables) < 2:
        return
    linked = {r.from_table for r in model.relationships} | {r.to_table for r in model.relationships}
    with_measures = {m.table for m in model.measures}
    for t in user_tables:
        if t not in linked and t not in with_measures:
            yield Finding(
                "TABLE_NOT_RELATED",
                "info",
                t,
                "Tablonun ilişkisi ve measure'ı yok; bağımsız bir tablo (ör. parametre) değilse bağlamayı unutmuş olabilirsiniz.",
            )


# --- İlişki kuralları --------------------------------------------------------


@_rule
def relationship_many_to_many(model: ModelSnapshot) -> Iterable[Finding]:
    for r in model.relationships:
        if (r.cardinality or "").upper() in {"M:M", "MANY:MANY"}:
            yield Finding(
                "RELATIONSHIP_MANY_TO_MANY",
                "warning",
                f"{r.from_table}[{r.from_column}] -> {r.to_table}[{r.to_column}]",
                "Çok-çok (M:M) ilişki; sonuçların beklenenden farklı çıkma riski yüksek.",
            )


@_rule
def relationship_bidirectional(model: ModelSnapshot) -> Iterable[Finding]:
    for r in model.relationships:
        if (r.cross_filter or "").lower() in {"both", "bothdirections"}:
            yield Finding(
                "RELATIONSHIP_BIDIRECTIONAL",
                "warning",
                f"{r.from_table}[{r.from_column}] -> {r.to_table}[{r.to_column}]",
                "Çift yönlü filtre; performans ve belirsizlik riski taşır.",
            )


@_rule
def relationship_inactive(model: ModelSnapshot) -> Iterable[Finding]:
    for r in model.relationships:
        if not r.active:
            yield Finding(
                "RELATIONSHIP_INACTIVE",
                "info",
                f"{r.from_table}[{r.from_column}] -> {r.to_table}[{r.to_column}]",
                "Pasif ilişki; yalnızca USERELATIONSHIP ile kullanılır.",
            )


# --- Power Query kuralları ---------------------------------------------------

_HARDCODED_HOST = re.compile(r'"(localhost|127\.0\.0\.1|\d{1,3}(?:\.\d{1,3}){3})"', re.IGNORECASE)


@_rule
def query_secret(model: ModelSnapshot) -> Iterable[Finding]:
    for q in model.queries:
        keys = find_secret_keys(q.expression)
        if keys:
            yield Finding(
                "QUERY_SECRET",
                "error",
                f"{q.table} (Power Query)",
                f"Sorguda gizli değer içeren alan(lar) var: {', '.join(keys)}. "
                "Değer bu raporda gösterilmez; kimlik bilgilerini kaynak ayarlarında tutun.",
            )


@_rule
def query_hardcoded_host(model: ModelSnapshot) -> Iterable[Finding]:
    for q in model.queries:
        if _HARDCODED_HOST.search(q.expression):
            yield Finding(
                "QUERY_HARDCODED_HOST",
                "warning",
                f"{q.table} (Power Query)",
                "Sorgu sabit bir sunucu adresi (localhost veya IP) içeriyor; başka ortamda çalışmayabilir.",
            )


# --- Giriş noktası -----------------------------------------------------------


def lint(model: ModelSnapshot) -> list[Finding]:
    """Tüm kuralları çalıştırır; bulguları önem derecesine göre sıralar."""
    findings = [f for rule in _RULES for f in rule(model)]
    return sorted(findings, key=lambda f: (-SEVERITY_RANK[f.severity], f.rule, f.location))
