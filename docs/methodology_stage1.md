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

## Analizy wrażliwości (snapshot 2026-12-07)

Liczone w `src/analysis/sensitivity.py`, uruchamiane przez `run_stage1`. Wyniki:
`data/processed/sens_*_szczecin_<data>.parquet` (widoki `stage1_sens_*`). Flaga: różnica S(5)
większa niż 5 p.p., tylko gdy obie grupy mają `n >= 100`.

Wynik główny (start 2012–2025, n = 43 275): **S(1) = 90,7%, S(3) = 75,3%, S(5) = 63,8%**;
z zawieszeniem jako wyjściem: 87,5% / 67,2% / 52,6%.

### (1) Tylko firmy z PKD 2007 (`pkd_year=2007`)

- Próba: 29 985 firm (69% wszystkich). Ale to **94% wykreślonych i tylko ~50% żyjących** —
  żyjące firmy przechodzą na PKD 2025 przy aktualizacji wpisu, zamknięte nigdy.
- S(5) ogółem spada o **11,0 p.p.** (63,8% → 52,9%); per dział mediana −10,0 p.p. (IQR −12,3 do −8,1),
  zakres −18,1 (55 Zakwaterowanie) do +0,2 p.p. Flaga > 5 p.p.: **37 z 38** wiarygodnych działów.
- Ranking działów prawie się nie zmienia (Spearman ρ = 0,95; te same dwa najsłabsze działy: 63 i 66).
- **Wniosek:** różnica to niemal jednolite przesunięcie wynikające z selekcji na wynik (kto żyje,
  ten ma PKD 2025), a nie z błędów klucza PKD 2007→2025. Wariant „tylko PKD 2007” jest obciążony
  w dół i **nie nadaje się jako wynik**; potwierdza za to, że ujednolicenie do PKD 2025 i analiza na
  pełnej próbie są konieczne. Ponieważ ranking jest stabilny, wnioski porównawcze („dział X przeżywa
  gorzej niż Y”) są odporne na wybór wersji PKD.

### (2a) Okno od 2018 (`date_range=("2018-01-01", "2025-12-31")`)

- Próba: 20 431 firm. S(1) bez zmian (90,9% vs 90,7%), S(5) wyższe o **+7,5 p.p.** (71,3%);
  per dział mediana +7,0 p.p. Flaga > 5 p.p.: 23 z 32 wiarygodnych działów. Ujemne różnice tylko
  w 53, 63, 73. Ranking stabilny (ρ = 0,95).
- Uwaga: S(5) dla okna od 2018 opiera się wyłącznie na kohortach 2018–2021.

### (2b) Trend kohort S(1) i S(3), 10 największych działów

Udział firm działających po h latach (pełne kohorty, bez estymacji), kohorty 2012–2017 vs 2018+:

| Dział | ΔS(1) p.p. | ΔS(3) p.p. |
|---|---|---|
| 43 Roboty specjalistyczne | +3,6 | **+12,8** |
| 96 Usługi osobiste | +2,2 | **+12,5** |
| 85 Edukacja | +0,5 | +8,2 |
| 68 Nieruchomości | +1,8 | +5,6 |
| 46 Hurt | −0,3 | +5,4 |
| 86 Ochrona zdrowia | +0,9 | +4,6 |
| 49 Transport lądowy | −2,8 | +4,3 |
| 47 Detal | −0,7 | +4,2 |
| 62 IT | −2,0 | +2,3 |
| 69 Prawo i księgowość | +0,9 | −0,1 |

- **Wniosek:** pierwszy rok przeżywa się tak samo jak dekadę temu (±3 p.p.), ale **lata 2–3 są dziś
  łagodniejsze** — szczególnie w budowlance i usługach osobistych. Hipotezy (niezweryfikowane):
  od 2018 działalność nierejestrowana zabiera z CEIDG najmniejsze, najbardziej kruche firmy;
  ulga na start / Mały ZUS / Mały ZUS Plus obniżają koszt przetrwania lat 2–3; tarcze COVID
  2020–2021 wymagały utrzymania działalności. W tym samym czasie liczba nowych JDG w próbie spada
  z ~4,1 tys./rok (2014–2017) do ~2,2–2,6 tys./rok (2019+), co jest spójne z hipotezą selekcji.
