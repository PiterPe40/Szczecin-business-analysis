# Ograniczenia danych

Lista rzeczy, których nie wiemy albo które mogą zniekształcać wnioski. Materiał także na post.

## CEIDG / etap 1

1. **Tylko JDG (i wspólnicy spółek cywilnych).** CEIDG nie obejmuje spółek z KRS (sp. z o.o., S.A.).
   Branże, w których dominują spółki (np. IT na większą skalę, deweloperka), są niedoreprezentowane.
2. **Zamknięcie w rejestrze ≠ porażka biznesu.** Wykreślenie może oznaczać przekształcenie w spółkę,
   przejście na etat, emeryturę, przeprowadzkę albo śmierć przedsiębiorcy. Mierzymy przeżywalność wpisu, nie sukces.
3. **„Żywa” firma może nie działać.** Wiele JDG jest formalnie aktywnych bez obrotów; zawieszenia
   widać tylko częściowo (wariant wrażliwości `suspension_as_exit`).
4. **Adres = adres bieżący.** API zwraca obecny adres działalności. Firma, która przeniosła się
   ze Szczecina do Polic, zniknie z naszej próby; firma przeniesiona do Szczecina — pojawi się
   z całą historią. Efekt netto nieznany.
5. **Tylko główne miejsce wykonywania działalności.** Dodatkowe adresy (np. lokal usługowy
   w Szczecinie firmy zarejestrowanej w Dobrej) nie są uwzględniane.
6. **Left truncation przed 2012.** Firmy zamknięte przed uruchomieniem CEIDG (07.2011) nie
   występują w rejestrze — stąd okno analizy od 2012 r.
7. **PKD główne deklaruje przedsiębiorca** i rzadko je aktualizuje; faktyczna działalność może się różnić.
8. **PKD 2007 vs PKD 2025.** 44% żyjących firm ma już PKD 2025, wykreślone prawie wyłącznie PKD 2007.
   Ujednolicamy do PKD 2025 oficjalnym kluczem GUS 1:1 — przy podziałach 1:n to przybliżenie
   (np. e-commerce 47.91.Z trafia do 47.71.Z „odzież”). Szczegóły: `pkd_mapping.md`.
9. **Brak przychodów, zatrudnienia, rentowności JDG** — CEIDG ich nie zawiera.
10. **Brak czynszów najmu** — w żadnym z publicznych źródeł (do uzupełnienia w etapie 3).
11. **Dwa źródła, dwa momenty.** Firmy żyjące pochodzą z raportu wygenerowanego dzień przed pobraniem
    z API; firmy zamknięte w tym oknie są deduplikowane, ale moment snapshotu jest przybliżony do ±1 dnia.
12. **Definicja „Szczecina” różni się między źródłami.** Raport filtrujemy po `Gmina`, API po `miasto`
    + TERC. W API `miasto=Szczecin` daje 90 610 wpisów, `gmina=Szczecin` 88 907.
13. **~2,5% żyjących firm nie ma PKD głównego** (1 025 z 41 460) — wypadają z analiz branżowych,
    zostają w ogólnej przeżywalności.

14. **Wersja PKD koreluje z wynikiem.** 94% wykreślonych ma PKD 2007, wśród żyjących tylko ~50%
    (żyjące aktualizują wpis). Każdy podział „po wersji PKD” jest obciążony — wariant „tylko PKD 2007”
    zaniża S(5) o ~10 p.p. w niemal każdym dziale. Ranking działów jest jednak stabilny (ρ = 0,95).
15. **Średnia z 14 lat ≠ dzisiejsze warunki.** Kohorty od 2018 mają S(3) wyższe o 2–13 p.p. (przy
    podobnym S(1)), a liczba nowych JDG w próbie spada od 2018 r. Przyczyna nieustalona (działalność
    nierejestrowana, ulgi ZUS, tarcze COVID, a może opóźnione wykreślenia — patrz pkt 16).
16. **Opóźnione wykreślenia.** 16% wykreślonych (2 957 z 18 390) nie ma `dataZakonczenia` — data końca
    to data wykreślenia, często z urzędu, z opóźnieniem (90. percentyl różnicy wykreślenie − zakończenie:
    396 dni). Najnowsze kohorty mogą mieć jeszcze „martwe” firmy niewykreślone → lekkie zawyżenie S(1)–S(3)
    dla 2024–2025.
