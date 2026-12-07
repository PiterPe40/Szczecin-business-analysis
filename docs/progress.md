# Dziennik postępu

Krótki log stanu prac — żeby każda kolejna sesja wiedziała, gdzie skończyliśmy.

## 2026-12-07 — start etapu 1

Zrobione:
- Repo, struktura katalogów, `.gitignore` (dane i `.env` poza gitem), `.venv` + `requirements.txt`.
- Zweryfikowana dokumentacja API CEIDG v3 → `docs/data_sources.md`, spec w `docs/reference/`.
- `src/ingest/http_client.py` — wspólny klient: limit zapytań, retry z backoffem, cache na dysku.
- `src/ingest/ceidg.py` — pobieranie listy (okna lat po dacie rozpoczęcia) + szczegółów (batch `ids`), wznawialne.
- `src/transform/ceidg_clean.py` — anonimizacja i spłaszczenie do Parquet.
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
