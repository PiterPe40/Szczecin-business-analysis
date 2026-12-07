# Źródła danych

## CEIDG — Hurtownia Danych, API v3

Zweryfikowane 2026-12-07 na podstawie oficjalnej *Dokumentacji dla integratorów API v3 Hurtowni
danych CEIDG i Biznes.gov.pl* v1.4 (27.11.2025) oraz specyfikacji OpenAPI
(`docs/reference/ceidg_api_v3_openapi.json`). Źródło dokumentacji:
<https://akademia.biznes.gov.pl/hurtownia-danych-instrukcje-i-dokumentacja/>
(archiwum `Dokumentacja_dla_integratorow_API_HD_v3.7z`).

| Element | Wartość |
|---|---|
| Produkcja | `https://dane.biznes.gov.pl/api/ceidg/v3` |
| Test | `https://test-dane.biznes.gov.pl/api/ceidg/v3` |
| Autoryzacja | `Authorization: Bearer <JWT>` |
| Limit | **1000 zapytań / 60 min** (HTTP 429 po przekroczeniu) |
| Wielkość liter | ma znaczenie w nazwach i wartościach parametrów (`gmina=Szczecin`) |
| Token | po rejestracji na dane.biznes.gov.pl (konto Biznes.gov.pl / Profil Zaufany), przychodzi mailem |

### Endpointy używane w etapie 1

**`GET /firmy`** — wyszukiwanie listy. Parametry (listowe powtarzamy: `status=A&status=B`):
`nip, regon, nip_sc, regon_sc, imie, nazwisko, nazwa, ulica, budynek, lokal, miasto, wojewodztwo,
powiat, gmina, kod, pkd, status, dataod, datado, page, limit`.

- `dataod`/`datado` filtrują po **dacie rozpoczęcia działalności**.
- `status`: `AKTYWNY, WYKRESLONY, ZAWIESZONY, OCZEKUJE_NA_ROZPOCZECIE_DZIALANOSCI, WYLACZNIE_W_FORMIE_SPOLKI`.
- Odpowiedź: `firmy[]` z polami `id, nazwa, adresDzialalnosci{…, terc, simc, ulic}, wlasciciel, dataRozpoczecia, status, link`,
  oraz `count` i `links{next, prev, self, first, last}`.
- **Lista nie zawiera PKD ani dat zakończenia** → potrzebny drugi krok.

**`GET /firma?ids=…&ids=…`** (lub `/firma/{id}`) — szczegóły. Kluczowe pola:
`rokPkd, pkdGlowny{kod,nazwa}, pkd[], dataRozpoczecia, dataZawieszenia, dataWznowienia,
dataZakonczenia, dataWykreslenia, status, numerStatusu, spolki[], adresyDzialalnosciDodatkowe[]`.

**`GET /raporty`**, **`GET /raport/{id}`** — gotowe raporty CSV (ZIP), np. „Zarejestrowane
działalności – województwo …”. Do sprawdzenia po uzyskaniu tokena, czy nie dają szybszej ścieżki
do agregatów.

**`GET /zmiana?dataod&datado`** — identyfikatory wpisów zmienionych w okresie (rekomendowany zakres
≤ 5 dni). Podstawa przyszłego feedu zdarzeń i przyrostowych snapshotów.

### Nie zweryfikowane (sprawdzić przy pierwszym uruchomieniu)

- Maksymalny `limit` strony i czy `page` liczy się od 0 czy od 1 (przykład w dokumentacji
  pokazuje `page=0` w linkach, a w tabeli `page=1`). Kod podąża za `links.next`, więc działa w obu wariantach.
- Ile `ids` przyjmuje jedno wywołanie `/firma` (domyślnie 25, parametr `--details-batch`).
- Czy `gmina=Szczecin` zwraca też wpisy z innych gmin o tej nazwie — dlatego dodatkowy filtr po `terc`.

### Budżet zapytań (szacunek)

Przy ~N rekordów w Szczecinie: lista ≈ N/50 zapytań, szczegóły ≈ N/25 zapytań.
Dla N = 150 000: ~9 000 zapytań ≈ **10 h** przy 900/h. Pobieranie jest wznawialne
(`--budget`, `state.json`, cache HTTP), więc można je rozłożyć na kilka uruchomień.

### Gdzie lądują dane

`data/raw/ceidg_szczecin_<YYYY-MM-DD>/`
- `http_cache/` — surowe odpowiedzi `/firmy` (JSON, klucz = hash zapytania)
- `list.jsonl` — rekordy z listy (mogą mieć duplikaty po wznowieniu — deduplikacja w transformacji)
- `details.jsonl` — rekordy szczegółowe
- `state.json` — postęp (zamknięte okna lat, brakujące id)
- `reports.json` — lista gotowych raportów

`data/` jest w `.gitignore` — dane zawierają dane osobowe przedsiębiorców.
