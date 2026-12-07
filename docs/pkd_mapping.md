# PKD 2007 → PKD 2025

## Stan na 2026-12-07

- Pole `rokPkd` w CEIDG mówi, w której klasyfikacji zapisane są kody danej firmy.
- PKD 2025 opiera się na NACE Rev. 2.1. Zmieniły się m.in. litery sekcji (dawna sekcja J
  podzielona, sekcje od K w górę przesunięte) oraz część działów — **nie wolno** stosować tabeli
  sekcji PKD 2007 do kodów PKD 2025.
- W kodzie (`src/transform/pkd.py`) sekcja jest wyliczana wyłącznie dla `rokPkd = 2007`.
  Dla PKD 2025 `pkd_section` = brak, a dział (2 cyfry) zostaje w oryginalnej klasyfikacji.

## Do zrobienia

1. Pobrać oficjalny klucz powiązań PKD 2007 ↔ PKD 2025 z GUS i zapisać w `data/raw/` (z datą).
2. Zbudować tabelę mapowania na poziomie podklasy → ujednolicić do jednej klasyfikacji.
3. Zdecydować kierunek: dla analizy historycznej (kohorty 2012–2024) naturalny jest PKD 2007.
4. Opisać relacje 1:N (jeden kod 2007 → kilka kodów 2025) i regułę wyboru.

Dla etapu 1 wpływ jest ograniczony: kohorty mierzalne na 3–5 lat zaczynały działalność przed 2025,
więc w większości mają PKD 2007 — do potwierdzenia na danych.
