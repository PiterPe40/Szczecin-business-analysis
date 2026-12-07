# Etap 1 — metodologia przeżywalności firm

## Pytanie

Jaki odsetek jednoosobowych działalności gospodarczych (JDG) zarejestrowanych w Szczecinie działa
nadal po 1, 3 i 5 latach — w podziale na branże (PKD)?

## Populacja

- Wpisy CEIDG z adresem głównego miejsca działalności w gminie Szczecin
  (`gmina=Szczecin` w API + kontrola `terc` zaczynającego się od `3262011`).
- Data rozpoczęcia w oknie **2012-01-01 – 2025-12-31** (parametr `date_range`).
  Dlaczego od 2012: CEIDG działa od 07.2011; firmy zamknięte przed migracją z gminnych ewidencji
  w ogóle nie trafiły do rejestru. Starsze kohorty byłyby więc sztucznie „nieśmiertelne”
  (left truncation / survivorship bias).
- Wykluczone: status `OCZEKUJE_NA_ROZPOCZECIE_DZIALANOSCI`, brak lub błędne daty.

## Definicje

| Pojęcie | Definicja |
|---|---|
| start | `dataRozpoczecia` |
| zdarzenie (koniec firmy) | `dataZakonczenia`, a gdy brak — `dataWykreslenia` |
| obserwacja ucięta (censoring) | firma nadal w rejestrze na dzień snapshotu (`AKTYWNY`, `ZAWIESZONY`, `WYLACZNIE_W_FORMIE_SPOLKI`) |
| branża | PKD główne (`pkdGlowny`), grupowanie po dziale (2 cyfry) i sekcji (litera, tylko PKD 2007) |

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
python -m src.ingest.ceidg all --snapshot <data>
python -m src.transform.ceidg_clean --snapshot <data>
python -m src.analysis.run_stage1 --snapshot <data>
```

Wyniki: `data/processed/survival_*_szczecin_<data>.parquet`, widoki `stage1_*` w
`data/szczecin.duckdb`, wykresy `outputs/charts/01_survival_*`.