- **Doprecyzowanie (wykres `02_survival_trend_by_cohort`):** to nie jest trend „dekada temu gorzej, dziś
  lepiej”, tylko **dołek kohort 2014–2017**. Wszystkie firmy, S(3): 2012–2013 ≈ 80%, 2014–2017 68–71%,
  2021–2023 80–81%. S(1) ma płytszy dołek w 2016–2017 (86% wobec 91–94%). Porównanie „2012–2017 vs
  2018+” w tabeli wyżej uśrednia dołek z dobrymi latami 2012–2013. Przyczyna dołka nieustalona —
  kandydaci: fala rejestracji 2014–2017 (~4 tys./rok, najwięcej w próbie), zmiany ZUS/podatkowe,
  jakość wykreśleń z urzędu.
- **Konsekwencja dla wyników:** średnia z lat 2012–2025 zaniża S(3)/S(5) dla firm zakładanych dziś.
  W postach podajemy wynik główny, a jako „dzisiejszą” perspektywę — wariant od 2018 / ostatnie kohorty.

### (3) Dział 63 i firmy z kodem dodatkowym 66.29.Z

Najsłabszy dział 63 nie jest artefaktem klucza PKD — ciągnie go w dół 40 wpisów z
szablonu 63.99.Z + 66.29.Z, S(5) = 2,5%). Bez nich S(5) = 53,7%. W całej próbie firmy z 66.29.Z: S(5) = 40,4%
vs 64,4%. Klasyfikacja zostaje po PKD głównym; szczegóły w `pkd_mapping.md`.

### (4) Wykrywanie artefaktów rejestracji — kryteria ustalone PRZED liczeniem (2026-12-11)

Cel: znaleźć w całej próbie grupy rejestracji, których „przeżywalność” nie mierzy losu firmy, tylko
z góry ustalony okres działania (jak szablon 66.29 z `pkd_mapping.md`). Kryteria zapisano i
zacommitowano przed uruchomieniem analizy. Uczciwie: ich kształt podpowiedział przypadek 66.29, który
był już znany. Progi poniżej nie były potem zmieniane; jeśli zostaną zmienione, zmiana trafi do tej
sekcji z datą i uzasadnieniem.

**Populacja:** jak w analizie głównej (firmy założone 2012–2025, `SurvivalParams()` domyślne).

**Klastry zestawów kodów.** Zestaw = zbiór wszystkich zadeklarowanych kodów firmy (`pkd_all`, oryginalne
symbole). Podobieństwo Jaccarda J(A, B) = |A ∩ B| / |A ∪ B|. Klastrowanie zachłanne „lider”: zestawy
sortowane malejąco wg liczby firm (remisy alfabetycznie). Każdy zestaw trafia do pierwszego lidera z
J ≥ 0,8, w przeciwnym razie sam zostaje liderem. Bez łańcuchowania: członek musi być podobny do lidera,
a nie do dowolnego członka. Analizowane klastry: **≥ 15 firm**.

**Miesiąc życia:** k = ⌊dni / 30,4375⌋ + 1, gdzie dni = data zakończenia (lub stan) − data rozpoczęcia.
Np. zamknięcie po 364 dniach → miesiąc 12. Hazard tablicowy:
h_k = zamknięcia w miesiącu k / (narażeni na początku k − ½ · ucięci w k). Zakres: k = 1…60.

**Wskaźniki klastra i baza populacyjna** (cała próba):

- **A. Start 1. dnia miesiąca:** udział ≥ 0,6 **i** jednostronny test dwumianowy wobec udziału w
  populacji p < α.
