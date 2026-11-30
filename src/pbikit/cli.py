"""pbikit komut satırı arayüzü.

Komutlar:
  inspect   Model özetini ekrana yazar
  docs      Markdown model belgesi üretir
  lint      Denetim kurallarını çalıştırır (CI için çıkış kodu verir)
  snapshot  Modeli Git'te diff alınabilir JSON'a çevirir
  diff      İki JSON anlık görüntüsünü karşılaştırır

inspect, docs, lint ve snapshot hem .pbix hem .json girdisi kabul eder.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .diffing import diff_snapshots
from .docs import render_markdown
from .lint import SEVERITY_RANK, Finding, lint
from .model import ModelSnapshot, read_snapshot, write_snapshot
from .reader import load_model
from .summary import summary_lines
from .tsv import measures_tsv

_SEVERITY_LABEL = {"error": "HATA", "warning": "UYARI", "info": "BILGI"}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pbikit",
        description="Power BI .pbix modellerini incele, belgele, denetle ve Git'te karşılaştır.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("inspect", help="model özetini göster")
    p.add_argument("file", help=".pbix veya .json dosyası")

    p = sub.add_parser("docs", help="Markdown model belgesi üret")
    p.add_argument("file", help=".pbix veya .json dosyası")
    p.add_argument("-o", "--output", required=True, help="çıktı .md dosyası")

    p = sub.add_parser("lint", help="denetim kurallarını çalıştır")
    p.add_argument("file", help=".pbix veya .json dosyası")
    p.add_argument(
        "--fail-on",
        choices=["error", "warning", "info", "never"],
        default="error",
        help="bu önem düzeyinde veya üstünde bulgu varsa 1 ile çık (varsayılan: error)",
    )
    p.add_argument("--json", action="store_true", help="bulguları JSON olarak yaz")

    p = sub.add_parser("snapshot", help="modeli Git dostu JSON'a çevir")
    p.add_argument("file", help=".pbix veya .json dosyası")
    p.add_argument("-o", "--output", required=True, help="çıktı .json dosyası")

    p = sub.add_parser("diff", help="iki JSON anlık görüntüsünü karşılaştır")
    p.add_argument("old", help="eski .json dosyası")
    p.add_argument("new", help="yeni .json dosyası")

    p = sub.add_parser("measures", help="measure listesini TSV olarak dışa aktar (Excel'e yapıştırılabilir)")
    p.add_argument("file", help=".pbix, .json veya TMDL klasörü")
    p.add_argument("-o", "--output", help="çıktı .tsv dosyası (verilmezse ekrana yazılır)")

    return parser


def _print_summary(model: ModelSnapshot) -> None:
    print("\n".join(summary_lines(model)))


def _print_findings(findings: list[Finding]) -> None:
    if not findings:
        print("Bulgu yok.")
        return
    for f in findings:
        print(f"[{_SEVERITY_LABEL[f.severity]}] {f.rule}  {f.location}: {f.message}")
    counts = {s: sum(1 for f in findings if f.severity == s) for s in SEVERITY_RANK}
    print(
        f"\nToplam {len(findings)} bulgu "
        f"({counts['error']} hata, {counts['warning']} uyarı, {counts['info']} bilgi)"
    )


def _exit_code(findings: list[Finding], fail_on: str) -> int:
    if fail_on == "never":
        return 0
    threshold = SEVERITY_RANK[fail_on]
    return 1 if any(SEVERITY_RANK[f.severity] >= threshold for f in findings) else 0


def _configure_console() -> None:
    # Windows konsolunda Türkçe karakterler ve JSON çıktısı için.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def main(argv: list[str] | None = None) -> int:
    _configure_console()
    args = build_parser().parse_args(argv)
    try:
        if args.command == "diff":
            lines = diff_snapshots(read_snapshot(args.old), read_snapshot(args.new))
            print("\n".join(lines) if lines else "Fark yok.")
            return 0

        model = load_model(args.file)

        if args.command == "inspect":
            _print_summary(model)
            return 0

        if args.command == "snapshot":
            write_snapshot(model, args.output)
            print(f"Yazıldı: {args.output}")
            return 0

        if args.command == "measures":
            tsv = measures_tsv(model)
            if args.output:
                Path(args.output).write_text(tsv, encoding="utf-8", newline="\n")
                print(f"Yazıldı: {args.output} ({len(model.measures)} measure)")
            else:
                print(tsv, end="")
            return 0

        if args.command == "docs":
            findings = lint(model)
            Path(args.output).write_text(
                render_markdown(model, findings), encoding="utf-8", newline="\n"
            )
            print(f"Yazıldı: {args.output} ({len(findings)} bulgu)")
            return 0

        if args.command == "lint":
            findings = lint(model)
            if args.json:
                print(json.dumps([f.to_dict() for f in findings], ensure_ascii=False, indent=2))
            else:
                _print_findings(findings)
            return _exit_code(findings, args.fail_on)

    except (FileNotFoundError, ValueError) as exc:  # json.JSONDecodeError de ValueError'dır
        print(f"Hata: {exc}", file=sys.stderr)
        return 2

    return 2  # argparse zorunlu komut tanımladığı için buraya ulaşılmaz


if __name__ == "__main__":
    raise SystemExit(main())
