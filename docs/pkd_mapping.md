# PKD 2007 → PKD 2025

## Decyzja (2026-12-07)

**Wspólną klasyfikacją analiz jest PKD 2025.** Kody PKD 2007 mapujemy oficjalnym kluczem
interpretacyjnym GUS 1:1. To ten sam klucz, którym GUS od 1.01.2027 automatycznie przeklasyfikuje
firmy, które same nie zaktualizowały PKD.

Dlaczego nie odwrotnie (2025 → 2007): kierunek 2025→2007 nie ma oficjalnego klucza jednoznacznego
(relacje n:1 dają niejednoznaczność), a PKD 2025 to klasyfikacja, w której będą wszystkie przyszłe dane.

Dlaczego to w ogóle ważne już w etapie 1: w raporcie żyjących firm Szczecina **44% ma już PKD 2025**
(18 395 z 41 460), a firmy wykreślone mają prawie wyłącznie PKD 2007. Analiza „po kodach tak, jak
zapisano” porównywałaby żywe firmy z jednej klasyfikacji z martwymi z drugiej.

## Implementacja

- `src/transform/pkd_key.py` — parser PDF GUS → `docs/reference/pkd_2007_to_2025_key.csv`
  (1084 relacje, 656 kodów PKD 2007, 727 kodów PKD 2025; każdy kod 2007 ma dokładnie jeden cel główny).
  Kolumny: `pkd2007, pkd2025, n_targets, flag_tak, is_primary`.
  - `n_targets = 1` → relacja 1:1 lub n:1, cel jednoznaczny,
  - `n_targets > 1` → podział 1:n; cel główny to wiersz oznaczony przez GUS „TAK”.
- `src/transform/pkd.py` — `to_pkd2025(code, pkd_year)`, `section_pkd2025()`, etykiety EN.
- `ceidg_clean` dodaje kolumny `pkd2025_main`, `pkd2025_division`, `pkd2025_section`, `pkd2025_all`
  i zostawia oryginalne `pkd_main`, `pkd_year`, `pkd_all`.

## Zmiany struktury PKD 2025, które widać w wynikach

- Sekcja J (Informacja i komunikacja) podzielona: **J** = wydawnictwa, film, nadawanie (58–60),
  **K** = telekomunikacja, IT, usługi informacyjne (61–63). Od K litery przesunięte o jedną (K→L, …, U→V).
- **Dział 45 nie istnieje**: handel pojazdami przeszedł do 46/47, naprawa pojazdów do 95
  (np. 45.20.Z → 95.31.A).
- Programowanie 62.01.Z → 62.10.B.

## Znane osobliwości klucza

- **47.91.Z (sprzedaż wysyłkowa / przez Internet) → 47.71.Z (sprzedaż detaliczna odzieży).** Tak wskazuje
  oficjalny klucz („TAK” przy podziale na 37 kodów). Na poziomie działu (47) nie ma to znaczenia,
  ale na poziomie podklasy e-commerce „udaje” sklepy odzieżowe. Analizy podklas handlu detalicznego
  trzeba czytać ostrożnie.
- 85.41.Z (PKD 2007) nie występuje w kluczu — 1 rekord w Szczecinie bez mapowania.
- 46.89.Z (PKD 2025) to nowy kod bez odpowiednika w PKD 2007 (8 żyjących firm) — poprawny.

## Weryfikacja

Pokrycie na danych Szczecina (raport z 2026-12-06): 40 434 z 40 435 rekordów z PKD zmapowane.
Testy parsera i mapowania: `tests/test_pipeline.py`.

## Dział 63 — sprawdzone 2026-12-08: to nie błąd mapowania

Dział 63 (PKD 2025: infrastruktura obliczeniowa, przetwarzanie danych, hosting i pozostałe usługi
informacyjne) miał najniższą przeżywalność: S(5) = 41,0% (n = 164).

- Mapowanie jest poprawne: do 63 trafiają tylko 63.11.Z → 63.10.D i
  63.99.Z → 63.92.Z (wiersze „TAK” klucza GUS), plus firmy, które same podały PKD 2025.
