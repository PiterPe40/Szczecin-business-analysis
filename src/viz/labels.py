"""PL/EN label dictionary for stage 1 charts.

* Division names: PL = short forms of the official PKD 2025 division names
  (docs/reference/pkd2025_divisions_pl.csv, parsed from the GUS PDF by src.transform.pkd_names);
  EN = src.transform.pkd.PKD2025_DIVISION_NAMES_EN without parenthetical qualifiers.
* Chart text: templates per chart and language. Placeholders are filled by `text()`.

Keep every short PL name <= 34 characters so it fits the bar-chart label column on a phone.
"""
from __future__ import annotations

import re

from src.transform.pkd import PKD2025_DIVISION_NAMES_EN

LANGS = ("pl", "en")

DIVISION_SHORT_PL: dict[str, str] = {
    "01": "Rolnictwo",
    "02": "Leśnictwo",
    "03": "Rybactwo",
    "05": "Wydobycie węgla",
    "06": "Wydobycie ropy i gazu",
    "07": "Górnictwo rud metali",
    "08": "Pozostałe górnictwo",
    "09": "Usługi dla górnictwa",
    "10": "Produkcja żywności",
    "11": "Produkcja napojów",
    "12": "Wyroby tytoniowe",
    "13": "Produkcja tekstyliów",
    "14": "Produkcja odzieży",
    "15": "Wyroby skórzane",
    "16": "Wyroby z drewna",
    "17": "Papier i wyroby z papieru",
    "18": "Poligrafia",
    "19": "Koks i rafinacja ropy",
    "20": "Chemikalia",
    "21": "Leki i farmaceutyki",
    "22": "Wyroby z gumy i tworzyw",
    "23": "Wyroby mineralne niemetaliczne",
    "24": "Produkcja metali",
    "25": "Wyroby metalowe",
    "26": "Komputery i elektronika",
    "27": "Urządzenia elektryczne",
    "28": "Produkcja maszyn",
    "29": "Pojazdy, przyczepy i naczepy",
    "30": "Pozostały sprzęt transportowy",
    "31": "Produkcja mebli",
    "32": "Pozostała produkcja",
    "33": "Naprawa i instalacja maszyn",
    "35": "Energia, gaz i ciepło",
    "36": "Dostawa wody",
    "37": "Ścieki",
    "38": "Odpady i odzysk",
    "39": "Rekultywacja",
    "41": "Budowa budynków",
    "42": "Inżynieria lądowa i wodna",
    "43": "Roboty budowlane specjalistyczne",
    "46": "Handel hurtowy",
    "47": "Handel detaliczny",
    "49": "Transport lądowy",
    "50": "Transport wodny",
    "51": "Transport lotniczy",
    "52": "Magazynowanie i logistyka",
    "53": "Poczta i kurierzy",
    "55": "Zakwaterowanie",
    "56": "Gastronomia",
    "58": "Działalność wydawnicza",
    "59": "Film, wideo i nagrania",
    "60": "Nadawanie i agencje informacyjne",
    "61": "Telekomunikacja",
    "62": "Programowanie i doradztwo IT",
    "63": "Hosting i usługi informacyjne",
    "64": "Usługi finansowe",
    "65": "Ubezpieczenia",
    "66": "Wsparcie finansów i ubezpieczeń",
    "68": "Nieruchomości",
    "69": "Prawo, księgowość i podatki",
    "70": "Doradztwo w zarządzaniu",
    "71": "Architektura i inżynieria",
    "72": "Badania i rozwój",
    "73": "Reklama i badanie rynku",
    "74": "Pozostałe usługi profesjonalne",
    "75": "Weterynaria",
    "77": "Wynajem i dzierżawa",
    "78": "Zatrudnienie i rekrutacja",
    "79": "Turystyka i rezerwacje",
    "80": "Ochrona i detektywi",
    "81": "Sprzątanie i tereny zielone",
    "82": "Obsługa biura i wsparcie firm",
    "84": "Administracja publiczna",
    "85": "Edukacja",
    "86": "Opieka zdrowotna",
    "87": "Pomoc społeczna z zakwaterowaniem",
    "88": "Pomoc społeczna bez zakwaterowania",
    "90": "Działalność twórcza i artystyczna",
    "91": "Kultura, biblioteki i muzea",
    "92": "Gry hazardowe",
    "93": "Sport, rozrywka i rekreacja",
    "94": "Organizacje członkowskie",
    "95": "Naprawa sprzętu i pojazdów",
    "96": "Usługi indywidualne",
    "97": "Gospodarstwa domowe – pracodawcy",
    "98": "Gosp. domowe – na własny użytek",
    "99": "Organizacje eksterytorialne",
}


