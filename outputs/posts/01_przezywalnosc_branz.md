<!--
Post 01 — stage 1, industry survival ranking.
Chart: outputs/charts/01_survival_5y_by_industry_2026-12-07_pl.png (PL post) / _en.png (EN-only repost)
Numbers: python -m src.analysis.run_stage1 --snapshot 2026-12-07
  stage1_survival_by_section (ALL row), stage1_survival_by_division, stage1_survival_by_section_susp_exit
Before publishing: replace [link] with the repo / methodology link (first comment).
-->

Ponad jedna trzecia jednoosobowych firm w Szczecinie nie dożywa 5 lat.
W gastronomii i handlu zamyka się prawie co druga.

Przeanalizowałem 43 275 jednoosobowych działalności gospodarczych założonych w Szczecinie w latach 2012–2025. Dane są publiczne, pochodzą z rejestru CEIDG. To pierwszy etap projektu, w którym na otwartych danych sprawdzam, jaki biznes opłaca się dziś otworzyć w Szczecinie.

Ile firm wciąż działa:
• po 1 roku — 91%
• po 3 latach — 75%
• po 5 latach — 64%

Średnia ukrywa jednak duży rozrzut. Po 5 latach działa:
• prawo i księgowość — 85%
• ochrona zdrowia — 83%
• IT i programowanie — 81%
• architektura i inżynieria — 79%

A na drugim końcu:
• gastronomia — 56%
• transport lądowy — 55%
• handel detaliczny — 54%
• usługi wspomagające finanse i ubezpieczenia — 42% (tu kryje się ciekawy wzorzec, napiszę o nim osobno)

Moja interpretacja: najdłużej żyją firmy oparte na kwalifikacjach. Uprawnienia i wiedza podnoszą próg wejścia, klient wraca, a koszty stałe są niskie. Najszybciej znikają firmy z branż o niskim progu wejścia i wysokich kosztach: lokal, towar, flota.

Trzy zastrzeżenia, bo dane z rejestru mają swoje granice:
1. „Przeżycie” oznacza, że firma wciąż jest w rejestrze. Zamknięcie nie zawsze jest porażką: czasem to przejście na etat, do spółki albo na emeryturę.
2. Firma zawieszona liczy się tu jako żywa. Gdyby zawieszenie traktować jak koniec, 5 lat przetrwałoby 53%, a nie 64%.
3. To tylko jednoosobowe działalności. Spółki z KRS dojdą w kolejnych etapach.

Metoda: estymator Kaplana–Meiera, branże według PKD 2025 (starsze kody przemapowałem oficjalnym kluczem GUS). Każda liczba z tego posta wychodzi z jednego skryptu. Kod i opis metody: [link]

W następnym poście: dlaczego firmy założone w latach 2014–2017 zamykały się szybciej niż te sprzed i po tym okresie.

#Szczecin #otwartedane #przedsiębiorczość #analizadanych

🇬🇧 English version below

More than a third of sole proprietorships in Szczecin, Poland, don't make it to year 5.
In restaurants and retail, almost half close.

I analysed 43,275 sole proprietorships started in Szczecin in 2012–2025, using the public CEIDG business registry.

Still operating after 1 / 3 / 5 years: 91% / 75% / 64%.

After 5 years, the most durable are legal & accounting (85%), health care (83%), IT (81%) and architecture & engineering (79%). At the bottom are food service (56%), land transport (55%), retail (54%) and finance & insurance auxiliaries (42%).

Qualification-based businesses last longest: licences and expertise keep competitors out, and fixed costs stay low. Low-barrier, high-cost industries churn fastest: premises, stock, vehicles.

This is stage 1 of a project that uses open data to answer one question: what business is worth starting in Szczecin today?

Caveats: closing isn't always failure; suspended businesses count as alive (counted as closed, 5-year survival is 53%); sole proprietorships only.

Method: Kaplan–Meier estimator, industries mapped to PKD 2025 with the official GUS key. Every number comes from one script: [link]

#Szczecin #opendata #entrepreneurship #dataanalytics
