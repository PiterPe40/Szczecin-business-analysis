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
# 1. pobranie: raporty CSV firm żyjących + firmy wykreślone z API (~7–8 h, wznawialne;
#    --budget ogranicza liczbę zapytań w jednym uruchomieniu)
.venv\Scripts\python -m src.ingest.ceidg all --snapshot 2026-12-07
# 2. czyszczenie, pseudonimizacja, PKD 2025, analiza, tabele DuckDB/Parquet, wykresy
.venv\Scripts\python -m src.analysis.run_stage1 --snapshot 2026-12-07            # wykresy PL + EN (domyślnie --lang both)
.venv\Scripts\python -m src.analysis.run_stage1 --snapshot 2026-12-07 --lang pl  # tylko polskie
```

Testy: `.venv\Scripts\python -m pytest -q`

## Etap 2 — nasycenie rynku (CEIDG + GUS BDL)

```powershell
# ludność miast z BDL (bez klucza; limit anonimowy 100 zapytań / 15 min)
.venv\Scripts\python -m src.ingest.bdl --snapshot 2026-12-08
# firmy żyjące w Szczecinie, Poznaniu i Gdańsku + gęstość na 1000 mieszkańców + test odporności PKD
.venv\Scripts\python -m src.analysis.run_stage2 --snapshot 2026-12-07 --population-snapshot 2026-12-08
```

## Dokumentacja

- [docs/data_sources.md](docs/data_sources.md) — API CEIDG v3 (zweryfikowane z dokumentacją)
- [docs/methodology_stage1.md](docs/methodology_stage1.md) — definicje i metoda
- [docs/limitations.md](docs/limitations.md) — ograniczenia danych
- [docs/pkd_mapping.md](docs/pkd_mapping.md) — PKD 2007 vs 2025
