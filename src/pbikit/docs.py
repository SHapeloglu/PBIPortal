"""Model belgesini Markdown olarak üretir.

Çıktı Git'te tutulacak şekilde tasarlandı: sıralı, kararlı ve gizli değer içermez.
"""

from __future__ import annotations

from .lint import Finding
from .model import ModelSnapshot, is_auto_table
from .security import mask_secrets

_SEVERITY_TR = {"error": "Hata", "warning": "Uyarı", "info": "Bilgi"}


def _cell(text: str | None) -> str:
    if text is None or str(text).strip() == "":
        return "—"
    return str(text).replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def _code(text: str, lang: str) -> str:
    body = mask_secrets(text).strip("\n")
    return f"```{lang}\n{body}\n```\n"


def render_markdown(model: ModelSnapshot, findings: list[Finding] | None = None) -> str:
    out: list[str] = []
    add = out.append

    user_tables = model.user_tables()
    auto_tables = sorted(t for t in model.tables if is_auto_table(t))
    columns = [c for c in model.columns if not is_auto_table(c.table)]

    add(f"# {model.source} — model belgesi\n")
    add("> Bu belge `pbikit docs` ile üretildi. Elle düzenlemeyin; modeli yeniden üretin.\n")

    add("## Özet\n")
    add("| Öğe | Sayı |")
    add("|---|---:|")
    add(f"| Tablo (otomatik tarih tabloları hariç) | {len(user_tables)} |")
    add(f"| Kolon | {len(columns)} |")
    add(f"| Measure | {len(model.measures)} |")
    add(f"| İlişki | {len(model.relationships)} |")
    add(f"| Power Query sorgusu | {len(model.queries)} |")
    if model.model_size_bytes is not None:
        add(f"| Model boyutu | {model.model_size_bytes:,} bayt |")
    add("")

    if findings is not None:
        add("## Denetim bulguları\n")
        if not findings:
            add("Bulgu yok.\n")
        else:
            add("| Önem | Kural | Konum | Açıklama |")
            add("|---|---|---|---|")
            for f in findings:
                add(f"| {_SEVERITY_TR[f.severity]} | `{f.rule}` | {_cell(f.location)} | {_cell(f.message)} |")
            add("")

    add("## Tablolar\n")
    if not user_tables:
        add("_Tablo yok._\n")
    for t in user_tables:
        add(f"### {t}\n")
        cols = [c for c in columns if c.table == t]
        if cols:
            add("| Kolon | Veri tipi |")
            add("|---|---|")
            for c in sorted(cols, key=lambda c: c.name):
                add(f"| {_cell(c.name)} | {_cell(c.dtype)} |")
            add("")
        else:
            add("_Kolon bilgisi yok._\n")
        for q in (q for q in model.queries if q.table == t):
            add("**Power Query:**\n")
            add(_code(q.expression, "m"))

    add("## Measure'lar\n")
    if not model.measures:
        add("_Measure yok._\n")
    for t in sorted({m.table for m in model.measures}):
        add(f"### {t}\n")
        for m in sorted((m for m in model.measures if m.table == t), key=lambda m: m.name):
            add(f"#### {m.name}\n")
            meta = []
            if m.folder:
                meta.append(f"Klasör: {m.folder}")
            if m.description:
                meta.append(f"Açıklama: {m.description}")
            if meta:
                add("_" + " · ".join(meta) + "_\n")
            add(_code(m.expression, "dax"))

    add("## İlişkiler\n")
    if not model.relationships:
        add("_İlişki yok._\n")
    else:
        add("| Kaynak | Hedef | Kardinalite | Filtre | Aktif |")
        add("|---|---|---|---|---|")
        for r in sorted(model.relationships, key=lambda r: r.key()):
            add(
                f"| {_cell(f'{r.from_table}[{r.from_column}]')} "
                f"| {_cell(f'{r.to_table}[{r.to_column}]')} "
                f"| {_cell(r.cardinality)} | {_cell(r.cross_filter)} "
                f"| {'Evet' if r.active else 'Hayır'} |"
            )
        add("")

    if auto_tables:
        add("## Otomatik tablolar\n")
        add("Power BI tarafından oluşturuldu: " + ", ".join(f"`{t}`" for t in auto_tables) + "\n")

    return "\n".join(out)
