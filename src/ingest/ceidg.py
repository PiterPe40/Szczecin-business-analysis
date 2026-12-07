"""CEIDG Hurtownia Danych API v3 ingest.

API facts (verified against the official integrator docs v1.4, 27.11.2025 and the OpenAPI
spec, both in docs/reference/ and summarised in docs/data_sources.md):

* base URL  https://dane.biznes.gov.pl/api/ceidg/v3, auth: ``Authorization: Bearer <JWT>``
* limit     1000 requests / 60 minutes (HTTP 429 when exceeded)
* /firmy    list search; filters gmina[], miasto[], pkd[], status[], dataod/datado
            (= business START date range), page, limit. Returns id, address (incl. terc),
            status, dataRozpoczecia — but NO PKD and NO end dates.
* /firma    details; ``ids`` may be repeated to fetch several records in one call.
            Returns pkd[], pkdGlowny, rokPkd, dataZakonczenia, dataWykreslenia, ...

Pipeline (resumable, idempotent, one snapshot folder per download date):

  1. ``list``    — page /firmy for the gmina in start-date windows → list.jsonl
  2. ``details`` — batch /firma?ids=... for every listed id     → details.jsonl
  3. ``reports`` — list the ready-made CSV reports (/raporty)    → reports.json

Raw files land in data/raw/ceidg_<area>_<snapshot>/ and are never modified afterwards
(details.jsonl is only appended to while the snapshot is being built).

Usage:
    python -m src.ingest.ceidg all --snapshot 2026-12-07
    python -m src.ingest.ceidg list --start-year 2015 --end-year 2016 --budget 50
"""
from __future__ import annotations

import argparse
import calendar
import json
import logging
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Iterator
from urllib.parse import parse_qsl, urlparse

from src import config
from src.ingest.http_client import BudgetExhausted, PoliteClient

log = logging.getLogger("ceidg")

ALL_STATUSES = [
    "AKTYWNY",
    "WYKRESLONY",
    "ZAWIESZONY",
    "OCZEKUJE_NA_ROZPOCZECIE_DZIALANOSCI",
    "WYLACZNIE_W_FORMIE_SPOLKI",
]


@dataclass
class IngestParams:
    """Parameters of one CEIDG pull. Change these to re-run for another area (phase 2 ready)."""

    snapshot: str = field(default_factory=lambda: date.today().isoformat())
    gmina: list[str] = field(default_factory=lambda: [config.SZCZECIN_GMINA])
    area_slug: str = "szczecin"
    pkd: list[str] | None = None  # e.g. ["5610A", "9602Z"]; None = all industries
    start_year: int = 1980
    end_year: int = field(default_factory=lambda: date.today().year)
    page_limit: int = 50  # records per /firmy page (doc examples use 25–50)
    details_batch: int = 25  # ids per /firma call
    split_threshold: int = 10_000  # split a yearly window into months above this count

    @property
    def snapshot_dir(self) -> Path:
        return config.RAW_DIR / f"ceidg_{self.area_slug}_{self.snapshot}"


def make_client(params: IngestParams, budget: int | None) -> PoliteClient:
    if not config.CEIDG_API_TOKEN:
        raise SystemExit(
            "CEIDG_API_TOKEN missing. Register at https://dane.biznes.gov.pl, then put the token in .env "
            "(see .env.example)."
        )
    return PoliteClient(
        base_url=config.CEIDG_BASE_URL,
        headers={"Authorization": f"Bearer {config.CEIDG_API_TOKEN}", "Accept": "application/json"},
        cache_dir=params.snapshot_dir / "http_cache",
        max_requests_per_hour=config.CEIDG_MAX_REQUESTS_PER_HOUR,
        request_budget=budget,
    )


# --------------------------------------------------------------------------- state
def _state_path(params: IngestParams) -> Path:
    return params.snapshot_dir / "state.json"


def load_state(params: IngestParams) -> dict:
    path = _state_path(params)
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"windows_done": {}, "details_missing": []}


def save_state(params: IngestParams, state: dict) -> None:
    path = _state_path(params)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


# --------------------------------------------------------------------------- list step
def _window_params(params: IngestParams, start: date, end: date) -> dict:
    query: dict = {
        "gmina": params.gmina,
        "status": ALL_STATUSES,
        "dataod": start.isoformat(),
        "datado": end.isoformat(),
        "limit": params.page_limit,
    }
    if params.pkd:
        query["pkd"] = params.pkd
    return query


def iter_firmy_pages(client: PoliteClient, query: dict) -> Iterator[dict]:
    """Yield /firmy response pages, following links.next until exhausted."""
    current = dict(query)
    seen: set[tuple] = set()
    collected = 0
    while True:
        key = tuple(sorted((k, str(v)) for k, v in current.items()))
        if key in seen:
            return
        seen.add(key)
        page = client.get_json("firmy", current)
        if not page or not page.get("firmy"):
            return
        yield page
        collected += len(page["firmy"])
        if collected >= int(page.get("count") or 0):
            return
        nxt = (page.get("links") or {}).get("next")
        if not nxt:
            return
        # Rebuild params from the next link so requests go to our base URL and cache keys stay stable.
        nxt_params: dict = {}
        for k, v in parse_qsl(urlparse(nxt).query):
            nxt_params.setdefault(k, []).append(v)
        current = {k: (v if len(v) > 1 or k in ("gmina", "status", "pkd", "miasto") else v[0]) for k, v in nxt_params.items()}


