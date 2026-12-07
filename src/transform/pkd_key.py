"""Parse the official GUS PKD 2007 → PKD 2025 correspondence key (PDF) into a table.

Source: "Klucze powiązań – przejść z PKD 2007 na PKD 2025" (GUS, 01.2025)
https://bip.stat.gov.pl/download/gfx/bip/pl/defaultstronaopisowa/1843/1/1/klucze_powiazan_pkd_2007_pkd_2025_-01.2025.pdf

Part II of the PDF lists, for every PKD 2007 subclass, all PKD 2025 subclasses it maps to. Each
relation line ends with the relation type ("1  2" = one 2007 code split into 2) and, for 1:n splits,
the interpretive 1:1 choice is flagged "TAK". GUS uses that choice for automatic reclassification
from 2027-01-01, so we use it too.

Output columns: pkd2007, pkd2025, n_targets, is_primary (the single 1:1 target per pkd2007).

    python -m src.transform.pkd_key data/raw/gus_pkd_keys_2026-12-07/klucze_powiazan_pkd_2007_pkd_2025.pdf
"""
from __future__ import annotations

import argparse
import logging
import re
from pathlib import Path

import pandas as pd

from src import config

log = logging.getLogger(__name__)

CODE = r"\d{2}\.\d{2}\.[A-Z]"
CODE_RE = re.compile(CODE)
# a relation line ends with "<n> → <m>" (+ optional TAK), e.g. "... 1 → 2 TAK". The arrow is a
# private-use symbol-font glyph (U+F0F0) in the PDF text layer.
TERMINATOR_RE = re.compile(r"(\d+)\s*[→]\s*(\d+)\s*(?:\d+\s*)?(TAK)?\s*$")  # optional footnote digit
KEY_CSV = config.ROOT / "docs" / "reference" / "pkd_2007_to_2025_key.csv"


def _compact(code: str) -> str:
    return code.replace(".", "")


def parse_key_text(text: str) -> pd.DataFrame:
    """Parse part II text (as extracted by pypdf) into relation rows."""
    start = text.find("II. WZAJEMNE RELACJE")
    if start < 0:
        raise ValueError("part II header not found")
    lines = text[start:].splitlines()

    rows: list[dict] = []
    current_2007: str | None = None
    chunk: list[str] = []
    chunk_starts_indented = False
    for line in lines:
        if (
            not line.strip()
            or line.startswith("===")
            or re.fullmatch(r"\s*\d+\s*", line)
            or line.startswith("Kod PKD")
            or line.startswith("2007 Nazwa")
        ):
            continue  # blank lines, page markers, page numbers, repeated table header
        if not chunk:
            chunk_starts_indented = line.startswith(" ")
        chunk.append(line)
        term = TERMINATOR_RE.search(line)
        if not term or not CODE_RE.search(" ".join(chunk)):
            continue
        codes = CODE_RE.findall(" ".join(chunk))
        if len(codes) >= 2 and not chunk_starts_indented:
            current_2007, target = codes[0], codes[1]
        elif len(codes) == 1 and chunk_starts_indented and current_2007:
            target = codes[0]
        elif len(codes) == 1 and current_2007 is None:
            chunk = []
            continue
        else:
            # one code at line start without indentation: new 2007 row whose 2025 code sits on
            # the same line is impossible here, so treat as continuation target (rare layout case)
            target = codes[-1]
        rows.append(
            {
                "pkd2007": _compact(current_2007),
                "pkd2025": _compact(target),
                "n_targets": int(term.group(2)),
                "flag_tak": term.group(3) == "TAK",
            }
        )
        chunk = []
    df = pd.DataFrame(rows).drop_duplicates()
    # primary target: the only target for 1:1 / n:1, the TAK-flagged one for 1:n splits
    df["is_primary"] = (df["n_targets"] == 1) | df["flag_tak"]
    return df


def extract_pdf_text(pdf_path: Path) -> str:
    import pypdf

    reader = pypdf.PdfReader(str(pdf_path))
    return "\n".join(f"=== p{i + 1}\n" + (p.extract_text() or "") for i, p in enumerate(reader.pages))


def validate(df: pd.DataFrame) -> dict:
    primary = df[df["is_primary"]]
    per_code = primary.groupby("pkd2007").size()
    return {
        "relations": len(df),
        "pkd2007_codes": df["pkd2007"].nunique(),
        "pkd2025_codes": df["pkd2025"].nunique(),
        "codes_without_primary": sorted(set(df["pkd2007"]) - set(primary["pkd2007"])),
        "codes_with_multiple_primary": sorted(per_code[per_code > 1].index),
    }


def load_key() -> pd.DataFrame:
    """The committed, validated key (docs/reference/pkd_2007_to_2025_key.csv)."""
    return pd.read_csv(KEY_CSV, dtype=str).assign(
        n_targets=lambda d: d["n_targets"].astype(int),
        is_primary=lambda d: d["is_primary"].eq("True"),
        flag_tak=lambda d: d["flag_tak"].eq("True"),
    )


def primary_map() -> dict[str, str]:
    """PKD 2007 subclass → its single PKD 2025 subclass (official interpretive 1:1 key)."""
    k = load_key()
    return dict(k.loc[k["is_primary"], ["pkd2007", "pkd2025"]].itertuples(index=False, name=None))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf", type=Path)
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    df = parse_key_text(extract_pdf_text(args.pdf))
    report = validate(df)
    for k, v in report.items():
        log.info("%s: %s", k, v if not isinstance(v, list) else f"{len(v)} {v[:10]}")
    KEY_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(KEY_CSV, index=False)
    log.info("wrote %s", KEY_CSV)


if __name__ == "__main__":
    main()
