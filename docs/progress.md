# Dziennik postępu

Krótki log stanu prac — żeby każda kolejna sesja wiedziała, gdzie skończyliśmy.

## 2026-12-07 — start etapu 1

Zrobione:
- Repo, struktura katalogów, `.gitignore` (dane i `.env` poza gitem), `.venv` + `requirements.txt`.
- Zweryfikowana dokumentacja API CEIDG v3 → `docs/data_sources.md`, spec w `docs/reference/`.
- `src/ingest/http_client.py` — wspólny klient: limit zapytań, retry z backoffem, cache na dysku.
- `src/ingest/ceidg.py` — pobieranie listy (okna lat po dacie rozpoczęcia) + szczegółów (batch `ids`), wznawialne.
- `src/transform/ceidg_clean.py` — pseudonimizacja i spłaszczenie do Parquet.
- `src/analysis/survival.py` — Kaplan–Meier S(1/3/5) parametryzowany (`pkd_codes`, `date_range`, `group_col`).
- `src/analysis/run_stage1.py` — cały etap jednym poleceniem, wyniki do Parquet + widoki DuckDB, wykresy.
- Testy na danych syntetycznych (`tests/`), 7/7 przechodzi.
- Repo na GitHubie: https://github.com/PiterPe40/Szczecin-business-analysis (gałąź `main`).

## 2026-12-07 (wieczór) — token, weryfikacja API, PKD 2025

Zrobione:
- Token CEIDG w `.env` (lokalnie, poza gitem).
- Próbne zapytania (~30): `limit` max 25, `page` od 0, `/firma` max 5 `ids`. W Szczecinie 88,9–90,6 tys.
  wpisów, z czego 47,4 tys. wykreślonych. Szczegóły w `data_sources.md`.
- Odkrycie: raport „Zarejestrowane działalności – województwo” = pełny zrzut firm **żyjących**
  w 1 zapytaniu → pobieranie hybrydowe (raport + API tylko dla wykreślonych od 2012). Koszt spadł
  z ~24 tys. do ~6,5 tys. zapytań.
- Pobrane raporty: zachodniopomorskie, wielkopolskie, pomorskie (te dwa pod etap 2).
- **Uruchomione pełne pobieranie wykreślonych** (`data/logs/ceidg_2026-12-07.log`), ok. 7–8 h.
- Odkrycie: 44% żyjących firm ma już PKD 2025 → ujednolicenie do PKD 2025 oficjalnym kluczem GUS
  (`src/transform/pkd_key.py`, `docs/reference/pkd_2007_to_2025_key.csv`, `docs/pkd_mapping.md`).
  Pokrycie 40 434 / 40 435.
- Testy: 9/9.

Następne kroki:
1. Po zakończeniu pobierania: sprawdzić `state.json` (`details_missing`) i log; ewentualnie wznowić
   tym samym poleceniem.
2. `python -m src.analysis.run_stage1 --snapshot 2026-12-07` → przejrzeć wyniki, sanity check
   (KM vs kohorty, wariant z zawieszeniem, punkty „do zweryfikowania” w `limitations.md`).
3. Wybór 1–3 tez → wykresy finalne → 2–4 szkice postów PL+EN w `outputs/posts/`.
4. Domknąć definition of done etapu 1 w `CLAUDE.md`.

## 2026-12-08 — pełne dane, pierwsze wyniki, analizy wrażliwości

Zrobione:
- Pobieranie zakończone (wznowione po zerwaniu połączenia w nocy): 18 390 wykreślonych + raport żyjących
  z 2026-12-07 (41 459). `details_missing = 0`. Tabela interim: 59 814 wpisów.
- `run_stage1`: S(1/3/5) = 90,7 / 75,3 / 63,8% (n = 43 275, start 2012–2025).
- Nowe analizy wrażliwości (`src/analysis/sensitivity.py`): tylko PKD 2007 per dział; okno od 2018;
  trend kohort S(1)/S(3) dla 10 największych działów. Wnioski: `methodology_stage1.md`, `limitations.md` pkt 14–17.
