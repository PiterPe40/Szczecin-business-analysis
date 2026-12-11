<!--
Post 04 — stage 1, closure risk jumps at month 24 (end of preferential ZUS).
Chart: outputs/charts/05_closure_risk_by_month_2026-12-07_pl.png (PL post) / _en.png (EN-only repost)
Numbers: python -m src.analysis.run_stage1 --snapshot 2026-12-07
  stage1_anomaly_window_jumps (ALL / 96 / 43 / 85: closures vs expected from neighbouring months, 6-7 / 24-25 / 30-31),
  stage1_anomaly_population_hazard (sample = without_artefacts: monthly risk before / at / after month 24),
  stage1_anomaly_division_hazard (96, 43, 85), stage1_anomaly_clusters (248 excluded registrations).
Method and pre-registered criteria: docs/methodology_stage1.md (4).
  stage1_anomaly_jump_subclasses (hairdressing: 48 of 70 closures in division 96 at months 24-25 are 96.21.Z).
CEIDG does not say who used the reliefs: the ZUS link is an interpretation, stated as such.
-->

W 24. i 25. miesiącu działalności zamyka się o 44% więcej szczecińskich firm, niż wynikałoby z miesięcy obok.
To dokładnie moment, w którym kończy się preferencyjny ZUS.

Policzyłem, jaka część działających jednoosobowych firm zamyka się w każdym miesiącu swojego istnienia. Wzięte są wszystkie firmy założone w Szczecinie w latach 2012–2025, poza 248 rejestracjami z szablonu opisanego w poprzednim poście.

Przez pierwsze dwa lata linia jest prawie płaska: co miesiąc zamyka się ok. 0,64% działających firm. W 24. i 25. miesiącu ten odsetek wzrasta do 1,05–1,13%. Potem trochę spada, ale już nie wraca do poprzedniego poziomu. Po drugim roku firmy zamykają się średnio w tempie 0,79% miesięcznie, czyli o jedną czwartą częściej niż wcześniej.

Dla porównania: po 6 miesiącach kończy się ulga na start, czyli zwolnienie ze składek społecznych. Tam nie widać nic, w 6.–7. miesiącu zamknięć jest tyle co zwykle. Po 36 miesiącach również nie ma skoku, więc to nie jest efekt okrągłej rocznicy.

Najmocniej widać to w trzech branżach:
• usługi indywidualne, głównie fryzjerstwo — w 24.–25. miesiącu zamyka się 70 firm zamiast ok. 28, czyli 2,5 raza więcej,
• specjalistyczne roboty budowlane, np. wykończenia i instalacje — 105 zamknięć zamiast ok. 68, a ryzyko zostaje podwyższone na kolejne miesiące,
• edukacja — skok przychodzi później, w 30.–31. miesiącu. To 6 miesięcy ulgi na start plus 24 miesiące preferencyjnego ZUS, jeśli ktoś korzystał z obu ulg po kolei.

Zastrzeżenie: rejestr CEIDG nie mówi, kto korzystał z ulg, a kto nie. Związek z ZUS to moja interpretacja, ale zgadza się w czasie co do miesiąca. W danych są też firmy, które nigdy z ulg nie korzystały, więc realny efekt wśród korzystających jest prawdopodobnie większy.

Wniosek dla zakładających firmę: biznesplan, który spina się tylko na obniżonych składkach, ma termin ważności. Policz go od razu z pełnym ZUS-em. Miesiąc 25. przychodzi szybciej, niż się wydaje.

Kod i metoda: [link]

#Szczecin #otwartedane #ZUS #przedsiębiorczość #analizadanych

🇬🇧 English version below

In months 24–25 of their life, 44% more Szczecin sole proprietorships close than the neighbouring months would predict.
That is exactly when Poland's preferential social-security contributions for new businesses end.

For the first two years, about 0.64% of operating businesses close each month. In months 24–25 that rises to 1.05–1.13%, and it never fully returns: from year three, 0.79% close each month, about a quarter more than before. The 6-month start-up relief shows no such effect, and there is no jump at month 36, so this is not just an anniversary.

The jump is strongest in personal services, mostly hairdressing (2.5× the expected closures), and in specialised construction. Education jumps at months 30–31, which is 6 months of start-up relief plus 24 months of preferential contributions.

The registry doesn't show who used the reliefs, so the link is an interpretation. The practical lesson: if a business plan only works with reduced contributions, it has an expiry date.

Code and method: [link]

#Szczecin #opendata #entrepreneurship
