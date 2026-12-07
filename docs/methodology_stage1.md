# Etap 1 — metodologia przeżywalności firm

## Pytanie

Jaki odsetek jednoosobowych działalności gospodarczych (JDG) zarejestrowanych w Szczecinie działa
nadal po 1, 3 i 5 latach — w podziale na branże (PKD)?

## Populacja

- Wpisy CEIDG z adresem głównego miejsca działalności w Szczecinie, z dwóch źródeł:
  - **firmy żyjące** (aktywne, zawieszone, wyłącznie w spółce cywilnej) — raport CSV
    „Zarejestrowane działalności – zachodniopomorskie”, filtr `Gmina = Szczecin`;
  - **firmy wykreślone** — API `/firmy?status=WYKRESLONY&miasto=Szczecin` + `/firma`, kontrola
    `terc` zaczynającego się od `3262011`.
  - Firma zamknięta po wygenerowaniu raportu występuje w obu źródłach → wygrywa rekord z API
    (klucz: hash NIP/REGON + data startu).
- Data rozpoczęcia w oknie **2012-01-01 – 2025-12-31** (parametr `date_range`).
  Dlaczego od 2012: CEIDG działa od 07.2011; firmy zamknięte przed migracją z gminnych ewidencji
  w ogóle nie trafiły do rejestru. Starsze kohorty byłyby więc sztucznie „nieśmiertelne”
  (left truncation / survivorship bias).
- Uwaga: firmy wykreślone są pobierane tylko ze startem ≥ 2012, więc **`date_range` nie może zaczynać
  się wcześniej niż `--start-year` pobierania** — inaczej starsze kohorty miałyby same firmy żyjące.
- Wykluczone: status `OCZEKUJE_NA_ROZPOCZECIE_DZIALANOSCI`, brak lub błędne daty.

## Definicje

| Pojęcie | Definicja |
|---|---|
| start | `dataRozpoczecia` |
| zdarzenie (koniec firmy) | `dataZakonczenia`, a gdy brak — `dataWykreslenia` |
| obserwacja ucięta (censoring) | firma nadal w rejestrze na dzień snapshotu (`AKTYWNY`, `ZAWIESZONY`, `WYLACZNIE_W_FORMIE_SPOLKI`) |
| branża | PKD główne, **ujednolicone do PKD 2025** (kody 2007 przez oficjalny klucz GUS, patrz `pkd_mapping.md`); grupowanie po dziale (`pkd2025_division`) i sekcji (`pkd2025_section`) |

**Wariant wrażliwości:** zawieszenie trwające w dniu snapshotu traktujemy jako koniec firmy
(`suspension_as_exit=True`). Różnica między wariantami pokazuje, ile „żywych” firm jest de facto
uśpionych.

## Metoda

- Estymator Kaplana–Meiera (`lifelines`) — poprawnie uwzględnia firmy założone niedawno, które
  jeszcze nie mogły „dożyć” 5 lat. Raportujemy S(1), S(3), S(5) z 95% CI, liczbę firm `n`,
  liczbę zdarzeń i liczbę firm w ryzyku na danym horyzoncie.
- Grupy z `n < 100` są oznaczane `reliable = False` i nie trafiają na wykresy.
- Kontrola krzyżowa: prosta przeżywalność kohort (`cohort_survival`) — dla roczników, które
  można obserwować pełne h lat, odsetek wciąż działających. Powinna być zgodna z KM.

## Odtworzenie

```
python -m src.ingest.ceidg all --snapshot <data>      # raporty + wykreślone z API (~7–8 h, wznawialne)
python -m src.analysis.run_stage1 --snapshot <data>   # transformacja + analiza + wykresy
```

Wyniki: `data/processed/survival_*_szczecin_<data>.parquet`, widoki `stage1_*` w
`data/szczecin.duckdb`, wykresy `outputs/charts/01_survival_*`.
