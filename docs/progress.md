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

Blokery:
- **Token CEIDG** — wymaga rejestracji przez Piotra na dane.biznes.gov.pl (Profil Zaufany).

Następne kroki:
1. Token w `.env` → próbne pobranie z `--budget 20 --start-year 2024 --end-year 2024`, weryfikacja
   paginacji, max `limit`, batcha `ids` (punkty „nie zweryfikowane” w `data_sources.md`).
2. Sprawdzić `/raporty` — może gotowe CSV skrócą pobieranie.
3. Pełne pobranie (~10 h, w tle / w kilku turach).
4. Analiza, wykresy, 2–4 szkice postów w `outputs/posts/`.
5. Domknąć definition of done etapu 1 w `CLAUDE.md`.
