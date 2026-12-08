"""Raw CEIDG snapshot → one pseudonymised interim table of businesses.

Two raw inputs (see src/ingest/ceidg.py):
* reports/zarejestrowane_<woj>_<date>.zip — LIVING businesses (active / suspended / civil-partnership-only)
* details.jsonl                            — DEREGISTERED businesses from the API (start >= ingest start_year)

Output: data/interim/ceidg_firms_<area>_<snapshot>.parquet, one row per business entry.

Personal data policy (CLAUDE.md): names, NIP/REGON, phone, e-mail, www and company name are dropped.
NIP/REGON only feed `firm_key`, a pseudonymous (not anonymous) key: an unsalted SHA-1 of
NIP/REGON + start date, used to de-duplicate the two sources. NIP space is small, so the hash can be
reversed by brute force — treat `firm_key` as personal data and never publish it. The business
address is kept *locally* (data/ is git-ignored) because stage 3 needs it for geocoding; it must
never be published at record level.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import zipfile
from pathlib import Path

import pandas as pd

from src import config
from src.transform import pkd

log = logging.getLogger(__name__)

DATE_COLS = ["start_date", "end_date", "deregistration_date", "suspension_date", "resumption_date"]

REPORT_STATUS_MAP = {
    "Aktywny": "AKTYWNY",
    "Zawieszony": "ZAWIESZONY",
    "Działalność prowadzona wyłącznie w formie spółki cywilnej": "WYLACZNIE_W_FORMIE_SPOLKI",
    "Oczekuje na rozpoczęcie działalności": "OCZEKUJE_NA_ROZPOCZECIE_DZIALANOSCI",
    "Wykreślony": "WYKRESLONY",
}


def firm_key(nip: str | None, regon: str | None, start: str | None) -> str:
    """Stable pseudonymous key of a business entry: hash(NIP or REGON | start date)."""
    ident = (str(nip).strip() if nip and str(nip) != "nan" else "") or (str(regon).strip() if regon and str(regon) != "nan" else "")
    return hashlib.sha1(f"{ident}|{start or ''}".encode()).hexdigest()[:20]


def _pkd_fields(main_code: str | None, all_codes: list[str], pkd_year: str | None) -> dict:
    main = pkd.normalize_code(main_code)
    codes = sorted({c for c in (pkd.normalize_code(x) for x in all_codes) if c} | ({main} if main else set()))
    main25 = pkd.to_pkd2025(main, pkd_year)
    return {
        # as registered (classification given by pkd_year)
        "pkd_year": pkd_year,
        "pkd_main": main,
        "pkd_all": codes,
        "n_pkd": len(codes),
        # unified to PKD 2025 — use these for any cross-business comparison
        "pkd2025_main": main25,
        "pkd2025_division": pkd.division(main25),
        "pkd2025_section": pkd.section_pkd2025(main25),
        "pkd2025_all": sorted({c for c in (pkd.to_pkd2025(x, pkd_year) for x in codes) if c}),
    }


# --------------------------------------------------------------------------- API (deregistered)
def flatten_firm(firm: dict) -> dict:
    """One /firma record → flat row without personal data."""
    addr = firm.get("adresDzialalnosci") or {}
    owner = firm.get("wlasciciel") or {}
    main = firm.get("pkdGlowny") or {}
    pkd_year = str(firm.get("rokPkd") or "").strip() or None
    end_date = firm.get("dataZakonczenia") or firm.get("dataWykreslenia")
    row = {
        "firm_key": firm_key(owner.get("nip"), owner.get("regon"), firm.get("dataRozpoczecia")),
        "ceidg_id": str(firm.get("id", "")).upper(),
        "source": "api",
        "status": firm.get("status"),
        "start_date": firm.get("dataRozpoczecia"),
        "end_date": end_date,
        "end_date_source": "dataZakonczenia" if firm.get("dataZakonczenia") else ("dataWykreslenia" if end_date else None),
        "deregistration_date": firm.get("dataWykreslenia"),
        "suspension_date": firm.get("dataZawieszenia"),
        "resumption_date": firm.get("dataWznowienia"),
        "pkd_main_name": main.get("nazwa"),
        **_pkd_fields(main.get("kod"), [p.get("kod") for p in firm.get("pkd") or []], pkd_year),
        "is_civil_partnership_member": bool(firm.get("spolki")),
        "addr_ulica": addr.get("ulica"),
        "addr_budynek": addr.get("budynek"),
        "addr_kod": addr.get("kod"),
        "addr_miasto": addr.get("miasto"),
        "addr_gmina": addr.get("gmina"),
        "addr_powiat": addr.get("powiat"),
        "addr_terc": addr.get("terc"),
        "addr_simc": addr.get("simc"),
        "addr_ulic": addr.get("ulic"),
    }
    return row


def load_api_details(path: Path, area_terc: str | None) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    with open(path, encoding="utf-8") as fh:
        rows = [flatten_firm(json.loads(line)) for line in fh if line.strip()]
    df = pd.DataFrame(rows).drop_duplicates("ceidg_id", keep="last")
    if area_terc:
        df["in_area"] = df["addr_terc"].fillna("").str.startswith(area_terc)
        log.info("API: TERC %s keeps %s of %s records", area_terc, int(df["in_area"].sum()), len(df))
    else:
        df["in_area"] = True
    return df


# --------------------------------------------------------------------------- reports (living)
def latest_report(snapshot_dir: Path, voivodeship: str) -> Path | None:
    files = sorted((snapshot_dir / "reports").glob(f"zarejestrowane_{voivodeship}_*.zip"))
    return files[-1] if files else None


def read_report(zip_path: Path) -> pd.DataFrame:
    with zipfile.ZipFile(zip_path) as z:
        name = z.namelist()[0]
        with z.open(name) as fh:
            return pd.read_csv(fh, sep=";", dtype=str, encoding="utf-8-sig")


def report_to_rows(raw: pd.DataFrame, gmina: str | None = None, *, column: str = "Gmina",
                   value: str | None = None) -> pd.DataFrame:
    """Living-business report rows for one area → our schema (personal columns dropped).

    Default: filter on `Gmina == gmina`. For city counties use column="Powiat" (Poznań's register also
    uses the old district gminas 'Poznań-Jeżyce' etc., all inside powiat Poznań).
    """
    r = raw[raw[column].eq(value if value is not None else gmina)].copy()
    others = r["PozostaleKodyPkd"].fillna("").str.split(r"\$##\$", regex=True)
    out = pd.DataFrame(
        {
            "firm_key": [firm_key(n, g, s) for n, g, s in zip(r["Nip"], r["Regon"], r["DataRozpoczeciaDzialalnosci"])],
            "ceidg_id": None,
            "source": "report",
            "status": r["StatusDzialalnosci"].map(REPORT_STATUS_MAP).fillna(r["StatusDzialalnosci"]),
            "start_date": r["DataRozpoczeciaDzialalnosci"],
            "end_date": r["DataZakonczeniaDzialalnosci"],
            "end_date_source": r["DataZakonczeniaDzialalnosci"].notna().map({True: "dataZakonczenia", False: None}),
            "deregistration_date": None,
            "suspension_date": r["DataZawieszeniaDzialalnosci"],
            "resumption_date": r["DataWznowieniaDzialalnosci"],
            "pkd_main_name": None,
            "is_civil_partnership_member": None,
            "addr_ulica": r["Ulica"],
            "addr_budynek": r["NrBudynku"],
            "addr_kod": r["KodPocztowy"],
            "addr_miasto": r["Miejscowosc"],
            "addr_gmina": r["Gmina"],
            "addr_powiat": r["Powiat"],
            "addr_terc": None,
            "addr_simc": None,
            "addr_ulic": None,
            "in_area": True,
        }
    )
    pk = [_pkd_fields(m, o, y) for m, o, y in zip(r["GlownyKodPkd"], others, r["RokPKD"])]
    out = pd.concat([out.reset_index(drop=True), pd.DataFrame(pk)], axis=1)
    return out


# --------------------------------------------------------------------------- combine
def build_firms_table(living: pd.DataFrame, closed: pd.DataFrame) -> pd.DataFrame:
    """Union of both sources. A business closed after the report was generated appears in both:
    the API record (newer, has the end date) wins."""
    if not living.empty and not closed.empty:
        overlap = living["firm_key"].isin(set(closed["firm_key"]))
        if overlap.any():
            log.info("dropped %s report rows already present as deregistered in the API", int(overlap.sum()))
        living = living[~overlap]
    frames = [f for f in (closed, living) if not f.empty]
    if not frames:
        return pd.DataFrame()
    df = pd.concat(frames, ignore_index=True)
    for col in DATE_COLS:
        df[col] = pd.to_datetime(df[col], errors="coerce")
    return df.reset_index(drop=True)


def run(
    snapshot: str,
    area_slug: str = "szczecin",
    gmina: str = config.SZCZECIN_GMINA,
    voivodeship: str = "zachodniopomorskie",
    area_terc: str | None = config.SZCZECIN_TERC,
) -> Path:
    snap_dir = config.RAW_DIR / f"ceidg_{area_slug}_{snapshot}"
    report = latest_report(snap_dir, voivodeship)
    if report is None:
        raise SystemExit(f"no living-business report in {snap_dir / 'reports'} — run `python -m src.ingest.ceidg reports`")
    living = report_to_rows(read_report(report), gmina)
    closed = load_api_details(snap_dir / "details.jsonl", area_terc)
    log.info("living (report %s): %s rows, deregistered (API): %s rows", report.name, len(living), len(closed))
    df = build_firms_table(living, closed)
    df["snapshot_date"] = pd.Timestamp(snapshot)
    df["report_file"] = report.name
    out = config.INTERIM_DIR / f"ceidg_firms_{area_slug}_{snapshot}.parquet"
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out, index=False)
    log.info("wrote %s (%s rows)", out, len(df))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--snapshot", required=True)
    ap.add_argument("--area-slug", default="szczecin")
    ap.add_argument("--gmina", default=config.SZCZECIN_GMINA)
    ap.add_argument("--voivodeship", default="zachodniopomorskie")
    ap.add_argument("--area-terc", default=config.SZCZECIN_TERC)
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    run(args.snapshot, args.area_slug, args.gmina, args.voivodeship, args.area_terc)


if __name__ == "__main__":
    main()
