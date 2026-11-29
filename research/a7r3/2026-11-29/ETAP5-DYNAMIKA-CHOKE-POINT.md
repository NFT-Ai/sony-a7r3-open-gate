# ETAP 5 — analiza dynamiczna: choke point aspektu i ścieżka serwisowa — 2026-11-29

Cel: domknąć jedyną nieobaloną furtkę z [ETAP4](ETAP4-BYPASS-ENKODER.md) — ścieżkę
serwisową/senser — i **dynamicznie** (wykonując realny kod firmware) potwierdzić, że punkt
zwężenia aspektu wideo jest jedynym źródłem aspektu dla enkodera, więc żadna ścieżka
(normalna ani serwisowa) nie wytworzy strumienia 3:2.

Odtwarzalne: [`scripts/verify_etap5.py`](../scripts/verify_etap5.py) (**3/3 PASS** z Unicorn,
2/2 statycznie) + harness `virtual-camera-lab/unicorn_harness.py` Test 5 (**10/10** testów).
Aparat nietknięty; firmware niemodyfikowany; wykonywano wyłącznie wycięte funkcje w emulatorze.

---

## 1. Choke point jest JEDYNYM źródłem aspektu dla enkodera — POTWIERDZONE (analiza wywołań)

Zdekodowałem każdą instrukcję Thumb `BL`/`BLX` w segmencie wykonywalnym `libmpr.so` i znalazłem
wszystkich wywołujących `GetPictureAspectForCodecDrv` (@`0x860290`):

```
GetPictureAspectForCodecDrv: 2 wywołujących -> 0x860810, 0x860a02
  0x860810 ∈ MprLibCore::EncOpen(MprIf::EncOpenParam*)   @0x860768
  0x860a02 ∈ MprLibCore::EncStart(MprIf::EncStartParam*) @0x8609a8
```

**Dokładnie dwa** miejsca wołają tę funkcję — i oba to **punkty wejścia enkodera**
(`EncOpen`, `EncStart`). Te same dwie funkcje pobierają też wymiary (`GetPictureSize`) i typ
skanu (`GetPictureTypeForCodecDrv`). Czyli **każde otwarcie/uruchomienie enkodera pobiera
aspekt obrazu wyłącznie z tej jednej funkcji** — która (ETAP 3) emituje tylko 4:3 i 16:9.
Nie istnieje drugie źródło aspektu dla sterownika kodeka.

---

## 2. Dynamiczne wykonanie choke pointa — POTWIERDZONE (realny kod w Unicorn)

Uruchomiłem **realny** `GetPictureAspectForCodecDrv` z `libmpr.so` w Unicorn dla każdej
wartości `VAspect` (w tym wstrzykniętych spoza enuma), czytając bajt zapisany do `*out`:

| VAspect | nazwa | kod aspektu do kodeka |
|---|---|---|
| 0 | 4:3 | **2** |
| 1 | 16:9 | **3** |
| 2 | HYBRID | 0 |
| 3 | 15:9 | 0 |
| 7 | (wstrzyk.) | 0 |
| 100 | (wstrzyk.) | 0 |
| 255 | INVALID | 0 |

Zbiór kodów aspektu zaobserwowanych dla `VAspect 0..7`: **{0, 2, 3}** — i nic więcej.
**Nie istnieje czwarty kod odpowiadający 3:2.** Nawet wstrzyknięcie dowolnej wartości
(symulacja hipotetycznego manipulowania enumem) daje 0, nie 3:2. To jest dynamiczny dowód
wykonawczy, nie tylko odczyt bajtów.

> Uwaga metodologiczna: to wykonanie realnego kodu firmware na kontrolowanym wejściu, nie
> podstawienie syntetycznych wartości. Funkcja jest liściem (brak wywołań zewnętrznych),
> więc emulacja jest kompletna i wierna.

---

## 3. Ścieżka serwisowa/senser nie ma trasy do enkodera — POTWIERDZONE (zakres komend)

