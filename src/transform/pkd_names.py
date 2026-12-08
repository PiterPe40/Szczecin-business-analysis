"""Official Polish PKD 2025 division names, parsed from the GUS classification PDF.

    python -m src.transform.pkd_names data/raw/gus_pkd_keys_<date>/KlasyfikacjaPKD2025.pdf

Writes docs/reference/pkd2025_divisions_pl.csv (division, official name). Short chart labels live in
src/viz/labels.py and are written by hand from these names.
"""
from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path

from src import config

OUT_CSV = config.ROOT / "docs" / "reference" / "pkd2025_divisions_pl.csv"
OUT_SUBCLASS_CSV = config.ROOT / "docs" / "reference" / "pkd2025_subclasses_pl.csv"
SUBCLASS_LINE = re.compile(r"(?:^|\s)(\d{2}\.\d{2}\.[A-Z])\s+(.+)$")
JUNK = re.compile(
    r"^(Struktura klasyfikacji \(wykaz grupowań\)|Dział Grupa Klasa Podklasa Nazwa grupowania|"
    r"II\. STRUKTURA.*|SEKCJA .*|\d{1,3})$"
)
CODE_LINE = re.compile(r"^\d{2}\.\d")
DIV_INLINE = re.compile(r"^\d{2} \d{2}\.\d")  # next single-group division starts on its own code line
UPPER = re.compile(r"^[A-ZĄĆĘŁŃÓŚŹŻ ,;()\-]+$")  # wrapped section headings


def _structure_lines(pdf: Path) -> list[str]:
    from pypdf import PdfReader

    reader = PdfReader(str(pdf))
    lines: list[str] = []
    started = False
    for page in reader.pages:
        text = page.extract_text() or ""
        if "II. STRUKTURA KLASYFIKACJI" in text and "Dział Grupa Klasa Podklasa" in text:
            started = True
        if not started:
            continue
        if "III. WYJAŚNIENIA DO PKD 2025" in text and lines:
            break
        lines += [ln.strip() for ln in text.splitlines()]
    return lines


def _starts_division(lines: list[str], j: int) -> bool:
    """A bare 'NN' is a division header only if the next code line belongs to NN (page numbers look the same)."""
    if not re.fullmatch(r"\d{2}", lines[j]):
        return False
    k = j + 1
    while k < len(lines) and not CODE_LINE.match(lines[k]) and not DIV_INLINE.match(lines[k]):
        k += 1
    return k < len(lines) and lines[k].startswith(lines[j] + ".")


def parse_division_names(lines: list[str]) -> dict[str, str]:
    """Two layouts: a bare 'NN' line followed by the name, or 'NN NN.N [NN.NN [NN.NN.X name]]'."""
    out: dict[str, str] = {}
    for i, line in enumerate(lines):
        m_bare = re.fullmatch(r"(\d{2})", line)
        m_inline = re.match(r"^(\d{2}) \1\.\d(?: \1\.\d\d)?(?: \1\.\d\d\.[A-Z])?\s*(.*)$", line)
        if not (m_bare or m_inline):
            continue
        code = (m_bare or m_inline).group(1)
        name = [m_inline.group(2)] if m_inline and m_inline.group(2) else []
        j = i + 1
        while j < len(lines) and not CODE_LINE.match(lines[j]) and not DIV_INLINE.match(lines[j])                 and not _starts_division(lines, j):
            if lines[j] and not JUNK.match(lines[j]) and not UPPER.match(lines[j]):
                name.append(lines[j])
            j += 1
        if m_bare and not _starts_division(lines, i):
            continue
        if name and code not in out:
            out[code] = re.sub(r"\s+", " ", " ".join(name)).strip()
    return out


def parse_subclass_names(lines: list[str]) -> dict[str, str]:
    """'NN.NN.X name' (possibly after class / group codes on the same line), continued on following lines."""
    out: dict[str, str] = {}
    for i, line in enumerate(lines):
        m = SUBCLASS_LINE.search(line)
        if not m:
            continue
        code = m.group(1).replace(".", "")
        name = [m.group(2)]
        j = i + 1
        while j < len(lines) and lines[j] and not CODE_LINE.match(lines[j]) and not DIV_INLINE.match(lines[j])                 and not JUNK.match(lines[j]) and not UPPER.match(lines[j]) and not re.fullmatch(r"\d{2}", lines[j]):
            name.append(lines[j])
            j += 1
        out.setdefault(code, re.sub(r"\s+", " ", " ".join(name)).strip())
    return out


def run(pdf: Path) -> Path:
    lines = _structure_lines(pdf)
    subclasses = parse_subclass_names(lines)
    with OUT_SUBCLASS_CSV.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["subclass", "name_pl_official"])
        for k in sorted(subclasses):
            w.writerow([k, subclasses[k]])
    names = parse_division_names(lines)
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["division", "name_pl_official"])
        for k in sorted(names):
            w.writerow([k, names[k]])
    return OUT_CSV


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf", type=Path)
    args = ap.parse_args()
    path = run(args.pdf)
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