- **B. Zamknięte:** wśród firm założonych ≥ 36 miesięcy przed stanem (min. 10 takich firm) udział
  zamkniętych ≥ 0,9 **i** test dwumianowy wobec populacji (te same kryterium wieku) p < α.
- **C. Koncentracja rejestracji w czasie:** maksymalny udział startów klastra w dowolnym oknie 24 kolejnych
  miesięcy kalendarzowych ≥ 0,5 **i** ≥ 3 × udział populacji w tym samym oknie.
- **D. Skok zamknięć w miesiącu k** (dowolne k = 1…60): oczekiwane e_k = narażeni_k · h_pop,k · RR_−k,
  gdzie RR_−k = (zamknięcia klastra − c_k) / (oczekiwane klastra − e_pop,k) to ryzyko względne klastra
  liczone bez miesiąca k. Skok, gdy c_k ≥ 5, c_k / e_k ≥ 3 **i** P(Poisson(e_k) ≥ c_k) < α.
  Raportowany jest miesiąc z najmniejszym p oraz udział zamknięć klastra przypadający na ten miesiąc.

**Korekta wielokrotnych porównań:** Bonferroni. Dla A i B α = 0,05 / liczba klastrów. Dla D
α = 0,05 / (liczba klastrów × 60).

**Flaga „artefakt”:** klaster ≥ 15 firm spełniający **D oraz co najmniej jedno z A, B, C**, **albo**
**A, B i C jednocześnie** (szablon bez jednego okresu, np. rotacja „JDG zamiast etatu”).

**Skoki w 6. i 24. miesiącu wg działów** (osobno, bez klastrów; hipotezy: koniec ulgi na start po 6
pełnych miesiącach i koniec preferencyjnego ZUS po 24 miesiącach). Dla każdego działu PKD 2025 (główny)
i okna W ∈ {6–7, 24–25} (dwa miesiące, bo ulga liczy się od pierwszego pełnego miesiąca kalendarzowego) oraz
dodatkowo {30–31}: preferencyjny ZUS zaczyna się po uldze na start, więc kończy się ok. 30. miesiąca. Hazard w
oknie porównujemy z hazardem tego samego działu w miesiącach sąsiednich (3 przed i 3 po oknie):
e_W = narażeni_W · h_sąsiedzi. Skok, gdy zamknięcia w oknie ≥ 10, c_W / e_W ≥ 1,5 **i**
P(Poisson(e_W) ≥ c_W) < 0,05 / (liczba działów × 3). Tak samo dla całej populacji.

**Porównanie rankingu działów:** S(1/3/5) KM wg działu PKD 2025 (główny), próba pełna vs bez firm z
klastrów oflagowanych jako artefakt. Raport: ΔS(5) w p.p., zmiana miejsca w rankingu S(5) (tylko działy
wiarygodne, n ≥ `min_n`). Istotna zmiana: |ΔS(5)| > 2 p.p. lub przesunięcie o ≥ 3 miejsca.

#### Wyniki (2026-12-11, stan CEIDG 2026-12-07; kryteria bez zmian)

**Klastry.** 23 543 różnych zestawów kodów (21 108 występuje u jednej firmy) → 229 klastrów ≥ 15 firm
(15 544 firm, 36% próby). α Bonferroniego: A/B 2,2·10⁻⁴, D 3,6·10⁻⁶. Bazy populacyjne: start 1. dnia
25,7%, zamknięte wśród firm ≥ 36 mies. 45,8%. Kryteria spełnia: A — 10 klastrów, B — 9, C — 24, D — 3.

**Flaga „artefakt”: 3 klastry, 248 firm (0,6% próby)** — wszystkie to warianty szablonu 66.29:

