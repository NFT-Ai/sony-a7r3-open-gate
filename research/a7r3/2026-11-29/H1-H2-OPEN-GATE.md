# A7R III — H1/H2 pogłębione + weryfikacja emulacyjna — 2026-11-29

Kontynuacja [OPEN-GATE-CONSTRAINTS.md](OPEN-GATE-CONSTRAINTS.md) (hipotezy H1–H4) oraz
[VIDEO-PIPELINE-DECOMPILATION.md](VIDEO-PIPELINE-DECOMPILATION.md). Dwa tory wykonane razem:
pogłębienie H1 (filtr trybów) i H2 (timing/fps), plus **pierwszy działający emulator komponentowy**
(`virtual-camera-lab/unicorn_harness.py`) uruchamiający **realny kod `libmpr.so`**.

Tagi: **POTWIERDZONE** (kod/dane/wykonanie), **PRAWDOPODOBNE**, **NIEZWERYFIKOWANE**.
Adresy ELF = offsety plikowe (LOAD0 ma `p_vaddr == p_offset == 0`). **Ghidra = ELF + 0x10000.**
Aparat nietknięty; `nflasha` niezmieniony; uruchamiano wyłącznie wycięte funkcje w emulatorze.

## Pliki i sumy (jak w VIDEO-PIPELINE-DECOMPILATION.md)
`libmpr.so` SHA-256 `cc79c1cffb01b73fc206f2f4da7f6ae6ec5dfe322844fed6d67664fbe6195a12`;
`av-cam.bin` (record-03) 18 268 416 B. Binaria **nie** są w Git (`.gitignore`).

---

## H1 — Ekspozycja/filtrowanie trybów: tablica trybów w `av-cam.bin`

### Co potwierdzono (dane binarne)
Tablica wierszy 24-bajtowych `[marker, w_canvas, h_canvas, w_pad, h_pad, flag]` **zaczyna się
wcześniej niż wcześniej sądziliśmy** (ok. `0x80d0f8`, nie `0x80d140`) i ciągnie się do ~`0x80d2f0`.
Zawiera 3 grupy (markery `0x50b3f`, `0x299`, `0x240b2e`). Pełne, potwierdzone wiersze:

| canvas | padded | flag | tryb |
|---|---|---|---|
| 1620×1080 | 1664×1080 | 0 | **FHD Open Gate 3:2** |
| 3840×2160 | 3840×2160 | 1 | 4K 16:9 |
| 2880×2160 | 2880×2160 | 1 | 4:3 |
| **3240×2160** | **3264×2160** | 1 | **4K Open Gate 3:2** |
| 1920×1080 | 1920×1080 | 0 | FHD 16:9 |
| 1440×1080 | 1472×1080 | 0 | 4:3 (SD-ish) |
| 640×480 | 640×480 | 0 | VGA |

Wpisy **Open Gate 3:2 (4K `3240×2160` i FHD `1620×1080`) występują w KAŻDEJ grupie**,
wymieszane ze standardowymi trybami i z **tymi samymi markerami** co tryby stockowe.

### Korekta hipotezy o kolumnie `flag`
Wcześniej zakładaliśmy, że `flag` mógłby „wystawiać/ukrywać" Open Gate. **Odrzucone na podstawie
danych:** `flag=1` jest ustawiona dla **wszystkich** trybów 2160-liniowych (4K-class) — zarówno
16:9 `3840×2160`, 4:3 `2880×2160`, jak i **Open Gate `3240×2160`** — a `flag=0` dla wszystkich
sub-2160 (`1620×1080`, `1920×1080`, `1440×1080`, `640×480`, w tym FHD Open Gate). Czyli `flag`
koreluje z **klasą rozdzielczości (2160p/4K)**, nie z „dostępnością Open Gate". **Nic w strukturze
tej tablicy nie oznacza Open Gate jako wyłączonego.**

### Wniosek H1
Na poziomie danych geometria Open Gate **nie jest strukturalnie ukryta ani oflagowana jako
niedostępna**. To, co faktycznie decyduje, które tryby trafiają na listę menu/record, to **builder
listy trybów** — kod konsumujący tę tablicę. **NIEZWERYFIKOWANE / follow-up:** pełne znalezienie
tego buildera wymaga rozwikłania wielobazowej mapy ładowania `av-cam.bin` (blob 18 MB z wieloma
regionami ładowanymi pod różne adresy — skan wskaźników do tablicy dał rozrzut kandydatów baz, bez
jednej spójnej). To osobny, większy etap; wniosek danych stoi niezależnie od niego.

---

## H2 — „Timing/wysokość": co naprawdę ustawia `SetBaseRecBufInitParam`

### Ustalenie główne (POTWIERDZONE dekompilacją + emulacją)
`MRecFltMgr_bni::SetBaseRecBufInitParam` (@ ELF `0x3d952c`) **NIE ustawia wysokości obrazu** —
ustawia **klatkaż**. Pole `MovieRecConvParam+0x74` to **indeks fps**, przepuszczony przez
`FUN_0071dc00` (@ ELF `0x70dc00`), który jest czystym lookupem:

```
fps_table @ ELF 0xaa6334 = { 24, 24, 25, 30, 50, 60, 100, 120, 200, 240 }   (default 30)
```

Zapisy: `BaseRecBufferInitParam+0x24` = **fps nagrywania**, `+0x28` = **alternatywny fps**
(ujęcie S&Q), wybierany gdy flaga `RecLineInfo+0x1c` ustawiona, a `+0x1d` zerowa. **To jedyne dwa
zapisy do struktury wyjściowej w tej funkcji** (rozmiar 264 B, pełny pseudokod w
VIDEO-PIPELINE-DECOMPILATION.md §4). Wcześniejsza interpretacja „aktywne bajty linii / odstęp
linii = wysokość" (analogia do ZV-E10) była **błędna** i została skorygowana.