def _month_windows(year: int) -> list[tuple[date, date]]:
    return [(date(year, m, 1), date(year, m, calendar.monthrange(year, m)[1])) for m in range(1, 13)]


def fetch_window(client: PoliteClient, params: IngestParams, start: date, end: date, out) -> int:
    n = 0
    for page in iter_firmy_pages(client, _window_params(params, start, end)):
        for firm in page["firmy"]:
            out.write(json.dumps(firm, ensure_ascii=False) + "\n")
            n += 1
    return n


def run_list(client: PoliteClient, params: IngestParams) -> None:
    state = load_state(params)
    params.snapshot_dir.mkdir(parents=True, exist_ok=True)
    with open(params.snapshot_dir / "list.jsonl", "a", encoding="utf-8") as out:
        for year in range(params.start_year, params.end_year + 1):
            if str(year) in state["windows_done"]:
                continue
            # Probe the yearly window with limit=1 to read `count` cheaply.
            probe = client.get_json("firmy", {**_window_params(params, date(year, 1, 1), date(year, 12, 31)), "limit": 1})
            count = int(probe.get("count") or 0) if probe else 0
            if count == 0:
                n = 0
            elif count > params.split_threshold:
                log.info("year %s: %s firms → splitting into months", year, count)
                n = sum(fetch_window(client, params, s, e, out) for s, e in _month_windows(year))
            else:
                n = fetch_window(client, params, date(year, 1, 1), date(year, 12, 31), out)
            out.flush()
            state["windows_done"][str(year)] = {"count_reported": count, "fetched": n}
            save_state(params, state)
            log.info("year %s: reported %s, fetched %s (requests so far: %s)", year, count, n, client.requests_made)


# --------------------------------------------------------------------------- details step
def _read_ids(path: Path) -> list[str]:
    if not path.exists():
        return []
    ids: list[str] = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                ids.append(json.loads(line)["id"])
    return ids


def run_details(client: PoliteClient, params: IngestParams) -> None:
    state = load_state(params)
    listed = list(dict.fromkeys(_read_ids(params.snapshot_dir / "list.jsonl")))  # dedupe, keep order
    done = {i.upper() for i in _read_ids(params.snapshot_dir / "details.jsonl")}
    missing = {i.upper() for i in state.get("details_missing", [])}
    todo = [i for i in listed if i.upper() not in done and i.upper() not in missing]
    log.info("details: %s listed, %s done, %s to fetch", len(listed), len(done), len(todo))

    with open(params.snapshot_dir / "details.jsonl", "a", encoding="utf-8") as out:
        for start in range(0, len(todo), params.details_batch):
            batch = todo[start : start + params.details_batch]
            resp = client.get_json("firma", {"ids": batch}, use_cache=False)
            got = (resp or {}).get("firma") or []
            for firm in got:
                out.write(json.dumps(firm, ensure_ascii=False) + "\n")
            out.flush()
            got_ids = {f["id"].upper() for f in got}
            lost = [i for i in batch if i.upper() not in got_ids]
            if lost:
                state.setdefault("details_missing", []).extend(lost)
                save_state(params, state)
            if (start // params.details_batch) % 20 == 0:
                log.info("details: %s/%s (requests: %s)", start + len(batch), len(todo), client.requests_made)


# --------------------------------------------------------------------------- reports step
def run_reports(client: PoliteClient, params: IngestParams) -> None:
    resp = client.get_json("raporty")
    params.snapshot_dir.mkdir(parents=True, exist_ok=True)
    (params.snapshot_dir / "reports.json").write_text(json.dumps(resp, ensure_ascii=False, indent=2), encoding="utf-8")
    for r in (resp or {}).get("raporty", []):
        log.info("report: %s (%s)", r.get("nazwa"), r.get("format"))


# --------------------------------------------------------------------------- CLI
def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["list", "details", "reports", "all"])
    ap.add_argument("--snapshot", default=date.today().isoformat(), help="snapshot date (folder name), default today")
    ap.add_argument("--gmina", nargs="+", default=[config.SZCZECIN_GMINA])
    ap.add_argument("--area-slug", default="szczecin")
    ap.add_argument("--pkd", nargs="*", default=None)
    ap.add_argument("--start-year", type=int, default=1980)
    ap.add_argument("--end-year", type=int, default=date.today().year)
    ap.add_argument("--page-limit", type=int, default=50)
    ap.add_argument("--details-batch", type=int, default=25)
    ap.add_argument("--budget", type=int, default=None, help="max HTTP requests in this run (resume later)")
    args = ap.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    params = IngestParams(
        snapshot=args.snapshot,
        gmina=args.gmina,
        area_slug=args.area_slug,
        pkd=args.pkd,
        start_year=args.start_year,
        end_year=args.end_year,
        page_limit=args.page_limit,
        details_batch=args.details_batch,
    )
    client = make_client(params, args.budget)
    try:
        if args.step in ("reports", "all"):
            run_reports(client, params)
        if args.step in ("list", "all"):
            run_list(client, params)
        if args.step in ("details", "all"):
            run_details(client, params)
    except BudgetExhausted as exc:
        log.warning("%s — progress saved, re-run the same command to resume.", exc)
    log.info("done, %s HTTP requests made", client.requests_made)


if __name__ == "__main__":
    main()