17. **Spadek liczby rejestracji w próbie** (z ~4,1 do ~2,3 tys./rok) niezweryfikowany ze statystyką GUS
    nowych rejestracji dla Szczecina — do sprawdzenia w etapie 2 (BDL).
18. **PKD główne nie zawsze opisuje model biznesu.** Firmy z kodem dodatkowym 66.29.Z rejestrują się też
    pod 63.99.Z, 73.20.Z, 82.19.Z. To 974 firmy (2,3% próby) o S(5) = 40%, z medianą życia ~2,8 roku —
    zaniżają wyniki działów 63 i 66. To w większości nie agenci ubezpieczeniowi (66.22), tylko jeden szablon
    rejestracji z 12-miesięcznym okresem działania. Szczegóły: `pkd_mapping.md`.
18a. **Artefakty rejestracji w rankingu przeżywalności.** Wykrywanie (methodology_stage1.md (4)) znalazło
    3 klastry, 248 firm (0,6% próby), wszystkie z szablonu 66.29. Bez nich ranking działów zmienia się istotnie
    tylko dla 73 (29. → 18. miejsce, +7,0 p.p. S(5)), 63 (+8,5 p.p.) i 66 (+4,0 p.p.). **Ranking główny
    zostaje bez wykluczeń** (kryteria są nasze, nie urzędowe); wersja oczyszczona to wariant wrażliwości.
    Metoda widzi tylko powtarzalne szablony ≥ 15 firm; pojedyncze „firmy na umowę” są niewykrywalne.
    Ulgi ZUS: brak efektu końca ulgi na start (mies. 6–7); w miesiącach 24–25 hazard rośnie ×1,44 w całej
    populacji (poniżej progu 1,5, ale p ≈ 10⁻²¹) i ×1,5–2,5 w działach 43, 96 (oraz 85 w mies. 30–31) —
    zgodne z końcem preferencyjnego ZUS, ale CEIDG nie mówi, kto z ulg korzystał.

## Zweryfikowane po pełnym pobraniu (snapshot 2026-12-07)

- Data końca: `dataZakonczenia` 15 432, tylko `dataWykreslenia` 2 957, brak obu 1 (z 18 390); 22 rekordy
  mają `dataZakonczenia` bez `dataWykreslenia`.
- Filtr TERC odrzuca 9 z 18 390 rekordów API (miasto „Szczecin”, ale TERC spoza gminy).
- Wykreśleni: PKD 2007 17 307 (94%), PKD 2025 1 083.
- Filtr raportu `Gmina == "Szczecin"` jest kompletny: 0 rekordów z `Miejscowosc = Szczecin` i inną gminą,
  0 rekordów Szczecina w raportach wielkopolskim i pomorskim (poza 1).
- 52 rekordy mają kod PKD niemapowalny na PKD 2025 (wypadają z analiz branżowych).

## Etap 2 — nasycenie rynku

19. **Tylko JDG.** Spółki (KRS) nie są liczone; w miastach z większą liczbą spółek w danej branży
    (np. IT w Poznaniu i Gdańsku) gęstość JDG nie oddaje całej podaży. Do uzupełnienia z REGON.
20. **JDG = podaż usług + forma zatrudnienia.** Kontrakty B2B (IT, medycyna, pielęgniarstwo) zawyżają
    gęstość tam, gdzie pracodawcy tak zatrudniają. Gęstość nie mówi o popycie ani o wielkości firm.
21. **Mianownik to ludność zameldowana/rezydująca wg GUS (2025),** nie klienci: nie uwzględnia
    dojeżdżających, turystów (Gdańsk), studentów ani siły nabywczej.
22. **Różne momenty.** Firmy: stan na 7.12.2026; ludność: 2025 (najnowszy rok w BDL na 8.12.2026).
23. **Mapowanie PKD na poziomie podklas.** Przy podziałach 1:n porównanie podklas bywa artefaktem; flagi
    przechodzą test odporności (PKD 2007 vs 2025 osobno), ale wartości gęstości podklas „nowych” w PKD 2025
    (np. 86.93.Z) należy czytać ostrożnie.
24. **Brak PKD głównego** — Gdańsk 4,7% żyjących firm, Szczecin 2,5%, Poznań 0,5%. Wliczone do „ogółem”,
    wypadają z branż; lekko zaniża gęstości branżowe Gdańska.
25. **Lokalne skupiska rejestracji** (np. 163 „portale internetowe” w Szczecinie z lat 2013–2015) potrafią
    wywindować mały dział — zawsze sprawdzamy rozkład roczników i kodów dodatkowych przed tezą.
