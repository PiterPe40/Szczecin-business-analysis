# Etap 2 — nasycenie rynku: metodologia

Pytanie: **w jakich branżach Szczecin ma mniej (lub więcej) firm na mieszkańca niż Poznań i Gdańsk?**

## Dane

| Element | Źródło | Uwagi |
|---|---|---|
| firmy | raport CEIDG „Zarejestrowane działalności” 2026-12-07, filtr `Powiat` | tylko JDG (i wspólnicy s.c.) |
| ludność | GUS BDL, zmienna 72305, rok 2025 | patrz `data_sources.md` |
| branża | PKD główne → PKD 2025 (klucz GUS), jak w etapie 1 | dział, sekcja, podklasa |

## Miary (`src/analysis/saturation.py`)

- **gęstość** = firmy aktywne (`AKTYWNY`) w branży / ludność × 1000. Wariant: wszystkie zarejestrowane
  (aktywne + zawieszone + tylko w s.c.) — `saturation_by_division_registered`.
- **peers** = gęstość ważona ludnością dla Poznania i Gdańska łącznie: Σ firm / Σ ludności.
- **ratio_vs_peers** = gęstość Szczecina / peers.
- **gap_firms** = peers × ludność Szczecina / 1000 − firmy w Szczecinie. Dodatnie = „brakujące” firmy.
- **flag** `under` (ratio < 0,8) / `over` (ratio > 1,25), tylko gdy: każde miasto ma ≥ 30 firm w grupie,
  oba miasta porównawcze leżą po tej samej stronie Szczecina **i** wynik jest odporny na wersję PKD (niżej).

### Test odporności na mapowanie PKD 2007 → 2025

Klucz GUS kieruje stary kod do jednej (głównej) nowej podklasy, nawet gdy GUS go podzielił. Przykład: stary
86.90.E trafia do 86.99.D, więc nowa podklasa 86.93.Z (psychologia i psychoterapia) zawiera tylko firmy, które
same przeszły na PKD 2025. Miasta różnią się udziałem starych kodów (aktywne z PKD 2007: Szczecin 53%,
Gdańsk 51%, Poznań 48%), więc porównanie podklas może pokazywać artefakt.

Dlatego każde porównanie liczymy też osobno dla firm z PKD 2007 i z PKD 2025 (`robustness`). W każdym
podzbiorze wszystkie miasta są zakodowane tak samo, więc artefakt mapowania nie może wystąpić w obu.
Flaga zostaje tylko, gdy oba podzbiory mają ≥ 15 firm na miasto i wskazują ten sam kierunek
(`robust`, `flag_raw` = flaga przed testem). Test odrzucił 13 z 54 flag podklas, m.in. 86.93.Z.

## Wyniki (snapshot 2026-12-07, ludność 2025)

**Ogółem prawie remis:** aktywne JDG na 1000 mieszkańców — Szczecin 80,8, Poznań 86,3, Gdańsk 79,2
(zarejestrowane: 108,0 / 114,5 / 104,3).

**Sekcje:** Szczecin ma mniej firm w IT i informacji (K, ratio 0,58) oraz usługach profesjonalnych (N, 0,76);
więcej w budownictwie (F, 1,37), transporcie (H, 1,28) i przetwórstwie (C, 1,26).

**Działy z największą luką (aktywne, odporne):** 62 IT (0,57; −1 254 firm), 70 doradztwo w zarządzaniu (0,57),
73 reklama (0,60), 72 B+R (0,56), 59 film i nagrania (0,62), 74 pozostałe usługi profesjonalne (0,74).
**Nadmiar:** 33 naprawa i instalacja maszyn (1,78), 42 inżynieria lądowa (1,77), 41 budowa budynków (1,54),
49 transport lądowy (1,31), 43 roboty specjalistyczne (1,32), 81 sprzątanie (1,39).
Branże konsumenckie są blisko średniej peers: gastronomia 0,94, handel detaliczny 1,06, zdrowie 1,06,
usługi indywidualne 1,12.

**Podklasy B2C z odporną luką** (kandydaci na nisze do etapu 3–4):
86.21.Z praktyka lekarska ogólna (0,73; ~125 firm), 85.59.A nauka języków (0,72; ~75), 85.59.D pozostała
edukacja pozaszkolna (0,78; ~72), 85.51.Z zajęcia sportowe i rekreacyjne (0,79; ~53), 68.32.B zarządzanie
nieruchomościami na zlecenie (0,67; ~28), 56.21.Z katering okazjonalny (0,73; ~13).
**Odporny nadmiar B2C:** 86.94.Z pielęgniarki i położne (1,87), 95.31.A mechanika samochodowa (1,36),
85.53.Z szkoły jazdy (1,66), 81.21.Z sprzątanie (1,60), 47.55.Z sklepy meblowe i oświetleniowe (1,60).

## Interpretacja — ostrożnie

Gęstość JDG mierzy dwie rzeczy naraz: **podaż usług** i **formę zatrudnienia**. Luka w IT, prawie,
doradztwie czy reklamie to przede wszystkim mniejszy rynek pracy B2B (mniej dużych pracodawców
zatrudniających na kontraktach), a nie niezaspokojony popyt klientów. Podobnie nadmiar pielęgniarek
i położnych może wynikać z tego, że szczecińskie szpitale częściej kontraktują personel jako JDG.
Sygnałem niszy jest dopiero luka w usługach konsumenckich, potwierdzona w etapie 3 danymi przestrzennymi
(OSM, demografia osiedli).

Osobliwość: dział 60 (nadawanie i dystrybucja treści) ma w Szczecinie 4,7× więcej firm — to 163 wpisy
ze starym kodem 63.12.Z (portale internetowe), założone głównie 2013–2015 i formalnie aktywne. Lokalne
skupisko, nie rynek; dział nie przechodzi testu odporności.

## Odtworzenie

```
python -m src.ingest.bdl --snapshot 2026-12-08
python -m src.analysis.run_stage2 --snapshot 2026-12-07 --population-snapshot 2026-12-08
```

Wyniki: `data/processed/saturation_*_szczecin_2026-12-07.parquet`, `density_long_*`, widoki `stage2_*`
w `data/szczecin.duckdb`. Nazwy podklas: `docs/reference/pkd2025_subclasses_pl.csv`.
