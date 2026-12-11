<!--
Post 03 — stage 1, insurance-agent registrations (secondary PKD 66.29).
Chart: outputs/charts/03_pkd6629_km_2026-12-07_pl.png (PL post) / _en.png (EN-only repost)
Numbers: python -m src.analysis.run_stage1 --snapshot 2026-12-07
  stage1_sens_all_pkd6629 (n, S1/S3/S5, median), stage1_sens_code_segments_summary (9 vs 13 months),
  stage1_sens_pkd6629_closure_timing (months 11-13 share), stage1_sens_div63_pkd6629 (division 63).
TODO (2026-12-11): "insurance agents" framing contradicted — the cliff is in 66.29 WITHOUT 66.22
  (see docs/pkd_mapping.md); text below needs a rewrite before publishing.
"Contract" explanation is a hypothesis — CEIDG has no data on contracts. No individual firms or networks named.
-->

37% zamknięć firm agentów ubezpieczeniowych w Szczecinie przypada na 11.–13. miesiąc ich istnienia.
W pozostałych branżach w tym samym okienku zamyka się 3% firm.

Przy analizie przeżywalności jednoosobowych firm w Szczecinie jedna grupa wyraźnie odstawała od reszty. To 974 działalności, które wśród swoich kodów PKD mają 66.29: działalność wspomagającą ubezpieczenia i fundusze emerytalne. W praktyce to głównie agenci i współpracownicy sieci sprzedaży.

Ile z nich wciąż działa (w nawiasie pozostałe firmy):
• po 1 roku — 70% (91%)
• po 3 latach — 49% (76%)
• po 5 latach — 40% (64%)

Najciekawszy jest kształt krzywej na wykresie. Do 9. miesiąca agenci przeżywają tak samo jak wszyscy, w obu grupach działa ok. 92% firm. Potem w ciągu jednego kwartału odsetek spada do 70%. Wśród agentów, którzy się zamknęli, połowa zrobiła to przed 13. miesiącem. Typowa zamknięta firma agenta żyła ok. 13 miesięcy, a zamknięta firma spoza tej grupy — ok. 32.

To nie wygląda na przypadkowe porażki, tylko na cykl. Moja hipoteza: roczne umowy współpracy albo programy, w których trzeba założyć działalność, żeby zacząć sprzedawać. CEIDG nie mówi nic o umowach, więc tego nie potwierdzę. Wzorzec jest jednak bardzo wyraźny.

Druga lekcja jest dla analityków: kod PKD główny nie zawsze mówi, czym firma się naprawdę zajmuje. 40 agentów zarejestrowało się z głównym kodem „pozostałe usługi informacyjne”. Z tej grupy 5 lat przetrwało 2,5%, i to wystarczyło, żeby cały dział usług informacyjnych wypadł na ostatnie miejsce w pełnym rankingu działów. Bez nich jego wynik wynosi 54% zamiast 41%. Zanim uznasz branżę za „ryzykowną”, sprawdź, kto się w niej naprawdę rejestruje.

Jeśli ktoś proponuje Ci założenie działalności, żeby dołączyć do sieci sprzedaży, warto znać tę statystykę: połowa takich firm w Szczecinie nie dotrwała do trzecich urodzin.

Kod i metoda: [link]

#Szczecin #otwartedane #ubezpieczenia #analizadanych

🇬🇧 English version below

37% of closures among insurance-agent businesses in Szczecin happen in months 11–13 after start.
For all other businesses, the figure is 3%.

974 sole proprietorships list PKD 66.29, insurance & pension auxiliary activities, mostly agents in sales networks. Still operating after 1 / 3 / 5 years: 70% / 49% / 40%, compared with 91% / 76% / 64% for everyone else.

Up to month 9 the two curves are the same, at about 92%. Then, within a single quarter, agents drop to 70%. That looks like a cycle, possibly 12-month contracts, rather than random failure. The registry can't confirm the reason. Half of the agents who closed did so before month 13.

If you're asked to register a business to join a sales network, it's worth knowing that half of these businesses in Szczecin didn't reach their third birthday.

A lesson for analysts: 40 agents registered under "other information services", and they alone pushed that whole industry to the bottom of the full ranking. Check who actually registers in an industry before you call it risky.

Method and code: [link]

#Szczecin #opendata #insurance #dataanalytics