| Lider klastra | Zestawów | n | A start 1. dnia | B zamknięte | C koncentracja (udział / krotność) | D skok |
|---|---:|---:|---:|---:|---|---|
| 63.99 + 66.19 + 66.29 + 73.20 + 74.90 | 4 | 187 | 91% | 100% | 0,43 / 3,2× ✗ | mies. 12 i 13 (151 zamknięć, 34× oczekiwanie) |
| 66.29 + 73.20 + 74.90 + 82.19 | 1 | 42 | 100% | 100% | 1,00 / 8,3× | mies. 12 (28, 18×) |
| 63.99 + 66.29 + 74.90 + 82.19 | 1 | 19 | 100% | 100% | 1,00 / 8,3× | mies. 12 (10, 10×) |

- **Skok zamknięć (D) ma tylko szablon 66.29 — w całej próbie żaden inny klaster nie ma skoku w żadnym
  miesiącu 1–60.** To odpowiedź na pytanie, czy „klif 12. miesiąca” to szersze zjawisko: nie.
- Cały pik 12. miesiąca w populacji to ten szablon: hazard w mies. 12 = 11,2‰ w pełnej próbie, **6,4‰ bez
  248 firm** — tyle co w sąsiednich miesiącach (10.–14. bez 12.: 5,7–7,4‰). Tabela `stage1_anomaly_population_hazard`.
- **Bliskie przypadki (2 kryteria, bez flagi):**
  - sprzątanie 81.21 + 81.29 + 81.30 + 96.09 (62 firmy): A (73%) i B (100%), C nie (udział 0,50, ale
    krotność 2,6 < 3), D nie — rotacja bez stałego okresu;
  - trzy małe klastry z 63.12 (portale; 63.12 + 74.30, 62.01 + 63.12, 47.41 + 63.12; 17–25 firm, starty 2014–2018):
    A + C, ale **przeżywają** (zamknięte 13–29%). To ta sama fala rejestracji „portali”, która zawyża dział 60
    w etapie 2 (`limitations.md` p. 25) — artefakt podaży, nie przeżywalności;
  - 47.79 (21 firm), 85.59.B + 86.90.C + 86.90.E (15 firm): B + C lub A + C.
  Zgodnie z kryteriami nie są oflagowane; progów po fakcie nie zmieniamy.

**Skoki w 6. / 24. / 30. miesiącu wg działów** (α = 0,05 / (78 działów z firmami × 3) = 2,1·10⁻⁴; tabela
`stage1_anomaly_window_jumps`):

| Grupa | Miesiące życia | Zamknięcia | Oczekiwane z sąsiednich mies. | Krotność | p | Skok |
|---|---|---:|---:|---:|---:|---|
| cała próba | 6–7 | 544 | 531,2 | 1,02 | 0,29 | nie |
| cała próba | 24–25 | 748 | 518,8 | **1,44** | 2·10⁻²¹ | nie (próg 1,5) |
| cała próba | 30–31 | 560 | 531,9 | 1,05 | 0,12 | nie |
| 43 Roboty budowlane specjalistyczne | 24–25 | 105 | 68,3 | 1,54 | 2·10⁻⁵ | **tak** |
| 96 Pozostałe usługi osobiste | 24–25 | 70 | 28,1 | 2,49 | 2·10⁻¹¹ | **tak** |
| 85 Edukacja | 30–31 | 32 | 13,4 | 2,39 | 1·10⁻⁵ | **tak** |

- **Ulga na start (6 mies.): brak efektu** — ani w populacji, ani w żadnym dziale (maks. 1,58×, p = 0,04).
- **Preferencyjny ZUS (24 mies.): wyraźny sygnał.** W całej próbie krotność 1,44 nie przekracza progu 1,5,
  ale p ≈ 10⁻²¹, a hazard po 24. miesiącu **nie wraca** do poprzedniego poziomu (mies. 2–23 poza 12.: 5,6–7,9‰;
  mies. 24–40: 7,6–11,3‰). To raczej trwały wzrost kosztu działalności niż jednorazowe zamknięcia.
  Nie jest to efekt „rocznic”: w miesiącu 36 nie ma skoku (7,9‰), a pik w 12. miesiącu znika po usunięciu
  artefaktów. Najsilniej w działach 96 (usługi osobiste, np. fryzjerstwo, kosmetyka) i 43 (wykończenia).
