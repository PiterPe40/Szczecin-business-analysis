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
