# Źródła danych

## CEIDG — Hurtownia Danych, API v3

Źródło dokumentacji: *Dokumentacja dla integratorów API v3 Hurtowni danych CEIDG i Biznes.gov.pl*
v1.4 (27.11.2025) + specyfikacja OpenAPI (`docs/reference/ceidg_api_v3_openapi.json`), pobrane z
<https://akademia.biznes.gov.pl/hurtownia-danych-instrukcje-i-dokumentacja/>.
Zachowanie API **zweryfikowane próbnymi zapytaniami 2026-12-07** (✅ = sprawdzone na żywo).

| Element | Wartość |
|---|---|
| Produkcja | `https://dane.biznes.gov.pl/api/ceidg/v3` |
| Autoryzacja | `Authorization: Bearer <JWT>` ✅ |
| Limit | 1000 zapytań / 60 min (HTTP 429). Kod trzyma 900/h. |
| Wielkość liter | ma znaczenie w nazwach i wartościach parametrów (`miasto=Szczecin`) |
| Token | rejestracja na dane.biznes.gov.pl (Profil Zaufany), przychodzi mailem. Zawiera dane osobowe (PESEL) — tylko w `.env`. |

### `GET /firmy` — lista

- Parametry listowe powtarzane: `status=A&status=B`. Filtry: `miasto, gmina, powiat, wojewodztwo, kod, ulica, pkd, status, nip, regon, nazwa, …`
- `dataod`/`datado` = zakres **daty rozpoczęcia** działalności.
- `limit` **maks. 25** ✅ (większy → `400 NIEPOPRAWNY_ROZMIAR_STRONY`).
- `page` **liczone od 0** ✅; `links.next/last` podają kolejne strony.
- Odpowiedź: `id, nazwa, adresDzialalnosci{…, terc, simc, ulic}, wlasciciel, dataRozpoczecia, status, link` + `count`. **Brak PKD i dat zakończenia.**

Liczby dla Szczecina (2026-12-07) ✅:

| filtr | rekordy |
|---|---|
| `gmina=Szczecin`, wszystkie statusy | 88 907 |
| `miasto=Szczecin`, wszystkie statusy | 90 610 |
| w tym (gmina) AKTYWNY / WYKRESLONY / ZAWIESZONY / WYŁĄCZNIE_W_FORMIE_SPÓŁKI / OCZEKUJE | 31 019 / 47 387 / 9 181 / 1 286 / 34 |

### `GET /firma?ids=…` — szczegóły

- **Maks. 5 `ids` na wywołanie** ✅ (6+ → `400 NIEPOPRAWNA_ILOSC_IDENTYFIKATOROW`).
- Pola: `rokPkd, pkdGlowny{kod,nazwa}, pkd[], dataZakonczenia, dataWykreslenia, dataZawieszenia, dataWznowienia, status, …`
- U wykreślonych zwykle `dataZakonczenia` < `dataWykreslenia` (wykreślenie bywa dni–lata później) → jako koniec firmy bierzemy `dataZakonczenia`.

### `GET /raporty`, `GET /raport/{id}` — gotowe raporty ✅

Codzienne raporty CSV/XML (ZIP) per województwo: „Zarejestrowane działalności – województwo X”
i „Złożone wnioski – …”. **„Zarejestrowane działalności” = pełny zrzut firm ŻYJĄCYCH**
(Aktywny / Zawieszony / Wyłącznie w formie spółki cywilnej) z PKD, `RokPKD`, datami
rozpoczęcia/zawieszenia/wznowienia i adresem. Nie zawiera firm wykreślonych ani TERC.

Kolumny: `Lp.;Nip;Regon;NazwaPodmiotu;Nazwisko;Imie;Telefon;Email;AdresWWW;KodPocztowy;Powiat;Gmina;Miejscowosc;Ulica;NrBudynku;NrLokalu;GlownyKodPkd;PozostaleKodyPkd;RokPKD;StatusDzialalnosci;DataRozpoczeciaDzialalnosci;DataZakonczeniaDzialalnosci;DataZawieszeniaDzialalnosci;DataWznowieniaDzialalnosci`
(`PozostaleKodyPkd` rozdzielone `$##$`). Zachodniopomorskie: 137 863 wiersze, w tym Szczecin 41 460.

### `GET /zmiana?dataod&datado`

Identyfikatory wpisów zmienionych w okresie (rekomendowany zakres ≤ 5 dni) — podstawa przyszłych
przyrostowych snapshotów i feedu zdarzeń.

