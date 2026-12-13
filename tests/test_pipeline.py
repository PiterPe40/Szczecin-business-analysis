"""Pipeline tests on synthetic records shaped like the documented CEIDG v3 responses (no real data)."""
from __future__ import annotations

import json

import pandas as pd
import pytest

from src.analysis.survival import SurvivalParams, cohort_survival, prepare_durations, survival_table
from src.ingest import ceidg
from src.ingest.http_client import PoliteClient, _flatten_params
from src.transform import pkd
from src.transform.ceidg_clean import build_firms_table, firm_key, flatten_firm, report_to_rows

SNAP = "2026-12-07"


def firm(i, start, end=None, status="AKTYWNY", code="5610A", terc="3262011", rok="2007", susp=None):
    return {
        "id": f"id-{i}",
        "nazwa": "SECRET NAME",
        "wlasciciel": {"imie": "Jan", "nazwisko": "Kowalski", "nip": f"11122233{i:02d}", "regon": "123"},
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


def api_df(recs, terc="3262011"):
    df = pd.DataFrame([flatten_firm(r) for r in recs])
    df["in_area"] = df["addr_terc"].fillna("").str.startswith(terc)
    return build_firms_table(pd.DataFrame(), df)


def test_pkd_helpers():
    assert pkd.normalize_code("56.10.A") == "5610A"
    assert pkd.normalize_code(float("nan")) is None and pkd.normalize_code("nan") is None
    assert pkd.division("5610A") == "56"
    assert pkd.section_pkd2007("5610A") == "I"
    assert pkd.section_pkd2007("4791Z") == "G"
    assert pkd.section_pkd2007("6201Z") == "J"
    # PKD 2025: J split, letters shifted; 2007 codes go through the GUS key
    assert pkd.section_pkd2025("6210B") == "K" and pkd.section_pkd2025("6831Z") == "M"
    assert pkd.to_pkd2025("62.01.Z", "2007") == "6210B" and pkd.to_pkd2025("4520Z", "2007") == "9531A"
    assert pkd.to_pkd2025("6210A", "2025") == "6210A" and pkd.to_pkd2025(None, "2007") is None


def test_flatten_drops_personal_data():
    row = flatten_firm(firm(1, "2015-01-01"))
    flat = json.dumps(row, default=str)
    for secret in ("SECRET NAME", "Kowalski", "1112223301", "500000000"):
        assert secret not in flat
    assert row["pkd2025_main"] == "5611Z" and row["pkd2025_section"] == "I" and row["n_pkd"] == 2


def test_survival_known_values():
    # 10 restaurants started 2015-01-01: 5 closed after 6 months, 5 still active → 1y survival = 50%.
    recs = [firm(i, "2015-01-01", "2015-07-01", "WYKRESLONY") for i in range(5)]
    recs += [firm(i, "2015-01-01") for i in range(5, 10)]
    # a record outside Szczecin and a pending one must be excluded
    recs += [firm(98, "2015-01-01", terc="0261011"), firm(99, "2015-01-01", status="OCZEKUJE_NA_ROZPOCZECIE_DZIALANOSCI")]
    df = api_df(recs)
    p = SurvivalParams(group_col="pkd2025_section", min_n=1)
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
    df = api_df(recs)
    base = prepare_durations(df, SNAP, SurvivalParams(min_n=1))
    sens = prepare_durations(df, SNAP, SurvivalParams(min_n=1, suspension_as_exit=True))
    assert base["event"].sum() == 0 and sens["event"].sum() == 1


def test_censored_horizon_is_nan():
    df = api_df([firm(1, "2025-06-01")])
    p = SurvivalParams(min_n=1)
    t = survival_table(prepare_durations(df, SNAP, p), p)
    assert pd.isna(t.loc[0, "surv_3y"])


def report_raw(rows):
    cols = ["Nip", "Regon", "Nazwisko", "Imie", "Telefon", "Gmina", "Miejscowosc", "Powiat", "KodPocztowy", "Ulica",
            "NrBudynku", "GlownyKodPkd", "PozostaleKodyPkd", "RokPKD", "StatusDzialalnosci", "DataRozpoczeciaDzialalnosci",
            "DataZakonczeniaDzialalnosci", "DataZawieszeniaDzialalnosci", "DataWznowieniaDzialalnosci"]
    return pd.DataFrame([dict(zip(cols, r)) for r in rows], columns=cols, dtype=object)


def test_report_rows_and_merge_with_api():
    raw = report_raw([
        ["1112223301", "1", "Kowalski", "Jan", "500", "Szczecin", "Szczecin", "Szczecin", "70-001", "Ul", "1",
         "5610A", "4711Z$##$5630Z", "2025", "Zawieszony", "2015-01-01", None, "2020-01-01", None],
        ["999", "2", "Nowak", "Ola", "600", "Police", "Police", "policki", "72-010", "Ul", "2",
         "9602Z", None, "2007", "Aktywny", "2016-01-01", None, None, None],
        # same business as API record 1 below (closed after the report was generated)
        ["1112223302", "3", "X", "Y", "700", "Szczecin", "Szczecin", "Szczecin", "70-002", "Ul", "3",
         "4120Z", None, "2007", "Aktywny", "2014-01-01", None, None, None],
    ])
    living = report_to_rows(raw, "Szczecin")
    assert len(living) == 2
    row = living.iloc[0]
    assert row["status"] == "ZAWIESZONY" and row["pkd_all"] == ["4711Z", "5610A", "5630Z"] and row["pkd2025_main"] == "5610A" and row["pkd2025_section"] == "I"
    assert "Kowalski" not in json.dumps(living.astype(str).to_dict("records"))
    closed = pd.DataFrame([flatten_firm(firm(2, "2014-01-01", "2026-12-06", "WYKRESLONY", code="4120Z"))])
    closed["in_area"] = True
    merged = build_firms_table(living, closed)
    assert len(merged) == 2
    assert merged.loc[merged.firm_key == firm_key("1112223302", None, "2014-01-01"), "source"].iat[0] == "api"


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


def test_pkd_key_parser_handles_layout_quirks():
    from src.transform.pkd_key import parse_key_text, validate

    a = ""
    text = "\n".join([
        "II. WZAJEMNE RELACJE POMIĘDZY PKD 2007 I PKD 2025",
        "Kod PKD ",
        f"01.41.Z Chów bydła mlecznego 01.41.Z Chów bydła mlecznego 1 {a} 1  ",
        "=== p37", "37 ", " ", "Kod PKD ",
        f"01.42.Z Chów pozostałego bydła 01.41.Z Chów bydła mlecznego 1 {a} 2  ",
        f"  01.42.Z Chów pozostałego bydła 1 {a} 2 TAK ",
        "01.28.Z ", "Uprawa roślin przyprawowych", "i aromatycznych ",
        f"01.13.Z Uprawa warzyw 1 {a} 2  ",
        "  01.28.Z ", "Uprawa roślin przyprawowych ", f"1 {a} 2 TAK ",
        f"30.30.Z Produkcja statków 30.31.Z Produkcja cywilnych statków 1 {a} 2 1 TAK ",
        f"  30.32.Z Produkcja wojskowych statków 1 {a} 2  ",
    ])
    df = parse_key_text(text)
    primary = dict(df.loc[df.is_primary, ["pkd2007", "pkd2025"]].values.tolist())
    assert primary == {"0141Z": "0141Z", "0142Z": "0142Z", "0128Z": "0128Z", "3030Z": "3031Z"}
    v = validate(df)
    assert not v["codes_without_primary"] and not v["codes_with_multiple_primary"]


def test_sensitivity_pkd_year_and_recent_window():
    from src.analysis import sensitivity

    # 2007-coded: 4 closed + 1 alive (+3 alive from 2019); 2025-coded: 5 alive.
    recs = [firm(i, "2015-01-01", "2015-07-01", "WYKRESLONY") for i in range(4)]
    recs += [firm(4, "2015-01-01")]
    recs += [firm(i, "2015-01-01", code="5611Z", rok="2025") for i in range(5, 10)]
    # a 2019 cohort, all alive → the only firms in the from-2018 variant
    recs += [firm(i, "2019-03-01") for i in range(10, 13)]
    df = api_df(recs)
    base = SurvivalParams(group_col="pkd2025_division", min_n=1)
    assert len(prepare_durations(df, SNAP, SurvivalParams(min_n=1, pkd_year=2007))) == 8

    cmp07 = sensitivity.pkd2007_only_comparison(df, SNAP, base)
    row = cmp07[cmp07.group == "ALL"].iloc[0]
    assert row["surv_5y"] == pytest.approx(9 / 13)  # 4 closed of 13 at risk (durations measured from start)
    assert row["surv_5y_pkd2007"] == pytest.approx(4 / 8)  # 4 closed of 8 (5 from 2015 + 3 from 2019)
    assert bool(row["flag_diff_5y_gt_5pp"])

    recent = sensitivity.recent_window_comparison(df, SNAP, base, start="2018-01-01")
    assert recent.loc[recent.group == "ALL", "n_from2018"].iat[0] == 3

    trends = sensitivity.cohort_trends(df, SNAP, base, ["56"], horizons=(1, 3))
    t15 = trends[(trends.start_year == 2015) & (trends.horizon_years == 1)].iloc[0]
    assert t15["n"] == 10 and t15["share_alive"] == pytest.approx(0.6)
    summary = sensitivity.trend_summary(trends)
    assert set(summary["horizon_years"]) == {1, 3}


def test_secondary_code_split():
    from src.analysis import sensitivity

    recs = [firm(i, "2015-01-01", "2015-07-01", "WYKRESLONY") for i in range(3)]
    recs += [firm(i, "2015-01-01") for i in range(3, 6)]
    df = api_df(recs)
    # the fixture declares 4791Z as a secondary code for every firm
    # 3 closed + 1 alive declare 66.29.Z as well
    df.loc[df.index[:4], "pkd_all"] = df.loc[df.index[:4], "pkd_all"].map(lambda a: list(a) + ["6629Z"])
    out = sensitivity.secondary_code_split(df, SNAP, SurvivalParams(min_n=1), "66.29.Z").set_index("segment")
    assert out.loc["all", "n"] == 6 and out.loc["pkd_6629", "surv_1y"] == pytest.approx(0.25)
    assert out.loc["not_pkd_6629", "surv_1y"] == pytest.approx(1.0)


def test_code_segments_and_cliff():
    from src.analysis import sensitivity

    # 4 firms with 66.29 only close at ~12 months; 2 with 66.29+66.22 and 2 others stay alive
    recs = [firm(i, "2015-01-01", "2016-01-10", "WYKRESLONY") for i in range(4)]
    recs += [firm(i, "2015-01-01") for i in range(4, 8)]
    df = api_df(recs)
    add = {0: ["6629Z"], 1: ["6629Z"], 2: ["6629Z"], 3: ["6629Z"], 4: ["6629Z", "6622Z"], 5: ["6629Z", "6622Z"]}
    df["pkd_all"] = [list(a) + add.get(k, []) for k, a in enumerate(df["pkd_all"])]
    masks = sensitivity.segment_masks(df)
    assert masks["pkd_6629"].sum() == 6 and masks["pkd_6622"].sum() == 2 and masks["rest"].sum() == 2
    summ = sensitivity.segment_summary(df, SNAP, SurvivalParams(min_n=1)).set_index("segment")
    assert summ.loc["pkd_6629_without_6622", "closures_share_months_11_13"] == pytest.approx(1.0)
    assert summ.loc["pkd_6629_without_6622", "drop_9m_13m_pp"] == pytest.approx(100.0)
    assert summ.loc["pkd_6629", "also_in_6622"] == 2
    coh = sensitivity.cohort_year_one_drop(df, SNAP, SurvivalParams(min_n=1)).set_index(["segment", "start_year"])
    assert coh.loc[("pkd_6629", 2015), "drop_9m_13m_pp"] == pytest.approx(100 * 4 / 6)
    steps = sensitivity.km_step_curves(df, SNAP, SurvivalParams(min_n=1), only=("pkd_6629",))
    assert steps["surv"].is_monotonic_decreasing and steps["surv"].min() == pytest.approx(2 / 6)


def test_chart_labels_pl_en():
    import csv

    from src import config
    from src.analysis.run_stage1 import chart_path
    from src.transform.pkd import PKD2025_DIVISION_NAMES_EN
    from src.viz import labels

    official = {r["division"] for r in csv.DictReader(
        open(config.ROOT / "docs/reference/pkd2025_divisions_pl.csv", encoding="utf-8"))}
    assert len(official) == 87 and official == set(labels.DIVISION_SHORT_PL) == set(PKD2025_DIVISION_NAMES_EN)
    assert max(len(v) for v in labels.DIVISION_SHORT_PL.values()) <= 34
    assert labels.division_label("56", "pl") == "Gastronomia"
    assert labels.division_label("47", "en") == "Retail trade"  # parenthetical qualifier dropped
    # every text key exists in both languages with the same placeholders
    import string
    for key, by_lang in labels.TEXT.items():
        assert set(by_lang) == set(labels.LANGS), key
        fields = [{f for _, f, _, _ in string.Formatter().parse(by_lang[l]) if f} for l in labels.LANGS]
        assert fields[0] == fields[1], key
    assert labels.years_word(5, "pl", "after") == "latach" and labels.years_word(1, "pl", "after") == "roku"
    assert labels.years_word(3, "pl", "count") == "lata" and labels.years_word(5, "pl", "count") == "lat"
    assert labels.years_word(12, "pl", "count") == "lat" and labels.years_word(22, "pl", "count") == "lata"
    assert labels.fmt_int(1234, "pl") == "1 234" and labels.fmt_int(1234, "en") == "1,234"
    assert labels.fmt_date("2026-12-07", "pl") == "7.12.2026"
    with pytest.raises(ValueError):
        labels.text("c1_title", "de")
    assert chart_path("01_x", "2026-12-07", "pl").name == "01_x_2026-12-07_pl.png"


def test_pkd_names_parser_layouts():
    from src.transform.pkd_names import parse_division_names

    lines = [
        "Dział Grupa Klasa Podklasa Nazwa grupowania", "SEKCJA C PRZETWÓRSTWO PRZEMYSŁOWE",
        "10", "", "Produkcja artykułów", "spożywczych", "10.1", "Przetwarzanie mięsa",
        "11 11.0", "", "Produkcja napojów", "11.01 11.01.Z Destylowanie",
        "12 12.0 12.00 12.00.Z Produkcja wyrobów tytoniowych", "13", "Produkcja wyrobów tekstylnych", "13.1",
        "47",  # page number: next code line is not 47.x
        "13.10 13.10.Z Przygotowanie",
    ]
    names = parse_division_names(lines)
    assert names == {"10": "Produkcja artykułów spożywczych", "11": "Produkcja napojów",
                     "12": "Produkcja wyrobów tytoniowych", "13": "Produkcja wyrobów tekstylnych"}


def _sat_firms(spec):
    """spec: list of (area, pkd2025_main, pkd_year, n) → minimal living-firms frame."""
    rows = []
    for area, code, year, n in spec:
        rows += [{"area": area, "status": "AKTYWNY", "pkd2025_main": code, "pkd2025_division": code[:2],
                  "pkd_year": year}] * n
    return pd.DataFrame(rows)


def test_saturation_density_gap_and_robustness():
    from src.analysis.saturation import SaturationParams, apply_robustness, compare, density_long, robustness

    pop = pd.DataFrame({"area": ["szczecin", "poznan", "gdansk"], "year": 2025,
                        "population": [100_000, 200_000, 100_000]})
    spec = []
    for year in ("2007", "2025"):
        # 56: Szczecin 20 per city-equivalent vs peers 40 per 100k → real gap, present in both PKD versions
        spec += [("szczecin", "5610A", year, 20), ("poznan", "5610A", year, 80), ("gdansk", "5610A", year, 40)]
    # 86.93 artifact: only PKD-2025-coded firms land there; Szczecin has fewer of them
    spec += [("szczecin", "8693Z", "2025", 30), ("poznan", "8693Z", "2025", 120), ("gdansk", "8693Z", "2025", 60)]
    firms = _sat_firms(spec)
    p = SaturationParams(group_col="pkd2025_main", min_firms=10, robust_min_firms=10)
    long = density_long(firms, pop, p)
    row = long[(long.area == "szczecin") & (long.group == "5610A")].iloc[0]
    assert row["firms"] == 40 and row["per_1000"] == pytest.approx(0.4)
    t = compare(long, p)
    r = t.set_index("group").loc["5610A"]
    assert r["per1000_peers"] == pytest.approx(240 / 300_000 * 1000)
    assert r["ratio_vs_peers"] == pytest.approx(0.5) and r["gap_firms"] == pytest.approx(40)
    assert r["flag"] == "under" and bool(r["peers_agree"])
    t2 = apply_robustness(t, robustness(firms, pop, p), p).set_index("group")
    assert t2.loc["5610A", "flag"] == "under" and bool(t2.loc["5610A", "robust"])
    assert t2.loc["8693Z", "flag_raw"] == "under" and t2.loc["8693Z", "flag"] == ""  # no PKD 2007 support


def test_bdl_rows_and_report_powiat_filter():
    from src.ingest.bdl import to_rows

    payload = {"unitId": "023216562011", "unitName": "Szczecin",
               "results": [{"id": 72305, "values": [{"year": "2025", "val": 383786, "attrId": 1}]}]}
    rows = to_rows(payload, "szczecin")
    assert rows == [{"area": "szczecin", "bdl_unit": "023216562011", "unit_name": "Szczecin", "var_id": "72305",
                     "year": 2025, "value": 383786, "attr_id": 1}]
    raw = pd.DataFrame([{"Gmina": "Poznań", "Powiat": "Poznań"}, {"Gmina": "Poznań-Jeżyce", "Powiat": "Poznań"},
                        {"Gmina": "Suchy Las", "Powiat": "poznański"}])
    for col in report_raw([]).columns.difference(raw.columns):
        raw[col] = None
    raw["Nip"], raw["DataRozpoczeciaDzialalnosci"], raw["StatusDzialalnosci"] = "1", "2020-01-01", "Aktywny"
    assert len(report_to_rows(raw, column="Powiat", value="Poznań")) == 2
    assert len(report_to_rows(raw, "Poznań")) == 1


def test_cliff_hypothesis_tables():
    from src.analysis import sensitivity

    # 4 firms with 66.29 only: start on the 1st, close after 364 days; 4 others start mid-month, stay open
    recs = [firm(i, "2016-03-01", "2017-02-28", "WYKRESLONY") for i in range(4)]
    recs += [firm(i, "2016-03-15") for i in range(4, 8)]
    df = api_df(recs)
    df["pkd_all"] = [list(a) + (["6629Z", "7320Z"] if k < 4 else []) for k, a in enumerate(df["pkd_all"])]
    p = SurvivalParams(min_n=1)
    sm = sensitivity.start_month_distribution(df, SNAP, p).set_index(["group", "start_month"])
    assert sm.loc[("pkd_6629_without_6622", 3), "share"] == 1.0
    assert sm.loc[("pkd_6629_without_6622", 3), "share_start_day1"] == 1.0
    assert sm.loc[("rest", 3), "share_start_day1"] == 0.0
    h = sensitivity.closure_day_histogram(df, SNAP, p).set_index(["group", "days"])
    assert h.loc[("pkd_6629_without_6622", 364), "closures"] == 4 and h.xs("rest")["closures"].sum() == 0
    scan = sensitivity.code_set_scan(df, SNAP, p, min_n=4)
    assert len(scan) == 2 and bool(scan.iloc[0]["has_6629"])
    assert scan.iloc[0]["drop_9m_13m_pp"] == 100.0 and scan.iloc[0]["closures_share_days_364_365"] == 1.0


def test_jaccard_leader_clustering_no_chaining():
    from src.analysis.anomalies import cluster_code_sets

    A = frozenset("abcde")           # leader (most frequent)
    B = frozenset("abcd")            # J(A,B) = 0.8 -> joins A
    C = frozenset("abcdef")          # J(A,C) = 5/6 -> joins A
    D = frozenset("bcd")             # J(A,D) = 0.6, J(B,D) = 0.75 -> own cluster (no chaining via B)
    sets = pd.Series([A] * 5 + [B] * 3 + [C] * 2 + [D])
    assign = cluster_code_sets(sets, 0.8)
    assert assign[A] == assign[B] == assign[C] == 0 and assign[D] != 0


def test_life_table_and_spike_scan():
    import numpy as np

    from src.analysis import anomalies

    d = pd.DataFrame({"duration_years": np.array([364, 365, 364, 365, 364, 200, 800, 900, 1000, 1100]) / 365.25,
                      "event": [1, 1, 1, 1, 1, 1, 0, 0, 0, 0]})
    lt = anomalies.life_table(d, 40)
    assert lt.loc[lt.month == 12, "closures"].item() == 5 and lt.loc[lt.month == 7, "closures"].item() == 1
    assert lt.loc[0, "at_risk"] == 10
    sp = anomalies.spike_scan(lt, pd.Series([0.01] * 40), alpha=0.01)
    assert sp.loc[sp.month == 12, "spike"].item() and sp["spike"].sum() == 1


def test_cluster_metrics_flags_template_and_ranking():
    from src.analysis import anomalies

    # 20 firms with one template: start on the 1st, close after 364 days; 40 ordinary firms
    recs = [firm(i, f"201{i % 4 + 5}-0{i % 9 + 1}-01", None, "WYKRESLONY") for i in range(20)]
    recs += [firm(i, f"201{i % 8 + 2}-0{i % 9 + 1}-1{i % 9}", None if i % 3 else "2020-06-30",
                  "AKTYWNY" if i % 3 else "WYKRESLONY") for i in range(20, 60)]
    df = api_df(recs)
    df["end_date"] = pd.to_datetime(df["end_date"])
    idx = df.index[:20]  # end exactly 364 days after start
    df.loc[idx, "end_date"] = pd.to_datetime(df.loc[idx, "start_date"]) + pd.Timedelta(days=364)
    df["pkd_all"] = [["6629Z", "7320Z", "7490Z"] if k < 20 else list(a) for k, a in enumerate(df["pkd_all"])]
    ap = anomalies.AnomalyParams(min_cluster=15)
    cl, det, cid = anomalies.cluster_metrics(df, SNAP, SurvivalParams(min_n=1), ap)
    t = cl[cl.leader_code_set == "6629Z+7320Z+7490Z"].iloc[0]
    assert t["artefact"] and t["crit_a"] and t["crit_b"] and t["crit_d"] and t["spike_month"] == 12
    art = cid.isin(cl.loc[cl.artefact, "cluster_id"])
    r = anomalies.ranking_comparison(df, SNAP, art, SurvivalParams(min_n=1), ap).set_index("group")
    assert r.loc["ALL", "n_removed"] == 20 and r.loc["ALL", "delta_pp"] > 0


def test_template_closure_day_bins():
    from src.analysis import sensitivity

    recs = [firm(i, "2016-03-01", "2017-02-28", "WYKRESLONY") for i in range(4)]   # 364 days
    recs += [firm(i, "2016-03-15", "2017-04-20", "WYKRESLONY") for i in range(4, 6)]  # 401 days
    recs += [firm(i, "2016-03-15") for i in range(6, 8)]
    df = api_df(recs)
    df["pkd_all"] = [["6629Z", "7320Z", "7490Z"] if k < 4 else list(a) for k, a in enumerate(df["pkd_all"])]
    scan = pd.DataFrame({"code_set": ["6629Z+7320Z+7490Z", "6622Z+6629Z"], "has_6629": [True, True],
                         "closures_share_months_11_13": [1.0, 0.1]})
    sets = sensitivity.template_code_sets(scan)
    assert sets == ["6629Z+7320Z+7490Z"]
    b = sensitivity.closure_day_bins(df, SNAP, SurvivalParams(min_n=1), sets).set_index(["group", "bin_from"])
    assert b.loc[("template_6629", 361), "share"] == 1.0
    assert b.loc[("other_closed", 401), "closures"] == 2 and b.loc[("other_closed", 401), "share"] == 1.0
    assert b.loc[("template_6629", 361), "set_min_share_start_day1"] == 1.0
