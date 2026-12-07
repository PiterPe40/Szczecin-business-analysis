"""Pipeline tests on synthetic records shaped like the documented CEIDG v3 responses (no real data)."""
from __future__ import annotations

import json

import pandas as pd
import pytest

from src.analysis.survival import SurvivalParams, cohort_survival, prepare_durations, survival_table
from src.ingest import ceidg
from src.ingest.http_client import PoliteClient, _flatten_params
from src.transform import pkd
from src.transform.ceidg_clean import build_firms_table, flatten_firm

SNAP = "2026-12-07"


def firm(i, start, end=None, status="AKTYWNY", code="5610A", terc="3262011", rok="2007", susp=None):
    return {
        "id": f"id-{i}",
        "nazwa": "SECRET NAME",
        "wlasciciel": {"imie": "Jan", "nazwisko": "Kowalski", "nip": "1112223344", "regon": "123"},
        "telefon": "500000000",
        "adresDzialalnosci": {"miasto": "Szczecin", "gmina": "Szczecin", "terc": terc, "kod": "70-001"},
        "rokPkd": rok,
        "pkdGlowny": {"kod": code, "nazwa": "Restauracje"},
        "pkd": [{"kod": code, "nazwa": "x"}, {"kod": "4791Z", "nazwa": "y"}],
        "dataRozpoczecia": start,
        "dataZakonczenia": end,
        "dataZawieszenia": susp,
        "status": status,
    }


def test_pkd_helpers():
    assert pkd.normalize_code("56.10.A") == "5610A"
    assert pkd.division("5610A") == "56"
    assert pkd.section_pkd2007("5610A") == "I"
    assert pkd.section_pkd2007("4791Z") == "G"
    assert pkd.section_pkd2007("6201Z") == "J"


def test_flatten_drops_personal_data():
    row = flatten_firm(firm(1, "2015-01-01"))
    flat = json.dumps(row, default=str)
    for secret in ("SECRET NAME", "Kowalski", "1112223344", "500000000"):
        assert secret not in flat
    assert row["pkd_section"] == "I" and row["n_pkd"] == 2


def test_survival_known_values():
    # 10 restaurants started 2015-01-01: 5 closed after 6 months, 5 still active → 1y survival = 50%.
    recs = [firm(i, "2015-01-01", "2015-07-01", "WYKRESLONY") for i in range(5)]
    recs += [firm(i, "2015-01-01") for i in range(5, 10)]
    # a record outside Szczecin and a pending one must be excluded
    recs += [firm(98, "2015-01-01", terc="0261011"), firm(99, "2015-01-01", status="OCZEKUJE_NA_ROZPOCZECIE_DZIALANOSCI")]
    df = build_firms_table(recs)
    p = SurvivalParams(group_col="pkd_section", min_n=1)
    prep = prepare_durations(df, SNAP, p)
    assert len(prep) == 10
    t = survival_table(prep, p)
    all_row = t[t.group == "ALL"].iloc[0]
    assert all_row["surv_1y"] == pytest.approx(0.5)
    assert all_row["surv_5y"] == pytest.approx(0.5)
    coh = cohort_survival(prep, SNAP, 3)
    assert coh.loc[coh.start_year == 2015, "share_alive"].iat[0] == pytest.approx(0.5)


def test_suspension_sensitivity():
    recs = [firm(1, "2016-01-01", status="ZAWIESZONY", susp="2016-06-01"), firm(2, "2016-01-01")]
    df = build_firms_table(recs)
    base = prepare_durations(df, SNAP, SurvivalParams(min_n=1))
    sens = prepare_durations(df, SNAP, SurvivalParams(min_n=1, suspension_as_exit=True))
    assert base["event"].sum() == 0 and sens["event"].sum() == 1


def test_censored_horizon_is_nan():
    df = build_firms_table([firm(1, "2025-06-01")])
    p = SurvivalParams(min_n=1)
    t = survival_table(prepare_durations(df, SNAP, p), p)
    assert pd.isna(t.loc[0, "surv_3y"])


def test_flatten_params_repeats_list_keys():
    assert _flatten_params({"status": ["B", "A"], "limit": 5}) == [("limit", "5"), ("status", "A"), ("status", "B")]


class FakeResp:
    def __init__(self, status, body):
        self.status_code, self._body, self.headers, self.url, self.text = status, body, {}, "u", ""
        self.ok = 200 <= status < 300

    def json(self):
        return self._body


class FakeSession:
    """Serves /firmy pages (2 records, limit 1) and /firma details."""

    def __init__(self):
        self.headers, self.calls = {}, []

    def get(self, url, params, timeout):
        self.calls.append((url, params))
        q = dict(params)
        if url.endswith("/firmy"):
            if q.get("dataod", "").startswith("2015") and q.get("limit") == "1" and "page" not in q:
                # probe or first page
                return FakeResp(200, {"firmy": [{"id": "A"}], "count": 2,
                                      "links": {"next": "https://x/firmy?gmina=Szczecin&limit=1&page=1&dataod=2015-01-01&datado=2015-12-31"}})
            if q.get("page") == "1":
                return FakeResp(200, {"firmy": [{"id": "B"}], "count": 2, "links": {}})
            return FakeResp(204, None)
        if url.endswith("/firma"):
            ids = [v for k, v in params if k == "ids"]
            return FakeResp(200, {"firma": [firm(0, "2015-03-01") | {"id": i} for i in ids if i != "B"]})
        return FakeResp(404, None)


def test_ingest_list_and_details(tmp_path, monkeypatch):
    monkeypatch.setattr(ceidg.config, "RAW_DIR", tmp_path)
    params = ceidg.IngestParams(snapshot=SNAP, start_year=2014, end_year=2016, page_limit=1, details_batch=10)
    client = PoliteClient("https://x", cache_dir=params.snapshot_dir / "http_cache", max_requests_per_hour=0, session=FakeSession())
    ceidg.run_list(client, params)
    ids = [json.loads(line)["id"] for line in (params.snapshot_dir / "list.jsonl").read_text().splitlines()]
    assert ids == ["A", "B"]
    ceidg.run_details(client, params)
    state = ceidg.load_state(params)
    assert state["details_missing"] == ["B"]
    assert set(state["windows_done"]) == {"2014", "2015", "2016"}
    # re-run is a no-op (resumable)
    n_calls = len(client.session.calls)
    ceidg.run_list(client, params)
    ceidg.run_details(client, params)
    assert len(client.session.calls) == n_calls