- Przyczyną jest **subpopulacja z kodem 66.29**: 40 wpisów (24% działu) z głównym 63.99.Z i dodatkowym
  **66.29.Z** (działalność wspomagająca ubezpieczenia i fundusze emerytalne), głównie kohorty 2021–2023.
  S(1) = 45%, S(3) = 5%, S(5) = 2,5%; mediana czasu do zamknięcia ≈ 12 miesięcy, zamknięcia z
  `dataZakonczenia` (dobrowolne). Bez nich dział 63 ma S(5) = 53,7% (n = 124).
- Ten sam kod dodatkowy w całej próbie: 974 firmy, S(5) = 40,4% vs 64,4% dla reszty, mediana 2,8 roku.
  Najwięcej w działach 66, 73, 82, 64 — tłumaczy to też słaby wynik działu 66.
- Decyzja: **klasyfikacja zostaje po PKD głównym** (tak deklaruje przedsiębiorca). Wyniki działów 63 i 66
  opisujemy z tym zastrzeżeniem. Odtworzenie: `stage1_sens_div63_pkd6629`, `stage1_sens_all_pkd6629`
  (`sensitivity.secondary_code_split`). Grupę nazywamy „PKD 66.29”, nie „agenci ubezpieczeniowi” —
  patrz następna sekcja.

## PKD 66.29 vs 66.22 vs 68.31 — „klif” 12. miesiąca (sprawdzone 2026-12-11)

Pytanie: czy gwałtowny spadek przeżywalności po ok. 12 miesiącach to cecha pośredników w ogóle
(ubezpieczenia, nieruchomości), czy tylko firm z kodem 66.29?

Grupy wg zadeklarowanego kodu (główny **lub** dodatkowy; te trzy kody mają ten sam symbol w PKD 2007
i 2025, więc wpis jest jednoznaczny niezależnie od wersji). Grupy się nakładają; „reszta” = żaden z trzech.
Firmy założone 2012–2025, stan CEIDG 2026-12-07, estymator KM (krzywe schodkowe na wykresie 04).

| Grupa | n | S(9 mies.) | S(13 mies.) | spadek 9→13 mies. | S(5) | udział zamknięć w 11.–13. mies. | mediana mies. do zamknięcia |
|---|---:|---:|---:|---:|---:|---:|---:|
| 66.29 (wszystkie) | 974 | 92,3% | 67,4% | **24,9 p.p.** | 40,4% | **36,6%** | 13,0 |
| ↳ 66.29 bez 66.22 | 384 | 94,8% | 36,3% | **58,5 p.p.** | 12,9% | **63,9%** | 12,0 |
| ↳ 66.29 i 66.22 | 590 | 90,7% | 87,6% | 3,1 p.p. | 58,3% | 3,2% | 30,5 |
| 66.22 agenci i brokerzy ubezp. | 1 427 | 88,1% | 84,8% | 3,3 p.p. | 51,9% | 2,5% | 27,7 |
| 68.31 pośrednictwo w nieruchomościach | 1 424 | 94,9% | 92,6% | 2,3 p.p. | 67,8% | 4,1% | 33,2 |
| reszta | 40 297 | 92,9% | 90,6% | 2,3 p.p. | 64,6% | 2,9% | 32,0 |

Wnioski:

- **Klif jest wyłącznie cechą 66.29, i to tylko tej części, która nie ma 66.22.** Agenci ubezpieczeniowi
  (66.22) i pośrednicy w nieruchomościach (68.31) nie mają skoku w 12. miesiącu — ich spadek 9→13 mies.
  jest taki jak w reszcie (2–3 p.p.). 66.22 ma niższą przeżywalność długoterminową (S(5) 52% vs 65%),
  ale rozłożoną w czasie, bez cyklu rocznego.
- Firmy z 66.29 **i** 66.22 (590) zachowują się jak agenci 66.22. Cały efekt robi 384 firm z 66.29
  **bez** 66.22: 64% ich zamknięć przypada na 11.–13. miesiąc, S(5) = 13%.