- `firm_key` opisany jako pseudonimowy (nieodwracalność nie jest gwarantowana).
- Testy: 10/10.

Następne kroki:
1. ~~Dział 63~~ — sprawdzone: nie błąd mapowania, tylko agenci z kodem 66.29.Z (`pkd_mapping.md`). Przejrzeć wykresy `outputs/charts/01_survival_*`.
2. Wybór 1–3 tez (kandydaci: „pierwszy rok bez zmian, lata 2–3 łagodniejsze”; najsłabsze/najmocniejsze działy;
   różnica aktywne vs zawieszone; „JDG agenta żyje ~1 rok”) → wykresy finalne → szkice postów.

## 2026-12-08 (cd.) — wykresy etapu 1

- Nowe wykresy (`outputs/charts/`, 1080×1350, generowane przez `run_stage1` → `render_charts`):
  `01_survival_5y_by_industry`, `02_survival_trend_by_cohort`, `03_pkd6629_km` (dawniej `03_insurance_agents_km`), `04_month12_cliff_by_pkd`.
  Tytuły = teza, liczby w tytułach liczone z danych. Stare `01_survival_{1,3,5}y_by_division` usunięte.
- Korekta tezy o trendzie: to dołek kohort 2014–2017, a nie stała poprawa (`methodology_stage1.md`).
- Następny krok: szkice postów PL+EN w `outputs/posts/` do tych trzech wykresów.

## 2026-12-08 (cd.) — szkice postów etapu 1

- Wykrywanie artefaktów rejestracji (2026-12-11): `src/analysis/anomalies.py`, kryteria i wyniki w `methodology_stage1.md` (4).
- `outputs/posts/01_przezywalnosc_branz.md`, `02_dolek_2014_2017.md`, `03_klif_12_miesiaca_pkd6629.md` (przepisany 2026-12-11, wykres 04), `04_koniec_preferencyjnego_zus.md` (wykres 05)
  (PL + EN). Na górze każdego pliku komentarz: wykres i tabele, z których pochodzą liczby.
- Nowa tabela `stage1_sens_pkd6629_closure_timing` (udział zamknięć w 11.–13. miesiącu), aby liczby z posta 03
  wychodziły ze skryptu.
- Przed publikacją: podmienić `[link]` na link do repo/metodologii.

Definition of done etapu 1: wszystko oprócz zmiany linii „Aktualny etap” w `CLAUDE.md` — czeka na akceptację postów.

## 2026-12-08 (cd.) — wykresy PL/EN

- `run_stage1 --lang pl|en|both` (domyślnie both); pliki `outputs/charts/0N_*_<snapshot>_{pl,en}.png`.
- Słownik etykiet `src/viz/labels.py`; oficjalne nazwy działów PKD 2025 z PDF GUS → `docs/reference/pkd2025_divisions_pl.csv`
  (`src/transform/pkd_names.py`), skróty ręczne w `DIVISION_SHORT_PL`.
- Testy: 13/13.

## 2026-12-08 — start etapu 2 (nasycenie rynku)

- Etap 1 zamknięty: „Aktualny etap” w `CLAUDE.md` = 2.
- GUS BDL zweryfikowane (Swagger + limity) → `src/ingest/bdl.py`; ludność 2025 trzech miast.
- `config.AREAS` (Szczecin, Poznań, Gdańsk): filtr raportu po `Powiat` (Poznań ma delegatury w kolumnie Gmina).
- `src/transform/living_firms.py`, `src/analysis/saturation.py` (gęstość, peers, gap_firms, flagi,
  test odporności PKD 2007/2025), `src/analysis/run_stage2.py`.
- Nazwy podklas PKD 2025 z PDF GUS → `docs/reference/pkd2025_subclasses_pl.csv`.
- Wyniki i interpretacja: `docs/methodology_stage2.md`; ograniczenia: `limitations.md` pkt 19–25. Testy: 15/15.

Następne kroki:
1. Wybór tez etapu 2 → wykresy (PL/EN, `--lang`) → 2–4 posty.
2. Opcjonalnie: REGON (spółki) dla IT/usług profesjonalnych; płace z BDL jako proxy siły nabywczej.
