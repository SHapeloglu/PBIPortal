"""TMDL (Tabular Model Definition Language) okuyucusu.

Power BI Project (PBIP) ve Analysis Services modelleri TMDL klasörü olarak düz metin
saklanır. Bu okuyucu modeli .pbix ya da pbixray olmadan doğrudan dosyalardan çıkarır;
böylece Fabric/Git'ten gelen dışa aktarımlar aynı denetim ve belgeleme araçlarından geçer.

Kapsam: tablo, kolon, measure (tek satır ve ``` çok satırlı), partition (M kaynağı),
ilişki, `ref table` ve `///` açıklamaları. Diğer nesne türleri (rol, kültür, perspektif,
hiyerarşi, hesaplama grubu) bilerek yok sayılır.

Sözdizimi: Microsoft TMDL belgeleri ve bu depodaki TMDL kılavuzuna dayanır.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .model import Column, Measure, ModelSnapshot, Query, Relationship

_NAME = r"('(?:[^']|'')+'|[^\s='][^\s=]*)"
_DECL = re.compile(rf"^([A-Za-z]+)\s+{_NAME}(?:\s*=\s*(.*))?$")
_PROP = re.compile(r"^([A-Za-z_]\w*)\s*:\s*(.*)$")
_ASSIGN = re.compile(r"^([A-Za-z_]\w*)\s*=\s*(.*)$")
_REF = re.compile(r"^('(?:[^']|'')+'|[^.'\s]+)\.('(?:[^']|'')+'|\S+)$")
_FENCE = "```"


@dataclass
class Node:
    kind: str
    name: str | None = None
    value: str | None = None
    indent: int = 0
    doc: str | None = None
    children: list[Node] = field(default_factory=list)


# --- Biçimlendirme yardımcıları ---------------------------------------------


def _indent(line: str) -> int:
    """Her 4 boşluk veya bir sekme bir girinti düzeyidir."""
    expanded = line.expandtabs(4)
    return (len(expanded) - len(expanded.lstrip(" "))) // 4


def _unquote(token: str) -> str:
    token = token.strip()
    if len(token) >= 2 and token[0] == "'" and token[-1] == "'":
        return token[1:-1].replace("''", "'")
    return token


def _dedent(lines: list[str]) -> str:
    nonblank = [line for line in lines if line.strip()]
    if not nonblank:
        return ""
    common = min(_indent(line) for line in nonblank)
    out = []
    for line in lines:
        expanded = line.expandtabs(4)
        out.append(expanded[common * 4 :].rstrip() if line.strip() else "")
    return "\n".join(out).strip("\n")


def _read_fence(lines: list[str], start: int) -> tuple[str, int]:
    body: list[str] = []
    i = start
    while i < len(lines) and lines[i].strip() != _FENCE:
        body.append(lines[i])
        i += 1
    return _dedent(body), i + 1  # kapanış ``` satırını atla


def _read_deeper(lines: list[str], start: int, parent_indent: int) -> tuple[str, int]:
    """parent_indent'ten daha derin satırları okur (boş satırlar dahil)."""
    body: list[str] = []
    i = start
    while i < len(lines):
        raw = lines[i]
        if raw.strip() and _indent(raw) <= parent_indent:
            break
        body.append(raw)
        i += 1
    while body and not body[-1].strip():
        body.pop()
    return _dedent(body), i


# --- Ayrıştırıcı ------------------------------------------------------------


def _parse_head(
    lines: list[str], i: int, indent: int, text: str, doc: str | None
) -> tuple[Node, int]:
    if text.startswith("ref "):
        return Node(kind="ref", value=text[4:].strip(), indent=indent, doc=doc), i + 1

    m = _DECL.match(text)
    if m:
        kind, name, rest = m.group(1), _unquote(m.group(2)), m.group(3)
        node = Node(kind=kind, name=name, indent=indent, doc=doc)
        next_i = i + 1
        if rest is not None:
            rest = rest.strip()
            if rest == _FENCE:
                node.value, next_i = _read_fence(lines, i + 1)
            elif rest == "":
                node.value, next_i = _read_deeper(lines, i + 1, indent)
            else:
                node.value = rest
        node.children, next_i = _parse_nodes(lines, next_i, indent)
        return node, next_i

    m = _PROP.match(text)
    if m:
        return Node(kind="prop", name=m.group(1), value=m.group(2).strip(), indent=indent, doc=doc), i + 1

    m = _ASSIGN.match(text)
    if m:
        key, rest = m.group(1), m.group(2).strip()
        next_i = i + 1
        if rest == _FENCE:
            value, next_i = _read_fence(lines, i + 1)
        elif rest == "":
            value, next_i = _read_deeper(lines, i + 1, indent)
        else:
            value = rest
        return Node(kind="prop", name=key, value=value, indent=indent, doc=doc), next_i

    return Node(kind="flag", name=text, indent=indent, doc=doc), i + 1


def _parse_nodes(lines: list[str], i: int, parent_indent: int) -> tuple[list[Node], int]:
    nodes: list[Node] = []
    doc_lines: list[str] = []
    while i < len(lines):
        raw = lines[i]
        text = raw.strip()
        if not text:
            i += 1
            continue
        indent = _indent(raw)
        if indent <= parent_indent:
            break
        if text.startswith("///"):
            doc_lines.append(text[3:].strip())
            i += 1
            continue
        doc = "\n".join(doc_lines) or None
        doc_lines = []
        node, i = _parse_head(lines, i, indent, text, doc)
        nodes.append(node)
    return nodes, i


