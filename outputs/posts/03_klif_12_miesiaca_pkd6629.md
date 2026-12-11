<!--
Post 03 — stage 1, the month-12 cliff of PKD 66.29 (rewritten 2026-12-11; replaces the "insurance agents" draft).
Chart: outputs/charts/04_month12_cliff_by_pkd_2026-12-07_pl.png (PL post) / _en.png (EN-only repost)
Numbers: python -m src.analysis.run_stage1 --snapshot 2026-12-07
  stage1_km_steps_code_segments (values at 1 year on the chart),
  stage1_sens_code_segments_summary (n, S9m/S13m, drop 9->13 m, closures in months 11-13, S5, overlap 590),
  stage1_sens_pkd6629_cohort_drop (start years 2012-2025),
  stage1_sens_div63_pkd6629 (division 63: 40 firms, S5 41% -> 54% without them).
Details: docs/pkd_mapping.md, section "PKD 66.29 vs 66.22 vs 68.31".
Why the pattern exists is a hypothesis — CEIDG has no data on contracts. No individual firms or networks named.
-->

Co trzecia firma z kodem PKD 66.29, która się zamyka, robi to między 11. a 13. miesiącem działalności.
U agentów ubezpieczeniowych, pośredników nieruchomości i we wszystkich pozostałych branżach to 2–4%.

Przy analizie przeżywalności jednoosobowych firm w Szczecinie jedna grupa odstawała od reszty. To 974 działalności, które wśród kodów PKD mają 66.29, czyli „działalność wspomagającą ubezpieczenia i fundusze emerytalne”. Pierwsze skojarzenie: agenci ubezpieczeniowi. Sprawdziłem to i okazało się błędne.

Porównałem cztery grupy firm. Ile z nich działa po roku od założenia:
• agenci i brokerzy ubezpieczeniowi (PKD 66.22) — 86%
• pośrednicy w obrocie nieruchomościami (PKD 68.31) — 93%
• pozostałe firmy — 91%
• firmy z kodem 66.29 — 70%

Na wykresie widać, że do 9. miesiąca wszystkie krzywe idą razem. Potem krzywa 66.29 spada pionowo w dół. Agenci 66.22 zamykają się częściej niż przeciętna firma, ale stopniowo, bez żadnego skoku po roku. Pośrednicy nieruchomości wyglądają jak wszyscy.

Cały efekt robi węższa grupa: 384 firmy, które mają 66.29, ale nie mają kodu agenta ubezpieczeniowego 66.22. Między 9. a 13. miesiącem odsetek działających spada w niej z 95% do 36%. Pięć lat przetrwało 13%. Ich kody główne to najczęściej wsparcie usług finansowych, badanie rynku i usługi informacyjne, zwykle w tym samym zestawie pięciu kodów. Wygląda to na rejestracje według jednego wzoru.

To zjawisko ma też swoje lata. Firmy założone w 2012–2015 nie mają żadnego skoku po roku. Pojawia się w roczniku 2016, najmocniejszy jest w latach 2019–2022, słabnie w 2023–2024. W 2025 takich rejestracji prawie już nie ma.

Moja hipoteza: roczne programy współpracy, w których trzeba założyć działalność, żeby zacząć. CEIDG nie mówi nic o umowach, więc tego nie potwierdzę. Kształt krzywej jest jednak jednoznaczny: to cykl, a nie przypadkowe porażki.

Dwie lekcje dla analityków:
1. Nazwa kodu PKD to nie to samo, co ludzie faktycznie robią. Etykieta „agenci ubezpieczeniowi” była intuicyjna i błędna.
2. Jedna grupa może zepsuć wynik całej branży. 40 takich firm zarejestrowało się z kodem głównym „pozostałe usługi informacyjne”. Wystarczyło to, żeby ten dział spadł na ostatnie miejsce w rankingu przeżywalności: 41% zamiast 54% po pięciu latach.

Kod i metoda: [link]

#Szczecin #otwartedane #analizadanych #CEIDG

🇬🇧 English version below

One in three closures among Szczecin businesses registered under PKD 66.29 happens in months 11–13.
For insurance agents, real estate agents and all other businesses, the figure is 2–4%.

PKD 66.29 means "insurance & pension auxiliary activities", so my first guess was insurance agents. I was wrong. Still operating after 1 year: insurance agents & brokers (66.22) 86%, real estate agents (68.31) 93%, all others 91%, PKD 66.29 70%.

The drop comes from 384 businesses with 66.29 but without the insurance-agent code. Between months 9 and 13 the share still operating falls from 95% to 36%. Businesses started in 2012–2015 show no such drop. It appears in 2016, peaks in 2019–2022 and has nearly disappeared by 2025. That looks like a cycle, possibly one-year programmes that require registering a business. The registry can't confirm the reason.

The lesson: a PKD label is not what people actually do. 40 of these registrations alone pushed one industry to the bottom of the survival ranking.

Code and method: [link]

#Szczecin #opendata #dataanalysis