def division_label(code: str, lang: str) -> str:
    """Short, reader-facing division name (no PKD number)."""
    if lang == "pl":
        return DIVISION_SHORT_PL.get(code, code)
    name = PKD2025_DIVISION_NAMES_EN.get(code, code)
    return re.sub(r"\s*\(.*?\)", "", name).strip()


def division_labels(codes, lang: str) -> dict[str, str]:
    return {c: division_label(c, lang) for c in codes}


def fmt_int(n: int, lang: str) -> str:
    """974 / 1,234 (en) / 1 234 (pl, non-breaking space)."""
    s = f"{int(n):,}"
    return s.replace(",", " ") if lang == "pl" else s


def fmt_date(iso: str, lang: str) -> str:
    """2026-12-07 (en, ISO) / 7.12.2026 (pl)."""
    if lang != "pl":
        return iso
    y, m, d = iso.split("-")
    return f"{int(d)}.{m}.{y}"


def fmt_pct(x: float) -> str:
    return f"{x:.0%}"


def years_word(n: int, lang: str, case: str = "after") -> str:
    """'year(s)' in English; in Polish the form depends on the phrase:
    case="after" → 'po 1 roku' / 'po 5 latach';  case="count" → '1 rok' / '3 lata' / '5 lat'."""
    if lang == "en":
        return "year" if n == 1 else "years"
    if case == "after":
        return "roku" if n == 1 else "latach"
    if n == 1:
        return "rok"
    return "lata" if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else "lat"


