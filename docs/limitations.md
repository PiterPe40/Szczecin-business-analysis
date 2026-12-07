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

## Do zweryfikowania po pełnym pobraniu

- Ile rekordów ma `dataWykreslenia` bez `dataZakonczenia` i odwrotnie.
- Ile rekordów API odrzuca filtr TERC.
- Czy rozkład `rokPkd` wśród wykreślonych potwierdza, że to prawie wyłącznie PKD 2007.