- Ta grupa to w większości **nie są agenci ubezpieczeniowi**: główne kody to 66.19 (pozostała działalność
  wspomagająca usługi finansowe), 73.20 (badanie rynku), 63.99, 82.19; mediana 5 zadeklarowanych kodów,
  zwykle zestaw 66.29 + 74.90 + 73.20 + 63.99 + 66.19. Dlatego w wykresach i tabelach grupa nazywa się
  **„PKD 66.29”**, a nie „insurance agents”. Powtarzalny zestaw kodów sugeruje rejestracje według jednego
  wzoru (np. program współpracy wymagający JDG) — CEIDG nie zawiera danych o umowach, więc to hipoteza.

### Rozkład wg roku założenia (66.29)

Tylko firmy obserwowalne co najmniej 13 miesięcy; odsetek działających po 9 i 13 miesiącach liczony
wprost (bez cenzurowania). Spadek 9→13 mies. w p.p.:

| Rok założenia | n 66.29 | w tym bez 66.22 | spadek 66.29 | spadek 66.29 bez 66.22 | spadek reszta |
|---|---:|---:|---:|---:|---:|
| 2012 | 75 | 7 | 1,3 | 0,0 | 1,5 |
| 2013 | 90 | 16 | 1,1 | 0,0 | 1,6 |
| 2014 | 86 | 18 | 1,2 | 0,0 | 1,5 |
| 2015 | 72 | 11 | 1,4 | 0,0 | 2,1 |
| 2016 | 102 | 32 | 23,5 | 68,8 | 3,6 |
| 2017 | 78 | 30 | 32,1 | 70,0 | 2,8 |
| 2018 | 70 | 31 | 37,1 | 77,4 | 2,8 |
| 2019 | 75 | 44 | 49,3 | 81,8 | 1,6 |
| 2020 | 61 | 37 | 50,8 | 81,1 | 2,4 |
| 2021 | 45 | 26 | 53,3 | 92,3 | 2,8 |
| 2022 | 76 | 53 | 53,9 | 73,6 | 2,3 |
| 2023 | 81 | 59 | 24,7 | 33,9 | 2,2 |
| 2024 | 35 | 18 | 25,7 | 44,4 | 2,6 |
| 2025 | 23 | 1 | 0,0 | 0,0 | 2,2 |

- **Spadek po roku nie występuje we wszystkich rocznikach.** Rocznikom 2012–2015 go brak (1–1,4 p.p., jak
  reszta). Pojawia się w 2016, najsilniejszy jest w 2019–2022 (49–54 p.p.), słabnie w 2023–2024 i znika
  w 2025 (n = 23, prawie wyłącznie firmy z 66.22).
- Nie jest to więc tylko efekt 2021–2023 (wcześniejsza obserwacja z działu 63), tylko zjawisko lat
  **2016–2024**, napędzane rosnącym udziałem rejestracji „66.29 bez 66.22” (z 7–18 rocznie w 2012–2015
  do 26–59 w 2019–2023, 1 w 2025).
- W rocznikach z klifem firm 66.29 jest kilkadziesiąt rocznie, więc wartości dla pojedynczych lat mają
  szeroki przedział niepewności (±10–15 p.p.); kierunek i skala (70–90 p.p. vs 2–4 p.p. reszty) są jednoznaczne.

Odtworzenie: `python -m src.analysis.run_stage1 --snapshot 2026-12-07` → tabele
`stage1_sens_code_segments_summary`, `stage1_sens_pkd6629_cohort_drop`, `stage1_km_steps_code_segments`,
`stage1_sens_pkd6629_closure_timing` (`sensitivity.segment_summary`, `cohort_year_one_drop`,
`km_step_curves`); wykresy `outputs/charts/03_pkd6629_km_*` i `04_month12_cliff_by_pkd_*`.

## Klif 12. miesiąca: „dotacja” vs „program współpracy” (sprawdzone 2026-12-11)

Dwie konkurencyjne hipotezy dla 384 firm z 66.29 bez 66.22 (porównanie: „reszta” = firmy bez 66.29,
66.22 i 68.31; firmy założone 2012–2025, stan CEIDG 2026-12-07):

- **H1 „dotacja”** — wymóg utrzymania działalności przez 12 miesięcy (typowy dla dotacji na start).
  Przewidywania: (a) klif w wielu niepowiązanych branżach, bo dotacje dostają fryzjerzy, budowlańcy,
  gastronomia; (b) część firm działa dalej po 12 miesiącach; (c) widoczny skok ok. dnia 365 także w
  całej populacji; (d) daty założenia rozproszone.