Protokół serwisowy (`libsencore`, `SenserPacket`) obejmuje wyłącznie komendy diagnostyczno-
regulacyjne: `AdjustControlFunc`, `MiconAccessFunc`, `ProductInfoFunc`, `FirmwareUpdateFunc`,
`TestMode`, `SonarFunc`, `MemoryDump`, `FileControl`, `LoadSenserMode`/`StoreSenserMode`/
`SetSenserModeNormal` (tryb komunikacji USB/normal, nie wybór trybu odczytu do nagrywania).
**Żadna komenda senser nie otwiera ani nie uruchamia enkodera wideo.** Nagrywanie wideo
przechodzi zawsze przez `MprLibCore::EncOpen`/`EncStart` (§1). Zatem nawet gdyby tryb serwisowy
przeprogramował rejestry sensora na odczyt 3:2 (akcesory z [ETAP2 §3](ETAP2-STRUKTURY-GEOMETRII.md)),
**nie powstanie z tego plik wideo 3:2** — bo enkoder i tak jest otwierany z aspektem 4:3/16:9.

**Doprecyzowanie granic:** nie udowodniłem *nieistnienia* ukrytej, nieudokumentowanej komendy
poza wykazem symboli, ani nie uruchomiłem pełnego łańcucha senser→sensor na żywym sprzęcie
(wymaga aparatu — poza zakresem). Teza jest mocna strukturalnie (jedyne wejścia enkodera są
zidentyfikowane i zweryfikowane), ale pozostaje ograniczona do analizy statycznej+komponentowej.

---

## 4. Synteza — łańcuch dowodowy Open Gate (ETAP 2–5)

| ogniwo | ustalenie | status |
|---|---|---|
| matryca | czyta pełne 3:2 7952×5304 (42 MP) — **dla zdjęć** | istnieje (ETAP 2/3) |
| bufor record | brak limitu wysokości/aspektu | nie blokuje (ETAP 2) |
| typ aspektu wideo | `VAspect` ∈ {4:3,16:9,HYBRID,15:9} — **bez 3:2** | **blokada** (ETAP 3) |
| rozdzielczości wideo | max 4K 16:9; brak 4K 3:2 (3840×2560) | **blokada** (ETAP 4) |
| przekaz do kodeka | tylko 4:3→2, 16:9→3, reszta→0 | **blokada** (ETAP 3) |
| wejścia enkodera | **jedyne** `EncOpen`/`EncStart`, aspekt tylko z choke | **domknięte** (ETAP 5) |
| ścieżka serwisowa | brak komendy encode; nie omija choke | **brak trasy** (ETAP 5) |

---

## 5. Wnioski ETAP 5

**POTWIERDZONE:**
- `GetPictureAspectForCodecDrv` jest **jedynym** źródłem aspektu dla enkodera; woła je tylko
  `EncOpen` i `EncStart` (2 wywołujących, zweryfikowane dekodowaniem wszystkich BL/BLX).
- Dynamiczne wykonanie realnej funkcji: kody aspektu do kodeka ⊆ {0,2,3}; **nigdy 3:2**.
- Ścieżka serwisowa/senser nie ma komendy uruchamiającej enkoder — nie stanowi obejścia.

**Status hipotez (końcowy dla toru statycznego/komponentowego):**
- **H2, H3, H4: ODRZUCONE** — potwierdzone na wszystkich osiach i domknięte na wejściach enkodera.
- **H6 (bezpieczna metoda serwisowa dająca Open Gate wideo): ODRZUCONE** w zakresie wykazu
  komend senser — brak trasy do enkodera.

**NIEZWERYFIKOWANE (granice uczciwości):**
- Ukryte/nieudokumentowane komendy serwisowe poza tablicą symboli.
- Pełny łańcuch na żywym sprzęcie (poza zakresem — nie dotykamy aparatu).
- Semantyka `HYBRID` (ograniczona: → kod 0).

## Reprodukcja
```bash
pip install unicorn capstone
python3 research/a7r3/scripts/verify_etap5.py --libmpr <...>/libmpr.so   # 3/3 (lub 2/2 bez unicorn)
python3 -m unittest discover -s virtual-camera-lab/tests                 # 10/10 (skip bez libmpr)
```

**Wniosek:** Open Gate (nagrywanie wideo 3:2) na A7R III, firmware 3.10, **nie jest wykonalny**
w dostępnym firmware. Blokada jest architektoniczna i wielowarstwowa: wideo nie ma typu
aspektu 3:2, nie ma rozdzielczości 3:2 i jedyne wejścia enkodera pobierają aspekt wyłącznie z
funkcji emitującej 4:3/16:9. Matryca czyta 3:2 pełnoklatkowo, ale tylko dla zdjęć. Ścieżka
serwisowa nie daje trasy do enkodera. **Wynik negatywny — rozstrzygający w zakresie analizy
statyczno-komponentowej. Czekam na decyzję (ETAP 6: kontrola jakości / ETAP 7: raport zbiorczy).**
