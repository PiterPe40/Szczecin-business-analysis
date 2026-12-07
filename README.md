# Szczecin Market Analysis

Etapowa analiza rynku Szczecina na danych publicznych: **jaki biznes opłaca się dziś otworzyć
w Szczecinie i w jaką niszę się wpasować?** Kontekst, zasady i etapy: [CLAUDE.md](CLAUDE.md).

## Setup

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env   # wpisz CEIDG_API_TOKEN
```

## Etap 1 — przeżywalność firm (CEIDG)

```powershell
# 1. pobranie (wznawialne; --budget ogranicza liczbę zapytań w jednym uruchomieniu)
.venv\Scripts\python -m src.ingest.ceidg all --snapshot 2026-12-07
# 2. czyszczenie + anonimizacja
.venv\Scripts\python -m src.transform.ceidg_clean --snapshot 2026-12-07
# 3. analiza, tabele w DuckDB/Parquet, wykresy
.venv\Scripts\python -m src.analysis.run_stage1 --snapshot 2026-12-07
```

Testy: `.venv\Scripts\python -m pytest -q`

## Dokumentacja

- [docs/data_sources.md](docs/data_sources.md) — API CEIDG v3 (zweryfikowane z dokumentacją)
- [docs/methodology_stage1.md](docs/methodology_stage1.md) — definicje i metoda
- [docs/limitations.md](docs/limitations.md) — ograniczenia danych
- [docs/pkd_mapping.md](docs/pkd_mapping.md) — PKD 2007 vs 2025