- **H2 „program współpracy”** — umowa na czas określony, która wymaga założenia JDG. Przewidywania: (a) klif
  tylko w jednym szablonie kodów PKD; (b) prawie wszyscy zamykają się z końcem okresu; (c) daty
  wyrównane do kalendarza (start 1. dnia miesiąca, koniec ostatniego); (d) brak efektu w reszcie populacji.

### (1) Miesiąc i dzień założenia

| Miesiąc założenia | 66.29 bez 66.22 | reszta |
|---|---:|---:|
| 1 | 8,6% | 10,5% |
| 2 | 8,1% | 7,7% |
| 3 | 9,4% | 8,2% |
| 4 | 6,2% | 8,1% |
| 5 | 8,1% | 8,1% |
| 6 | 9,4% | 8,7% |
| 7 | 8,6% | 8,5% |
| 8 | 8,1% | 7,5% |
| 9 | 6,2% | 9,0% |
| 10 | 6,8% | 8,9% |
| 11 | 9,4% | 7,6% |
| 12 | **11,2%** | 7,0% |
| **start 1. dnia miesiąca** | **79,2%** (2016–2024: 86,7%) | 25,2% (2016–2024: 23,3%) |

- Rozkład po miesiącach jest **prawie równomierny**, bez sezonu naborów. Jedyna różnica: grudzień
  11% vs 7% (n = 43, mieści się w szumie). Starty rozłożone na 76 różnych miesięcy, maks. 10 firm w
  jednym miesiącu w trzech szablonach z tabeli (3) — to ciągła rekrutacja, nie fale.
- Natomiast **dzień** jest uderzający: 79% firm startuje 1. dnia miesiąca, w reszcie 25%.

### (2) Czas do zamknięcia: dni 330–420

Zamknięcia (data zakończenia − data rozpoczęcia, w dniach), przedziały 10-dniowe:

| Dni | 66.29 bez 66.22 | reszta |
|---|---:|---:|
| 330–339 | 2 | 102 |
| 340–349 | 0 | 41 |
| 350–359 | 1 | 68 |
| **360–369** | **197** | 128 |
| 370–379 | 5 | 62 |
| 380–389 | 1 | 74 |
| 390–399 | 27 | 116 |
| 400–409 | 0 | 54 |
| 410–420 | 0 | 93 |

- W grupie 66.29 bez 66.22: **197 z 233 zamknięć w tym oknie przypada na dni 364–365** (144 + 53). To jest
  dokładnie „od 1. dnia miesiąca do ostatniego dnia 12. miesiąca”. Drugi, mniejszy pik 393–396 dni
  (27) to 13 pełnych miesięcy. Poza tymi dniami — praktycznie zero.
- W reszcie piki są przy 334, 364 i 394 dniach i mają podobną wielkość (29 / 32 / 27 zamknięć). To efekt
  zamykania firm z końcem miesiąca kalendarzowego, nie progu 12 miesięcy. Przedział 360–369 jest tylko
  o ok. 20 zamknięć wyższy niż średnia sąsiednich pików (11 i 13 mies.). Jeśli istnieje „efekt dotacji”
  w populacji, to jest rzędu kilkudziesięciu firm na 14 lat i ponad 40 tys. firm — niewidoczny.

### (3) Skan zestawów kodów PKD (≥ 30 firm)

109 dokładnych zestawów zadeklarowanych kodów (główny + dodatkowe) ma ≥ 30 firm (razem 12 234 firm).
Dla każdego: spadek KM S(9 mies.) − S(13 mies.) i udział zamknięć w 11.–13. miesiącu. Pierwsze 8 wg spadku:

