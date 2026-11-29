# ETAP 7 — RAPORT ZBIORCZY: Open Gate (wideo 3:2) na Sony A7R III, firmware 3.10

**Data:** 2026-11-29 · **Zakres:** analiza statyczna + komponentowa (emulacja Unicorn) ·
**Aparat:** ILCE-7RM3, firmware 3.10 — **nietknięty, firmware niemodyfikowany, pliki read-only.**

---

## WERDYKT

> **Open Gate — nagrywanie wideo w proporcji 3:2 (pełnoklatkowe, wyższe niż 16:9) — NIE JEST
> WYKONALNE na Sony A7R III z firmware 3.10 w dostępnym (niemodyfikowanym) oprogramowaniu.**

Blokada jest **architektoniczna i wielowarstwowa**, nie jest pojedynczym „przełącznikiem" ani
ograniczeniem geometrii/timingu. Matryca **fizycznie odczytuje pełne 3:2** (7952×5304 = 42 MP),
ale **wyłącznie w torze zdjęć**; tor wideo nie posiada reprezentacji aspektu 3:2 na żadnym
poziomie prowadzącym do enkodera.

Wynik **negatywny jest rozstrzygający** w zakresie analizy statyczno-komponentowej. Granice
(poniżej) są jawnie zadeklarowane.

---

## ŁAŃCUCH DOWODOWY (co dokładnie blokuje i gdzie)

| # | ogniwo toru | ustalenie | dowód | werdykt ogniwa |
|---|---|---|---|---|
| 1 | **matryca** | pełny odczyt 3:2 `7952×5304` (42 MP) istnieje | tablica aspektów `av-cam.bin` @`0x63e57db0`, kol. 3:2 | istnieje — ale… |
| 2 | **…tylko zdjęcia** | `SAspect` ∈ {normal, **3:2**, 16:9, 1:1} | `CnvStillAspect` @`0x8561bc` | 3:2 = ścieżka zdjęć |
| 3 | **bufor record** | brak limitu wysokości/aspektu (stride = H>>5 dla 5304) | emulacja `FUN_0070b00c` | **nie blokuje** |
| 4 | **typ aspektu wideo** | `VAspect` ∈ {4:3, 16:9, HYBRID, 15:9} — **bez 3:2** | `CnvVideoAspect` @`0x857a8c` | **BLOKADA** |
| 5 | **rozdzielczości wideo** | max `3840×2160` (4K 16:9); brak 4K 3:2 (3840×2560) | `GetPictureSize` @`0x860364` | **BLOKADA** |
| 6 | **przekaz do kodeka** | tylko `4:3→2`, `16:9→3`, reszta→`0` | `GetPictureAspectForCodecDrv` @`0x860290` | **BLOKADA** |
| 7 | **wejścia enkodera** | **jedyne** `EncOpen`/`EncStart`, aspekt tylko z (6) | dekodowanie wszystkich BL/BLX | **domknięte** |
| 8 | **ścieżka serwisowa** | komendy senser = diagnostyka; brak komendy encode | symbole `libsencore` | **brak trasy** |

**Istota:** ograniczenie jest **typowe** (brak wartości aspektu 3:2 dla wideo), nie geometryczne
ani timingowe. Nawet gdyby wymusić odczyt 3:2 (tryb serwisowy), jedyne wejścia enkodera i tak
pobierają aspekt z funkcji emitującej wyłącznie 4:3/16:9.

---

## METODA I DOWODY REPRODUKOWALNE

- **Reverse engineering statyczny:** rizin (dezasemblacja Thumb), ręczne dekodowanie struktur
  bajt po bicie, mapowanie ELF vaddr↔offset, dekodowanie wszystkich instrukcji `BL`/`BLX`.
- **Analiza dynamiczna komponentowa:** Unicorn Engine — wykonanie **realnych** funkcji firmware
  (`FUN_0071dc00`, `SetBaseRecBufInitParam`, `FUN_0070b00c`, `GetPictureAspectForCodecDrv`) na
  kontrolowanym wejściu, ze ścisłym wykrywaniem błędów (wartownik powrotu; każdy fault = błąd).