### Gdzie jest geometria (wysokość)
W wywołującym `FUN_003e4628` (@ ELF `0x3d4628`, 1238 B). Kopiuje on pary pól z **obiektu
konfiguracji w runtime** `*(this+0x14)` — offsety `+0xa0/+0xa8`, `+0xb0/+0xb4`, `+0x150/+0x154`,
`+0x10/+0x14`, `+0x290/+0x294`, `+0x30/+0x34` — do lokalnego bufora, po czym `operator_new(0x1110)`
+ `FUN_0058ce9c(obj, 0xd, &local)`. To geometryczno-buforowa część toru. **PRAWDOPODOBNE:** pary
te zawierają (szerokość, wysokość) / wymiary bufora dla trybu. **Kluczowe:** wartości pochodzą z
**obiektu runtime**, nie ze statycznej tablicy w `libmpr.so` — więc konkretne wysokości 16:9 vs 3:2
**nie są odczytywalne statycznie**; wymagają stanu runtime (→ uzasadnienie emulatora, tor niżej).

### Wniosek H2
H2 (timing odczytu) pozostaje **otwarte i nierozstrzygnięte statycznie**, ale zyskaliśmy ważną
precyzję: liczba linii/wysokość nie jest konfigurowana w `SetBaseRecBufInitParam` (to fps), lecz w
runtime w `FUN_003e4628`. Najtwardszy limit open-gate (timing odczytu matrycy przy klatkażu, na
którym padał A7 III) **dalej wymaga albo emulacji z modelem czasowym front-endu, albo testu
sprzętowego** — czego sama analiza statyczna nie rozstrzygnie.

---

## Tor emulatora — pierwszy działający harness komponentowy (POTWIERDZONE wykonaniem)

`virtual-camera-lab/unicorn_harness.py` (Phase 4 z roadmapy lab). Ładuje **realny** `libmpr.so`
do Unicorn (ARM/Thumb), mapuje segmenty (LOAD0 @0x0, LOAD1 @0xbd4028), zaślepia logger
(`FUN_007c0868`/`FUN_007c07e4` → natychmiastowy powrót) i wykonuje wycięte funkcje z preparowanym
wejściem. **Nie** emuluje całego BIONZ X.

Wyniki (test jednostkowy `tests/test_harness.py`, pomijany gdy brak binarium/Unicorn):

| Test | Wejście | Wynik | Zgodność |
|---|---|---|---|
| `FUN_0071dc00(0..9)` | idx | `24,24,25,30,50,60,100,120,200,240` | ✅ = tablica fps |
| `FUN_0071dc00(≥10)` | idx | `30` | ✅ = default |
| `SetBaseRecBufInitParam` A | fps_idx=3, bez flag | `+0x24=30, +0x28=30` | ✅ |
| `SetBaseRecBufInitParam` B | fps_idx=0, flag7=1, alt=120 | `+0x24=24, +0x28=120` | ✅ (record 24p / S&Q 120) |
| `SetBaseRecBufInitParam` C | fps_idx=5, flag7=1, flag5=1, alt=240 | `+0x24=60, +0x28=60` | ✅ (flag5 maskuje alt) |

**Znaczenie:** potwierdziliśmy **wykonaniem na realnym kodzie firmware** (a) tablicę fps i (b)
semantykę `SetBaseRecBufInitParam`. Harness jest gotowy, by wycelować w ścieżkę geometrii
`FUN_003e4628` (z modelem obiektu konfiguracji runtime) i **zmierzyć wysokości 16:9 vs 3:2 bez
dotykania aparatu** — to następny krok toru C z [EMULATOR-IMPLEMENTATION-PLAN.md](EMULATOR-IMPLEMENTATION-PLAN.md).

### Czego ten emulator (jeszcze) nie rozstrzyga
- **Timingu odczytu matrycy** przy klatkażu (H2, najtwardszy limit) — brak modelu czasowego
  front-endu sensora.
- **Stabilności enkodera/pasma** na realnym krzemie (H3).
Emulator odpowiada: „co firmware wylicza dla trybu X i czy ścieżka danych jest spójna", nie: „czy
sprzęt to utrzyma bez restartu".

---

## Stan i co dalej (bez dotykania aparatu)
1. **H1 follow-up:** rozwikłać mapę ładowania `av-cam.bin` (wiele regionów/baz), znaleźć builder
   listy trybów — kto i wg czego wybiera wiersze tablicy trybów.
2. **H2/emulator:** rozszerzyć harness na `FUN_003e4628` + model obiektu konfiguracji (`this+0x14`),
   odczytać wymiary bufora dla trybu 16:9 vs 3:2 (różnica liczby linii → wskaźnik kosztu timingu).
3. **H2 timing:** zmapować pola czasowe w `MovieRecConvParam` / ścieżce sensora (poza fps).
4. Dopiero po tym — ewentualny, **odwracalny** test sprzętowy przez tryb serwisowy (patrz
   [OPEN-GATE-FEASIBILITY.md](OPEN-GATE-FEASIBILITY.md)); **nie** wykonywany automatycznie.

Open Gate na A7R III: **nadal niepotwierdzony, niewykonany.** Postęp: geometria nie jest
strukturalnie zablokowana (H1), a mechanizm konfiguracji fps/bufora jest teraz zrozumiany i
**wykonywalny w emulatorze** — co otwiera pomiarową drogę do oceny H2 bez ryzyka dla aparatu.