| # | Zestaw kodów | n | Spadek 9→13 mies. | Zamknięcia w 11.–13. mies. | Zamknięte (wszystkie lata) | Start 1. dnia | Lata startu |
|---:|---|---:|---:|---:|---:|---:|---|
| 1 | 63.99 + 66.19 + 66.29 + 73.20 + 74.90 | 143 | **90,9 p.p.** | 90,9% | 100% | 91,6% | 2015–2021 |
| 2 | 63.99 + 66.29 + 73.20 + 74.90 | 39 | **84,6 p.p.** | 84,6% | 100% | 94,9% | 2016–2023 |
| 3 | 66.29 + 73.20 + 74.90 + 82.19 | 42 | **66,7 p.p.** | 66,7% | 100% | 100% | 2022–2023 |
| 4 | 47.82 (handel na straganach) | 41 | 12,2 p.p. | 6,9% | 71% | 41,5% | 2012–2025 |
| 5 | 81.21 + 81.29 + 81.30 + 96.09 (sprzątanie) | 61 | 9,8 p.p. | 4,9% | 100% | 72,1% | 2016–2023 |
| 6 | 66.22 + 66.29 | 56 | 8,9 p.p. | 9,7% | 55% | 35,7% | 2012–2025 |
| 7 | 66.19 | 62 | 8,1 p.p. | 9,1% | 53% | 33,9% | 2012–2025 |
| 8 | 56.10.A + 56.21 + 56.29 + 56.30 (gastronomia) | 38 | 7,9 p.p. | 0% | 68% | 28,9% | 2012–2023 |

Mediana dla 109 zestawów: spadek 1,9 p.p., 1,6% zamknięć w 11.–13. miesiącu. Żaden zestaw bez 66.29 nie
przekracza 12,2 p.p. (pozycja 4: 41 firm, 2 zamknięcia w oknie — w granicach szumu).

- **Klif mają dokładnie trzy zestawy — i są to warianty tego samego szablonu** (66.29 + 73.20 badanie rynku
  + 74.90 pozostała działalność profesjonalna, plus 63.99 / 66.19 / 82.19). Razem 224 firmy: **wszystkie
  zamknięte**, wszystkie z `dataZakonczenia` (dobrowolne zakończenie), 67–83% dokładnie po 364–365 dniach.
- Szablony **następują po sobie w czasie** (2015–2021 → 2016–2023 → 2022–2023), jakby zmieniała się
  instrukcja rejestracji, a nie sama działalność.
- Zestaw 66.22 + 66.29 (prawdziwi agenci) i sam 66.19 — bez klifu.
- Poboczna obserwacja: zestaw sprzątający (pozycja 5, 61 firm) też ma 100% zamkniętych i 72% startów
  1. dnia miesiąca, ale bez cyklu 12-miesięcznego. Możliwy podobny mechanizm „JDG zamiast etatu” z innym
  czasem trwania; nie badane dalej.

### Werdykt

| Przewidywanie | H1 dotacja | H2 program współpracy | Wynik |
|---|---|---|---|
| Klif w wielu branżach | tak | nie, jeden szablon | **3 zestawy, jeden szablon → H2** |
| Część firm działa po 12 mies. | tak | prawie nikt | **0 z 224 działa → H2** |
| Skok ok. dnia 365 w całej populacji | tak | nie | **brak (piki 11/12/13 mies. równe) → H2** |
| Daty wyrównane do kalendarza | niekoniecznie | tak | **start 1. dnia 79–100%, koniec po 364–365 dniach → H2** |
| Sezon startów | nabory | ciągła rekrutacja | **brak sezonu → H2** |

Dane konsekwentnie wspierają **H2: rejestracje według jednego szablonu z z góry ustalonym
12-miesięcznym (rzadziej 13-miesięcznym) okresem działania**. H1 nie tłumaczy ani jednorodności kodów,
ani 100% zamknięć. CEIDG nie zawiera umów, więc nie wiemy, *kto* stoi za szablonem — i tego nie badamy
(zasada: tylko agregaty, bez wskazywania podmiotów).

Ograniczenie: H1 nie jest wykluczona dla pojedynczych firm w populacji — tylko jako wyjaśnienie klifu.

Odtworzenie: `python -m src.analysis.run_stage1 --snapshot 2026-12-07` → `stage1_sens_pkd6629_start_month`,
`stage1_sens_pkd6629_closure_days`, `stage1_sens_code_set_scan` (`sensitivity.start_month_distribution`,
`closure_day_histogram`, `code_set_scan`, grupy z `cliff_groups`).
