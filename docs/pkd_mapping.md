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
- Przyczyną jest **subpopulacja agentów**: 40 wpisów (24% działu) z głównym 63.99.Z i dodatkowym
  **66.29.Z** (działalność wspomagająca ubezpieczenia i fundusze emerytalne), głównie kohorty 2021–2023.
  S(1) = 45%, S(3) = 5%, S(5) = 2,5%; mediana czasu do zamknięcia ≈ 12 miesięcy, zamknięcia z
  `dataZakonczenia` (dobrowolne). Wzorzec typowy dla sieci sprzedaży, które wymagają od współpracowników
  założenia JDG. Bez nich dział 63 ma S(5) = 53,7% (n = 124).
- Ten sam kod dodatkowy w całej próbie: 974 firmy, S(5) = 40,4% vs 64,4% dla reszty, mediana 2,8 roku.
  Najwięcej w działach 66, 73, 82, 64 — tłumaczy to też słaby wynik działu 66.
- Decyzja: **klasyfikacja zostaje po PKD głównym** (tak deklaruje przedsiębiorca). Wyniki działów 63 i 66
  opisujemy z tym zastrzeżeniem. Odtworzenie: `stage1_sens_div63_agents_6629`, `stage1_sens_all_agents_6629`
  (`sensitivity.secondary_code_split`).