- Dział 85 (edukacja) w mies. 30–31 = 6 mies. ulgi na start + 24 mies. preferencyjnego ZUS. Spójne z
  korzystaniem z obu ulg po kolei, ale CEIDG nie mówi, kto z ulg korzystał — to interpretacja.

**Ranking przeżywalności działów: z artefaktami vs bez** (41 działów wiarygodnych; tabela
`stage1_anomaly_ranking_comparison`):

| Dział | n | Usunięto | S(5) pełna | S(5) bez artefaktów | Δ p.p. | Miejsce | Istotna zmiana |
|---|---:|---:|---:|---:|---:|---|---|
| 73 Reklama i badanie rynku | 708 | 78 | 55,6% | 62,5% | +7,0 | 29 → **18** | tak |
| 63 Hosting i usługi informacyjne | 164 | 28 | 41,0% | 49,5% | +8,5 | 41 → 38 | tak |
| 66 Wsparcie finansów i ubezpieczeń | 1 180 | 103 | 42,1% | 46,1% | +4,0 | 40 → 40 | tak |
| 82 Obsługa biura i wsparcie firm | 1 073 | 21 | 60,0% | 61,2% | +1,2 | 22 → 22 | nie |
| 74 Pozostałe usługi profesjonalne | 1 309 | 18 | 69,0% | 69,9% | +1,0 | 10 → 10 | nie |
| cała próba | 43 275 | 248 | 63,8% | 64,2% | +0,4 | — | — |

- Pozostałe działy przesuwają się o 1–2 miejsca w dół wyłącznie dlatego, że 73 i 63 idą w górę.
- Najmocniej zmienia się **73 (reklama i badanie rynku): z dolnej połowy do górnej**. Teza wykresu 1
  („sklepy, transport i gastronomia szybko znikają”) się nie zmienia; 66 nadal jest przedostatni.
- Decyzja: **ranking główny bez wykluczeń** (kryteria są nasze); dział 73 opisujemy z zastrzeżeniem.

## Odtworzenie

```
python -m src.ingest.ceidg all --snapshot <data>      # raporty + wykreślone z API (~7–8 h, wznawialne)
python -m src.analysis.run_stage1 --snapshot <data> [--lang pl|en|both]   # transformacja + analiza + wykresy
```

Wyniki: `data/processed/survival_*_szczecin_<data>.parquet`, widoki `stage1_*` w
`data/szczecin.duckdb`, wykresy `outputs/charts/0N_*_<data>_{pl,en}.png`. Wykrywanie artefaktów
(`src/analysis/anomalies.py`): widoki `stage1_anomaly_clusters`, `stage1_anomaly_artefact_spikes`,
`stage1_anomaly_window_jumps`, `stage1_anomaly_population_hazard`, `stage1_anomaly_ranking_comparison`.

### Wykresy w dwóch językach

- Teksty wykresów (tytuły, podtytuły, osie, legendy, stopka źródła) — słownik `src/viz/labels.py` (`TEXT`),
  szablony z polami liczonymi z danych. Test pilnuje, że każdy klucz ma wersję PL i EN z tymi samymi polami.
- Nazwy branż PL: skróty oficjalnych nazw działów PKD 2025 (`DIVISION_SHORT_PL`, ≤ 34 znaki). Oficjalne nazwy
  w `docs/reference/pkd2025_divisions_pl.csv`, wygenerowane z PDF GUS:
  `python -m src.transform.pkd_names data/raw/gus_pkd_keys_<data>/KlasyfikacjaPKD2025.pdf`.
- Nazwy EN: `PKD2025_DIVISION_NAMES_EN` bez dopisków w nawiasach.
- Format PL: data `7.12.2026`, separator tysięcy — twarda spacja; odmiana „po 5 latach” / „5 lat” / „3 lata”.
