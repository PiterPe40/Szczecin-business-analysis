# Szczecin Market Analysis — CLAUDE.md

## O projekcie

Etapowa analiza rynku Szczecina na danych publicznych. Pytanie główne:
**jaki biznes opłaca się dziś otworzyć w Szczecinie i w jaką niszę się wpasować?**

To nie jest kolejny dashboard. Każdy etap ma kończyć się konkretnym wnioskiem biznesowym,
który da się opisać w poście na LinkedIn (PL + EN).

Autor: Piotr (PM / data engineering, Szczecin). Komunikacja ze mną: po polsku.
Kod, nazwy zmiennych, komentarze i commity: po angielsku.

## Etapy

1. **Przeżywalność firm** — CEIDG: ile firm w danej branży (PKD) przetrwa 1/3/5 lat w Szczecinie.
2. **Nasycenie rynku** — liczba firm na 1000 mieszkańców wg branży; porównanie Szczecin vs Poznań vs Gdańsk.
3. **Analiza osiedli** — demografia (GUS), punkty usługowe (OSM), ceny transakcyjne (RCN) → gdzie brakuje usług.
4. **Model niszy** — połączenie etapów 1–3 w ranking 3–5 nisz z uzasadnieniem.

Aktualny etap: **2** (aktualizuj tę linię po zamknięciu etapu).

## Źródła danych

| Źródło | Co daje | Dostęp |
|---|---|---|
| CEIDG – Hurtownia danych (dane.biznes.gov.pl) | JDG: PKD, adres, data rozpoczęcia/zakończenia, status | API, token po rejestracji |
| GUS REGON (BIR) | wszystkie podmioty, w tym spółki | API, klucz z GUS |
| KRS (ekrs.ms.gov.pl) | spółki, sprawozdania finansowe | API |
| GUS BDL (api.stat.gov.pl) | ludność, wiek, wynagrodzenia, migracje | API, klucz opcjonalny |
| GUS Geostatystyka | dane w siatce 1 km | pobranie plików |
| RCN (mapy.geoportal.gov.pl/wss/service/rcn) | ceny transakcyjne nieruchomości (bezpłatne od 13.02.2026) | WFS |
| OpenStreetMap (Overpass API) | sklepy, usługi, gastronomia (POI) | API |
| ZDiTM Szczecin GTFS | przystanki, linie | pliki GTFS |
| WUP Szczecin / Barometr Zawodów | rynek pracy, zawody deficytowe | pliki / strona |

Identyfikator Szczecina: TERYT (TERC) `3262011`.
Przed użyciem każdego źródła zweryfikuj aktualną dokumentację API — nie zgaduj endpointów.

## Stack

- Python 3.11+, zależności w `requirements.txt` (lub `pyproject.toml`)
- DuckDB jako lokalna baza analityczna, Parquet jako format pośredni
- pandas / polars do transformacji, geopandas do danych przestrzennych
- matplotlib / plotly do wykresów
- Jupyter tylko do eksploracji; logika produkcyjna w `src/`

## Struktura repo

```
data/
  raw/          # surowe pobrania — NIGDY nie modyfikuj, tylko dopisuj (z datą w nazwie)
  interim/      # oczyszczone dane pośrednie
  processed/    # finalne tabele do analizy
src/
  ingest/       # pobieranie danych (jeden moduł na źródło)
  transform/    # czyszczenie, mapowania (np. PKD 2007 → 2025)
  analysis/     # obliczenia dla etapów
  viz/          # wykresy
notebooks/      # eksploracja, numerowane: 01_ceidg_explore.ipynb
outputs/
  charts/       # wykresy do postów (PNG, 1200x1500 lub 1080x1350)
  posts/        # szkice postów PL + EN, jeden plik na post
docs/           # notatki metodologiczne, decyzje, ograniczenia danych
```

## Zasady pracy

- **Sekrety** (tokeny CEIDG, klucz GUS) tylko w `.env`; `.env` i `data/` w `.gitignore`.
- **Dane surowe są niezmienne.** Każde pobranie zapisuj z datą (`ceidg_szczecin_2026-12-07.parquet`).
- **Pobieraj z szacunkiem dla API**: limity zapytań, retry z backoffem, cache lokalny.
- **Dane osobowe**: CEIDG zawiera dane osób fizycznych. W analizach i publikacjach używaj tylko
  agregatów (branża, osiedle, rok). Nigdy nie publikuj imion, nazwisk ani adresów pojedynczych firm.
- **PKD**: od 2025 obowiązuje PKD 2025, stare wpisy mają PKD 2007. Ujednolicaj przez klucz GUS
  i dokumentuj mapowanie w `docs/`.
- **Każdy wniosek z liczbą** musi dać się odtworzyć jednym skryptem lub notebookiem.
- **Ograniczenia danych** (czego nie wiemy, np. przychody JDG, czynsze najmu) zapisuj w
  `docs/limitations.md` — to też materiał na post.
- Małe, opisowe commity po angielsku.

## Publikacja na LinkedIn

- Każdy etap = 2–4 posty. Szkice w `outputs/posts/NN_temat.md`.
- Format posta: najpierw pełna wersja PL, potem separator `🇬🇧 English version below`
  i krótsza wersja EN (~60% długości).
- Wykresy: opisy osi i tytuły po angielsku, czytelne na telefonie, jedna główna teza na wykres,
  źródło danych w stopce wykresu.
- Pierwsze dwie linijki posta = liczba albo zaskakujący fakt.

## Zasady architektury (myśl o przyszłych fazach od początku)

- **Parametryzacja**: analizy jako funkcje z parametrami (`pkd_codes`, `area_id`, `date_range`),
  nie zahardkodowane pod jedną branżę. Faza 2 (deep dive wybranych nisz) ma być
  w dużej mierze ponownym uruchomieniem pipeline'u z innymi parametrami.
- **Geolokalizacja wszystkiego**: każdy rekord, który ma adres, dostaje współrzędne (geokodowanie
  z cache) oraz `area_id` (osiedle i/lub kwadrat siatki GUS 1 km). To wspólny klucz łączący źródła.
- **Warstwa serwowania**: finalne tabele w DuckDB/Parquet w formie gotowej pod przyszłe API
  (FastAPI) i dashboard mapowy (React + MapLibre / deck.gl). Każdy etap = nowa warstwa danych.
- **Snapshoty w czasie**: dane CEIDG pobieraj cyklicznie, żeby móc liczyć trendy i budować
  feed zdarzeń (nowe rejestracje / zamknięcia).

## Fazy po etapach 1–4

- **Faza 2 — deep dive nisz**: szczegółowa analiza 2–4 nisz wybranych w etapie 4
  (konkurencja przestrzennie, najlepsze lokalizacje, koszt wejścia, ryzyka).
- **Dashboard** „centrum dowodzenia” rynku Szczecina: centralna mapa z warstwami,
  ranking nisz, panel szczegółów obszaru, KPI miasta, feed zdarzeń z CEIDG.
  Start po etapie 3 (gdy są dane przestrzenne).

## Definition of done dla etapu

- [ ] dane pobrane i opisane w `docs/`
- [ ] analiza odtwarzalna ze skryptu
- [ ] 1–3 wykresy w `outputs/charts/`
- [ ] szkice postów PL + EN w `outputs/posts/`
- [ ] ograniczenia dopisane do `docs/limitations.md`
- [ ] linia „Aktualny etap” zaktualizowana