TEXT: dict[str, dict[str, str]] = {
    "source": {
        "en": ("Source: CEIDG (dane.biznes.gov.pl), sole proprietorships registered in Szczecin, snapshot {snapshot}. "
               "Kaplan–Meier estimate; a business counts as operating until it is closed in the registry "
               "(suspended = still registered). Industries: PKD 2025, older codes mapped with the official GUS key."),
        "pl": ("Źródło: CEIDG (dane.biznes.gov.pl), jednoosobowe działalności zarejestrowane w Szczecinie, stan na {snapshot}. "
               "Estymator Kaplana–Meiera; firma działa, dopóki nie zostanie zamknięta w rejestrze "
               "(zawieszona = nadal zarejestrowana). Branże: PKD 2025, starsze kody przemapowane oficjalnym kluczem GUS."),
    },
    "source_hazard": {
        "en": ("Source: CEIDG (dane.biznes.gov.pl), sole proprietorships registered in Szczecin, snapshot {snapshot}. "
               "Monthly closure risk = closures in a month of business / businesses operating at its start "
               "(actuarial life table; suspended = still registered)."),
        "pl": ("Źródło: CEIDG (dane.biznes.gov.pl), jednoosobowe działalności zarejestrowane w Szczecinie, stan na {snapshot}. "
               "Ryzyko w miesiącu = zamknięcia w danym miesiącu działalności / firmy działające na jego początku "
               "(tablica trwania; zawieszona = nadal zarejestrowana)."),
    },
    # chart 1 — ranking by industry
    "c1_title": {
        "en": "Accountants and doctors last. Shops, transport and restaurants churn.",
        "pl": "Księgowi i lekarze trwają. Sklepy, transport i gastronomia szybko znikają.",
    },
    "c1_subtitle": {
        "en": ("Share of Szczecin sole proprietorships still operating {h} {years_count} after start, "
               "15 largest industries, businesses started {y0}–{y1}"),
        "pl": ("Odsetek jednoosobowych firm w Szczecinie działających {h} {years_count} po założeniu, "
               "15 największych branż, firmy założone w latach {y0}–{y1}"),
    },
    "c1_xlabel": {"en": "Still operating after {h} {years}", "pl": "Działa po {h} {years}"},
    "c1_avg": {"en": "Szczecin average {v}", "pl": "Średnia miasta {v}"},
    "c1_note": {
        "en": "Finance & insurance auxiliaries are pulled down by businesses declaring PKD 66.29 (see the PKD 66.29 chart).",
        "pl": "Wynik branży „wsparcie finansów i ubezpieczeń” zaniżają firmy z kodem PKD 66.29 (patrz wykres PKD 66.29).",
    },
    # chart 2 — cohort trend
    "c2_title": {
        "en": "The 2014–2017 slump is over: {v} of new businesses now survive 3 years",
        "pl": "Dołek z lat 2014–2017 minął: {v} nowych firm przetrwa dziś 3 lata",
    },
    "c2_subtitle": {
        "en": "Share of Szczecin sole proprietorships still operating 1 and 3 years after start, by start year",
        "pl": "Odsetek jednoosobowych firm w Szczecinie działających 1 rok i 3 lata po założeniu, wg roku założenia",
    },
    "c2_series_1": {"en": "After 1 year", "pl": "Po 1 roku"},
    "c2_series_3": {"en": "After 3 years", "pl": "Po 3 latach"},
    "c2_xlabel": {"en": "Year the business started", "pl": "Rok założenia firmy"},
    "c2_source_extra": {
        "en": " Only start years fully observable for the horizon are shown.",
        "pl": " Pokazano tylko roczniki, które można obserwować przez cały okres.",
    },
    # chart 3 — PKD 66.29 vs all others
    "c3_title": {
        "en": "Half of PKD 66.29 businesses close within {m} years.",
        "pl": "Połowa firm z kodem PKD 66.29 zamyka się w ciągu {m} lat.",
    },
    "c3_subtitle": {
        "en": ("Szczecin sole proprietorships declaring PKD 66.29 (insurance & pension auxiliary activities, "
               "n = {n}) vs all others, started {y0}–{y1}"),
        "pl": ("Jednoosobowe firmy w Szczecinie z kodem PKD 66.29 (działalność wspomagająca ubezpieczenia "
               "i fundusze emerytalne, n = {n}) wobec pozostałych, założone w latach {y0}–{y1}"),
    },
    "c3_group": {"en": "PKD 66.29", "pl": "PKD 66.29"},
    "c3_others": {"en": "All other businesses", "pl": "Pozostałe firmy"},
    "c3_xlabel": {"en": "Years since the business started", "pl": "Lata od założenia firmy"},
    "c3_ylabel": {"en": "Still operating", "pl": "Nadal działa"},
    "c3_source_extra": {"en": " Shaded band: 95% confidence interval.", "pl": " Cieniowanie: 95% przedział ufności."},
    # chart 4 — month-12 cliff: PKD 66.29 vs 66.22 vs 68.31 vs the rest
    "c4_title": {
        "en": "Only PKD 66.29 businesses fall off a cliff at month 12: {d} close between months 9 and 13",
        "pl": "Tylko firmy z PKD 66.29 masowo znikają po 12 miesiącach: {d} zamyka się między 9. a 13. miesiącem",
    },
    "c4_subtitle": {
        "en": ("Kaplan–Meier survival, Szczecin sole proprietorships started {y0}–{y1}, by PKD code declared "
               "(main or additional). Groups overlap: {overlap} businesses declare both 66.29 and 66.22"),
        "pl": ("Krzywe Kaplana–Meiera, jednoosobowe firmy w Szczecinie założone w latach {y0}–{y1}, wg zadeklarowanego "
               "kodu PKD (głównego lub dodatkowego). Grupy się nakładają: {overlap} firm ma jednocześnie 66.29 i 66.22"),
    },
    "c4_6629": {"en": "PKD 66.29", "pl": "PKD 66.29"},
    "c4_6622": {"en": "PKD 66.22 insurance agents & brokers", "pl": "PKD 66.22 agenci i brokerzy ubezp."},
    "c4_6831": {"en": "PKD 68.31 real estate agents", "pl": "PKD 68.31 pośrednicy w nieruchomościach"},
    "c4_rest": {"en": "All other businesses", "pl": "Pozostałe firmy"},
    "c4_source_extra": {"en": " Step curves: exact KM estimate.", "pl": " Krzywe schodkowe: dokładny estymator KM."},
    # chart 6 — days to closure, PKD 66.29 template vs all other closed businesses
    "c6_title": {
        "en": "{n} businesses, one deadline: closed on the last day of month 12",
        "pl": "{n} firmy, jeden termin: zamknięcie z ostatnim dniem 12. miesiąca",
    },
    "c6_subtitle": {
        "en": ("Days from start to closure, 5-day bins ({lo}–{hi} days). Share of all closures in each group; "
               "each panel has its own scale. Szczecin sole proprietorships started {y0}–{y1}"),
        "pl": ("Dni od założenia do zamknięcia, przedziały 5-dniowe ({lo}–{hi} dni). Udział wszystkich zamknięć "
               "w danej grupie; każdy panel ma własną skalę. Jednoosobowe firmy w Szczecinie założone w latach {y0}–{y1}"),
    },
    "c6_panel_a": {"en": "(a) PKD 66.29 template: {n} businesses (3 code sets)",
                   "pl": "(a) Szablon PKD 66.29: {n} firmy (3 zestawy kodów)"},
    "c6_panel_b": {"en": "(b) All other closed businesses ({n})", "pl": "(b) Pozostałe zamknięte firmy ({n})"},
    "c6_vline": {"en": "365 days", "pl": "365 dni"},
    "c6_xlabel": {"en": "Days from start to closure", "pl": "Dni od założenia do zamknięcia"},
    "c6_ylabel": {"en": "Share of the group's closures", "pl": "Udział zamknięć w grupie"},
    "c6_source": {
        "en": ("Started on the 1st of a month: {a_lo}–{a_hi} in the three template code sets vs {b} of all other "
               "businesses. Template = code sets declaring PKD 66.29 with at least half of their closures in months 11–13 "
               "(66.29 + 73.20 + 74.90 with 63.99 / 66.19 / 82.19). Source: CEIDG (dane.biznes.gov.pl), sole "
               "proprietorships registered in Szczecin, snapshot {snapshot}; days = closure date − start date."),
        "pl": ("Start 1. dnia miesiąca: {a_lo}–{a_hi} w trzech zestawach szablonu vs {b} w pozostałych firmach. "
               "Szablon = zestawy kodów z PKD 66.29, w których co najmniej połowa zamknięć przypada na 11.–13. miesiąc "
               "(66.29 + 73.20 + 74.90 oraz 63.99 / 66.19 / 82.19). Źródło: CEIDG (dane.biznes.gov.pl), jednoosobowe "
               "działalności zarejestrowane w Szczecinie, stan na {snapshot}; dni = data zakończenia − data rozpoczęcia."),
    },
    # chart 5 — closure risk by month in business (end of preferential ZUS)
    "c5_title": {
        "en": "After 2 years in business, the risk of closing jumps by {r}",
        "pl": "Po 2 latach działalności ryzyko zamknięcia firmy skacze o {r}",
    },
    "c5_subtitle": {
        "en": ("Share of Szczecin sole proprietorships still operating at the start of a month that close "
               "during that month, by month in business; businesses started {y0}–{y1}"),
        "pl": ("Odsetek działających jednoosobowych firm w Szczecinie, które zamykają się w danym miesiącu "
               "działalności; firmy założone w latach {y0}–{y1}"),
    },
    "c5_all": {"en": "All businesses", "pl": "Wszystkie firmy"},
    "c5_div": {"en": "{name}", "pl": "{name}"},
    "c5_band_zus": {"en": "Preferential social security ends (24 months)",
                    "pl": "Koniec preferencyjnego ZUS (24 mies.)"},
    "c5_band_start": {"en": "Start-up relief ends (6 months)", "pl": "Koniec ulgi na start (6 mies.)"},
    "c5_xlabel": {"en": "Month in business", "pl": "Miesiąc działalności"},
    "c5_ylabel": {"en": "Businesses closing that month", "pl": "Firmy zamykane w danym miesiącu"},
    "c5_source_extra": {
        "en": (" Month 1 omitted (same-day closures and corrections). Excludes {n} registrations from one PKD 66.29 "
               "template with a fixed 12-month term. Which businesses used the relief is not in the registry."),
        "pl": (" Pominięto 1. miesiąc (zamknięcia w dniu rejestracji i korekty). Bez {n} rejestracji z jednego "
               "szablonu PKD 66.29 o stałym 12-miesięcznym okresie. Rejestr nie mówi, kto korzystał z ulg."),
    },
}


def text(key: str, lang: str, **kw) -> str:
    if lang not in LANGS:
        raise ValueError(f"unknown language {lang!r}; expected one of {LANGS}")
    return TEXT[key][lang].format(**kw)