def parse_tmdl(text: str) -> list[Node]:
    """Bir TMDL metnini üst düzey düğümlerin listesine çevirir."""
    nodes, _ = _parse_nodes(text.splitlines(), 0, -1)
    return nodes


def parse_tmdl_file(path: Path) -> list[Node]:
    return parse_tmdl(path.read_text(encoding="utf-8-sig"))


# --- Modele eşleme ----------------------------------------------------------


def _props(node: Node) -> dict[str, str]:
    out: dict[str, str] = {}
    for child in node.children:
        if child.kind == "prop" and child.name is not None:
            out[child.name] = child.value or ""
        elif child.kind == "flag" and child.name is not None:
            out[child.name] = "true"
    return out


def _ref(text: str | None) -> tuple[str, str] | None:
    """Tablo.Kolon veya 'Tablo'.'Kolon' başvurusunu (tablo, kolon) olarak ayırır."""
    if not text:
        return None
    m = _REF.match(text.strip())
    if not m:
        return None
    return _unquote(m.group(1)), _unquote(m.group(2))


_CROSS_FILTER = {"onedirection": "Single", "bothdirections": "Both", "automatic": "Automatic"}


def _cardinality(props: dict[str, str]) -> str:
    # TMDL varsayılanı: fromCardinality many, toCardinality one (çoktan-bire).
    from_c = props.get("fromCardinality", "many").lower()
    to_c = props.get("toCardinality", "one").lower()
    return {
        ("many", "one"): "M:1",
        ("one", "many"): "1:M",
        ("one", "one"): "1:1",
        ("many", "many"): "M:M",
    }.get((from_c, to_c), "M:1")


def _relationship(node: Node) -> Relationship | None:
    props = _props(node)
    frm = _ref(props.get("fromColumn"))
    to = _ref(props.get("toColumn"))
    if frm is None or to is None:
        return None
    cross = props.get("crossFilteringBehavior", "oneDirection")
    return Relationship(
        from_table=frm[0],
        from_column=frm[1],
        to_table=to[0],
        to_column=to[1],
        active=props.get("isActive", "true").lower() != "false",
        cardinality=_cardinality(props),
        cross_filter=_CROSS_FILTER.get(cross.lower(), cross),
    )


def _collect_table(node: Node, out: ModelSnapshot) -> None:
    assert node.name is not None
    out.tables.append(node.name)
    for child in node.children:
        if child.kind == "measure" and child.name is not None:
            props = _props(child)
            out.measures.append(
                Measure(
                    table=node.name,
                    name=child.name,
                    expression=child.value or "",
                    folder=props.get("displayFolder"),
                    description=child.doc,
                    format_string=props.get("formatString"),
                )
            )
        elif child.kind == "column" and child.name is not None:
            out.columns.append(
                Column(table=node.name, name=child.name, dtype=_props(child).get("dataType"))
            )
        elif child.kind == "partition" and child.name is not None:
            source = _props(child).get("source")
            if source is not None:
                out.queries.append(Query(table=node.name, expression=source))
        elif child.kind == "relationship":
            rel = _relationship(child)
            if rel is not None:
                out.relationships.append(rel)


def _collect(nodes: list[Node], out: ModelSnapshot) -> None:
    for node in nodes:
        if node.kind == "table" and node.name is not None:
            _collect_table(node, out)
        elif node.kind == "relationship":
            rel = _relationship(node)
            if rel is not None:
                out.relationships.append(rel)


def resolve_definition(path: str | Path) -> tuple[Path, str]:
    """Verilen yoldan TMDL 'definition' klasörünü ve model adını bulur.

    Kabul edilenler: .pbip dosyası, *.SemanticModel klasörü, definition klasörü.
    """
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Yol bulunamadı: {p}")

    if p.is_file() and p.suffix.lower() == ".pbip":
        models = [d for d in p.parent.glob("*.SemanticModel") if (d / "definition").is_dir()]
        if len(models) != 1:
            raise ValueError(
                f"{p.name} klasöründe tek bir *.SemanticModel bekleniyordu, bulunan: {len(models)}. "
                "Model klasörünü doğrudan verin."
            )
        return models[0] / "definition", models[0].name

    if p.is_dir():
        if p.name == "definition" or (p / "tables").is_dir() or (p / "model.tmdl").is_file():
            return p, p.parent.name
        if (p / "definition").is_dir():
            return p / "definition", p.name

    raise ValueError(f"TMDL modeli bulunamadı: {p}")


def load_tmdl(path: str | Path) -> ModelSnapshot:
    """TMDL klasöründen (PBIP semantic model veya Analysis Services) ModelSnapshot üretir."""
    definition, source = resolve_definition(path)
    out = ModelSnapshot(source=source)

    model_file = definition / "model.tmdl"
    if model_file.is_file():
        for node in parse_tmdl_file(model_file):
            if node.kind == "ref" and node.value:
                m = re.match(r"^table\s+(.+)$", node.value)
                if m:
                    out.tables.append(_unquote(m.group(1)))

    for table_file in sorted((definition / "tables").glob("*.tmdl")):
        _collect(parse_tmdl_file(table_file), out)

    rel_file = definition / "relationships.tmdl"
    if rel_file.is_file():
        _collect(parse_tmdl_file(rel_file), out)

    out.tables = sorted(set(out.tables))
    return out