### Strategia pobierania (hybrydowa)

| co | skąd | koszt |
|---|---|---|
| firmy żyjące (wszystkie lata startu) | raport CSV województwa | 1 zapytanie |
| firmy wykreślone, start ≥ 2012 | `/firmy?status=WYKRESLONY&miasto=Szczecin` w oknach rocznych + `/firma` po 5 | ~1,1 tys. + ~5,5 tys. zapytań ≈ 7–8 h |

Pobierane od razu także raporty wielkopolskie i pomorskie (Poznań, Gdańsk — etap 2).

### Gdzie lądują dane

`data/raw/ceidg_szczecin_<YYYY-MM-DD>/`
- `reports/zarejestrowane_<woj>_<YYYYMMDD>.zip` + `raporty_index.json`
- `http_cache/` — surowe odpowiedzi `/firmy`
- `list.jsonl`, `details.jsonl` — firmy wykreślone (lista / szczegóły)
- `state.json` — postęp (zamknięte lata, brakujące id)

Log pobierania: `data/logs/`. Cały `data/` jest w `.gitignore` (dane osobowe przedsiębiorców).

## GUS — klasyfikacja PKD

| plik | źródło | użycie |
|---|---|---|
| `klucze_powiazan_pkd_2007_pkd_2025.pdf` | <https://bip.stat.gov.pl/dzialalnosc-statystyki-publicznej/rejestr-regon/pkd-2025/> | klucz PKD 2007 → 2025 (parser: `src/transform/pkd_key.py`, wynik: `docs/reference/pkd_2007_to_2025_key.csv`) |
| `KlasyfikacjaPKD2025.pdf` | <https://klasyfikacje.stat.gov.pl/static/pkd_25/pdf/KlasyfikacjaPKD2025.pdf> | przypisanie działów do sekcji PKD 2025 |

Kopie w `data/raw/gus_pkd_keys_2026-12-07/`.

## GUS — Bank Danych Lokalnych (BDL), API v1

Zweryfikowane 2026-12-08 na żywym API i w Swaggerze (`https://bdl.stat.gov.pl/api/v1/swagger/doc/swagger.json`),
opis limitów: `https://api.stat.gov.pl/Home/BdlApi`.

- Baza: `https://bdl.stat.gov.pl/api/v1`, odpowiedzi JSON (`format=json`). Klucz opcjonalny w nagłówku
  `X-ClientId` (`GUS_BDL_API_KEY` w `.env`); bez klucza działa.
- Limity (anonimowy / zarejestrowany): 5 / 10 na s, 100 / 500 na 15 min, 1 000 / 5 000 na 12 h.
  Klient trzyma 300/h bez klucza (1 zapytanie co 12 s).
- `GET /units/search?name=…&level=6` → id jednostek (poziom 6 = gmina). Użyte:
  Szczecin `023216562011`, Poznań `023016264011`, Gdańsk `042214361011` (wszystkie: rodzaj 1 = gmina miejska).
- `GET /data/by-unit/{unit-id}?var-id=…&year=…` → `results[].values[] = {year, val, attrId}`.
- Ludność: zmienna **72305** — temat P2137 „Ludność wg grup wieku i płci”, wiek ogółem, płeć ogółem, osoby.
  Najnowszy rok w API (2026-12-08): **2025**. Szczecin 383 786, Poznań 534 239, Gdańsk 489 328.
- Pobranie: `python -m src.ingest.bdl --snapshot 2026-12-08` → `data/raw/bdl_2026-12-08/` (surowe JSON),
  `data/interim/bdl_population_2026-12-08.parquet`.

## CEIDG — raporty dla Poznania i Gdańska (etap 2)

- Te same dzienne raporty „Zarejestrowane działalności” co w etapie 1 (wielkopolskie, pomorskie; plik z 2026-12-07).
- Filtr obszaru: kolumna **`Powiat`** (= nazwa miasta na prawach powiatu). W Poznaniu kolumna `Gmina` zawiera
  też dawne delegatury („Poznań-Stare Miasto”, „-Grunwald”, „-Nowe Miasto”, „-Jeżyce”, „-Wilda”: 3 344 firmy),
  które filtr po gminie by zgubił. Dla Szczecina i Gdańska `Powiat` i `Gmina` dają ten sam wynik.
- Firmy żyjące: Szczecin 41 459, Poznań 61 170, Gdańsk 51 053.