- **Weryfikatory reprodukcyjne (QC, [ETAP 6](ETAP6-KONTROLA-JAKOSCI.md)):**

  | etap | skrypt | asercje |
  |---|---|---|
  | 1 audyt | `verify_claims.py` | 20/20 |
  | 2 struktury | `verify_etap2.py` | 16/16 |
  | 3 aspekt | `verify_etap3.py` | 6/6 |
  | 4 bypass | `verify_etap4.py` | 5/5 |
  | 5 dynamika | `verify_etap5.py` | 3/3 |
  | harness | `unittest` | 10/10 testów |
  | **Σ** | | **50/50 asercji** |

  Statyczny odczyt i dynamiczne wykonanie choke pointa dają **ten sam** wynik (kody {0,2,3}).

Binaria (SHA-256): `av-cam.bin` `35e3ff3f…dd800`, `libmpr.so` `cc79c1c…6195a12`.

---

## HIPOTEZY — STATUS KOŃCOWY

| # | hipoteza | status |
|---|---|---|
| H1 | firmware zawiera konfigurację pełnego odczytu 3:2 | **POTWIERDZONE** (dla zdjęć) |
| H2 | konfiguracja 3:2 dostępna dla toru wideo | **ODRZUCONE** |
| H3 | istnieje programowy *filtr* blokujący 3:2 | **DOPRECYZOWANE**: nie filtr, lecz **brak reprezentacji** |
| H4 | enkoder przyjmie 3:2 | **ODRZUCONE na wejściu** (kodek nigdy nie dostaje 3:2) |
| H5 | ograniczenie = timing/pasmo | **NIEAKTYWNE** jako przyczyna (blokada jest wcześniej) |
| H6 | bezpieczna metoda serwisowa daje Open Gate wideo | **ODRZUCONE** (brak trasy senser→enkoder) |

---

## GRANICE (czego NIE udowodniono — uczciwie)

1. **Ukryte/nieudokumentowane komendy serwisowe** poza wykazem symboli dynamicznych — nie
   wykazano ich nieistnienia.
2. **Pełny łańcuch na żywym sprzęcie** (senser→sensor→enkoder) — poza zakresem; nie dotykamy aparatu.
3. **Fizyczne limity poziomu enkodera `vcd_firmware.bin`** dla hipotetycznego 3:2 — niezbadane
   (osobny blob); nieistotne dla werdyktu, bo 3:2 i tak nie dociera do enkodera.
4. **Semantyka `HYBRID`** — nierozwinięta, ale ograniczona (→ kod kodeka 0, nie 3:2).
5. **Inne wersje firmware** — analiza dotyczy wyłącznie 3.10.

Wniosek dotyczy wykonalności w **niemodyfikowanym** firmware. Dodanie obsługi 3:2 wymagałoby
**modyfikacji** firmware (nowa wartość `VAspect`, nowa rozdzielczość, gałąź w przekazie do
kodeka) — to poza zakresem i poza zasadą „nie modyfikuj aparatu".

---

## ARTEFAKTY

- Dokumenty: `research/a7r3/2026-11-29/ETAP{1..7}-*.md`, `VIDEO-PIPELINE-DECOMPILATION.md`,
  `GEOMETRY-PIPELINE.md`, `H1-H2-*.md`.
- Weryfikatory: `research/a7r3/scripts/verify_{claims,etap2,etap3,etap4,etap5}.py`.
- Harness emulacyjny: `virtual-camera-lab/unicorn_harness.py` + `tests/test_harness.py`.

**Podsumowanie jednozdaniowe:** A7R III (fw 3.10) czyta matrycę w pełnym 3:2 do zdjęć, ale jego
tor wideo nie ma — na żadnym poziomie od typu aspektu po wejście enkodera — reprezentacji 3:2,
więc **Open Gate wideo jest niewykonalny bez modyfikacji firmware**; wynik potwierdzony 50/50
reprodukowalnymi asercjami i wykonaniem realnego kodu.
