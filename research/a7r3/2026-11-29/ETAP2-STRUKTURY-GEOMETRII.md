# ETAP 2 — Dekodowanie struktur geometrii bit po bicie — 2026-11-29

Cel: zdekodować **surowe struktury danych geometrii** w `av-cam.bin`, pole po polu, z
pokazaniem bajtów i adresów, bez przyjmowania opisów wcześniejszych PR za dowód. Każde
twierdzenie jest odtwarzalne skryptem [`scripts/verify_etap2.py`](../scripts/verify_etap2.py)
(**16/16 PASS**). Aparat nietknięty; `av-cam.bin` tylko do odczytu.

Adresowanie: `av-cam.bin` to ciągły obraz loadera, **VA = offset_pliku + 0x635c6000**
(potwierdzone w [ETAP1-AUDIT.md](ETAP1-AUDIT.md), C1). SHA-256 pliku:
`35e3ff3f931fa725928ab8c7493d4b9842e1f90c3fa7b90ab4e23274256dd800`.

---

## 1. Tablica trybów record/display @ `0x63dd3140` — POTWIERDZONE (dekompilacja struktury)

Struktura: **tablica rekordów 24-bajtowych** (6 × u32 LE):

```
struct mode_rec {              // 0x18 bajtów
    u32 tag;        // +0x00  identyfikator trybu odczytu (0x00050b3f / 0x00000299 / 0x00240b2e)
    u32 W_act;      // +0x04  szerokość aktywna (wyjście)
    u32 H_act;      // +0x08  wysokość aktywna
    u32 W_buf;      // +0x0c  szerokość bufora (stride-aligned, >= W_act)
    u32 H_buf;      // +0x10  wysokość bufora (== H_act)
    u32 flag;       // +0x14  znacznik klasy (0 lub 1)
};
```

Surowe bajty pierwszego rekordu (`0x63dd3140`, off `0x80d140`):
```
3f 0b 05 00 | 54 06 00 00 | 38 04 00 00 | 80 06 00 00 | 38 04 00 00 | 00 00 00 00
   tag=       W_act=1620    H_act=1080    W_buf=1664    H_buf=1080    flag=0
```

Rekordy układają się w **grupy-warianty o okresie 7** (7 × 0x18 = `0xA8` bajtów; grupa 0 ==
grupa 1, sprawdzone bajt w bajt). Jedna grupa:

| VA | tag | W_act | H_act | W_buf | H_buf | flag | tryb |
|---|---|---|---|---|---|---|---|
| `0x63dd3140` | `0x00050b3f` | 1620 | 1080 | 1664 | 1080 | 0 | FHD 3:2 (1.5) |
| `0x63dd3158` | `0x00050b3f` | 3840 | 2160 | 3840 | 2160 | **1** | 4K 16:9 |
| `0x63dd3170` | `0x00000299` | 2880 | 2160 | 2880 | 2160 | **1** | 4K crop |
| `0x63dd3188` | `0x00000299` | **3240** | **2160** | 3264 | 2160 | **1** | **4K 3:2 (Open Gate record)** |
| `0x63dd31a0` | `0x00000299` | 640 | 480 | 640 | 480 | 0 | VGA |
| `0x63dd31b8` | `0x00240b2e` | 1920 | 1080 | 1920 | 1080 | 0 | FHD 16:9 |
| `0x63dd31d0` | `0x00050b3f` | 1440 | 1080 | 1472 | 1080 | 0 | FHD 4:3 |

Grupa powtarza się ≥3× (warianty klatkażu/kodeka) do `0x63dd32f0`.

### Wnioski z §1
- **Kolumna `flag` = klasa 2160p/4K, nie gate Open Gate** (potwierdza korektę z ETAP 1, C2b):
  `flag==1` dla rekordu 4K 3:2 (3240×2160) **i** 4K 16:9 (3840×2160) **jednocześnie**.
  Gdyby `flag` wystawiało/ukrywało Open Gate, oba nie miałyby tej samej wartości.
- **Record Open Gate 4K to 3240×2160 — ta sama wysokość 2160 co 16:9, tylko węższy.**
  Na poziomie bufora record 3:2 **nie jest** „wyższy". To ważne: obciążenie 5304 linii leży
  po stronie *odczytu sensora* (§2), nie tej tablicy.
- `W_buf >= W_act` (padding do stride: 1620→1664, 3240→3264, 1440→1472), `H_buf == H_act`.
  Spójne z buforem z [GEOMETRY-PIPELINE.md](GEOMETRY-PIPELINE.md) (stride = H>>5).

---

## 2. Tablica geometrii aspektów sensora @ `0x63e57db0` — POTWIERDZONE (dekodowane)

To jest kluczowa struktura dla pytania o Open Gate. Nad tablicą (`0x63e57d80`) leży nagłówek
indeksów u16 (`137,138,155..162,179..186`) zakończony markerem `01 00 00 00 00 00` —
selektor wierszy (znaczenie niezdekodowane, NIEZWERYFIKOWANE).

Dane zaczynają się od `0x63e57dbe` i są ułożone jako **grupy po 4 pary (W,H) u16**, gdzie
**kolumna = aspekt w stałej kolejności `[16:9, 4:3, 3:2, 1:1]`**, a wiersz = klasa wielkości:

| klasa | col0 **16:9** | col1 **4:3** | col2 **3:2** | col3 **1:1** |
|---|---|---|---|---|
| **pełny odczyt** (`g0 @0x63e57dbe`) | 7952×4472 | 7072×5304 | **7952×5304** | 5304×5304 |
| 960 (`g1`) | 960×540 | 960×720 | 960×640 | 960×960 |
| 3840 / 4K (`g2`) | 3840×2160 | 3840×2880 | 3840×2560 | 3840×3840 |
| 1920 / FHD (`g3`) | 1920×1080 | 1440×1080 | 1616×1080 | 1088×1080 |

Surowe bajty grupy pełnego odczytu (`0x63e57dbe`):
```
10 1f 78 11 | a0 1b b8 14 | 10 1f b8 14 | b8 14 b8 14
7952,4472     7072,5304     7952,5304     5304,5304
(16:9)        (4:3)         (3:2 = OG)    (1:1)
```
Aspekty policzone z bajtów: `[1.778, 1.333, 1.499, 1.000]` — dokładnie 16:9/4:3/3:2/1:1.

Poniżej g3 tablica trwa (klasy 1280, 1024, 640, 320, 160, 80, 40, 888...) z wplecionymi
separatorami `00 00 00 00`; sztywne grupowanie po 16 B rozjeżdża się od g4 (osobne, otwarte
pytanie o dokładny układ dolnych klas — NIEZWERYFIKOWANE).

### Wnioski z §2 (najważniejsze w całym etapie)
1. **Geometria Open Gate `7952×5304` jest pełnoprawnym, ustrukturyzowanym wpisem** — kolumną
   3:2 grupy pełnego odczytu, obok 16:9, 4:3 i 1:1. Nie jest to „przypadkowa obecność liczby
   5304" w binarce, lecz pole w regularnej macierzy aspektów.
2. **To 16:9 jest trybem przyciętym, nie 3:2.** Pełny odczyt 3:2 używa **pełnej szerokości
   7952 i pełnej wysokości 5304**; 16:9 ma tę samą szerokość 7952, ale **przyciętą wysokość
   4472** (< 5304). 4:3 przycina szerokość (7072), nie wysokość. To znaczy: natywny, pełny
   odczyt matrycy jest 3:2 — 16:9 powstaje z niego przez obcięcie linii.
3. Każda główna klasa (pełna, 4K, FHD) ma realną kolumnę 3:2 (odpowiednio 7952×5304,
   3840×2560, 1616×1080). 3:2 jest systematyczne, nie wyjątkowe.

To **nie** dowodzi, że tor wideo wybierze kolumnę 3:2 ani że timing utrzyma 5304 linii —
patrz §4 i granice poniżej.

---

## 3. Korekta: `0x637b15f4` to KOD, nie „tablica rejestrów timingu" — POTWIERDZONE (rizin)

ETAP 1 / H5 opisywał `0x637b15f4` jako „tablicę rejestrów timingu". Dezasemblacja (rizin,
ARM Thumb, baza 0x635c6000) pokazuje, że to **region funkcji-akcesorów Thumb**, każda ~44 B,
zakończona `bx lr` (`70 47`). Pierwsza funkcja (`0x637b15f8`):

```asm
0x637b15f8  ldr   r3, [0x637b1620]   ; = 0x00f75ef8  (wskaźnik tablicy, PC-relative)
0x637b15fc  add   r3, pc             ; r3 = &tablica  (adresowanie względne bazy)
0x637b15fe  ldr   r2, [r3, r2]       ; r2 = tablica[idx]
0x637b1600  ldr   r1, [r2]
0x637b1602  ldrb.w r1, [r1, 0x1b8]   ; pole struktury sensora +0x1b8
0x637b1606  strb  r1, [r0, 3]        ; pakuje bajt do rejestru [r0+3]
...          (analogicznie +0x1b4 -> [r0+2], kolejne pole -> [r0+1], asr#8 -> [r0])
0x637b161e  bx    lr
```

`10 1f 00 00` pod `0x637b15f4` to **wpis puli literałów** (stała 7952) konsumowany przez kod,
a nie komórka tablicy. Funkcja **pakuje wartości rejestrów sensora** z pól struktury
(`+0x1b4/+0x1b8`) sięganych przez `add r3,pc` (względem bazy).

### Znaczenie
- Potwierdza mechanizm z ETAP 1 (C4): tablice/struktury w `av-cam.bin` są sięgane **względem
  bazy przez `add rX,pc`**, dlatego statyczny xref ich nie znajduje. `0x637b15f8` to
  **konkretny konsument** tego wzorca (jeden z realizujących zapis konfiguracji do sensora).
- Jest to **negatywny/korygujący wynik**: nie istnieje „tablica timingu pod `0x637b15f4`".
  Hipoteza H5 (ograniczenie = timing) wymaga śledzenia tej właśnie ścieżki kodu
  (pakowanie rejestrów → sterownik sensora), co należy do analizy dynamicznej (ETAP 5).

---

## 4. Zestawienie 3:2 vs 16:9 na poziomie bajtów (wstęp do ETAPU 3)

| warstwa | 16:9 | 3:2 (Open Gate) | różnica |
|---|---|---|---|
| odczyt sensora (§2, g0) | 7952×**4472** | 7952×**5304** | **tylko wysokość** (+832 linie), ta sama szerokość |
| record 4K (§1) | 3840×2160 | 3240×2160 | tylko szerokość (−600 px), ta sama wysokość |

Czyli: różnica Open Gate jest realizowana **w odczycie sensora jako dodatkowe 832 linie**
(4472 → 5304), a w buforze record 4K jedynie jako węższa klatka. To ostro lokalizuje jedyne
realne obciążenie Open Gate: **odczyt 5304 linii zamiast 4472** (pasmo/timing sensora) —
dokładnie hipoteza H5, teraz z policzoną różnicą.

---

## 5. Co ETAP 2 udowodnił, a co pozostaje otwarte

**POTWIERDZONE (bajty + odtwarzalny skrypt, 16/16):**
- Układ tablicy record/display (rekordy 24 B, grupy okresu 7); `flag` = klasa 4K, nie gate.
- Układ tablicy aspektów sensora (grupy po 4 pary = 16:9/4:3/3:2/1:1); **pełny 3:2 7952×5304
  to kolumna-peer, a 16:9 jest trybem przyciętym w pionie**.
- `0x637b15f4` to kod akcesorów rejestrów sensora (korekta etykiety „timing table").

**NIEZWERYFIKOWANE (do dalszych etapów):**
- Znaczenie `tag` rekordu i nagłówka indeksów `0x63e57d80` (selektory — ETAP 4/5).
- Układ dolnych klas tablicy aspektów (g4+) z separatorami.
- **Czy tor wideo wybiera kolumnę 3:2** pełnej grupy (H2) — wymaga śledzenia konsumenta.
- **Czy odczyt 5304 linii mieści się w budżecie klatki** (H5) — różnica policzona (+832
  linie), ale limit pasma/timingu niezbadany; ścieżka = akcesory §3 → sterownik sensora.

## Reprodukcja
```bash
python3 research/a7r3/scripts/verify_etap2.py \
  --avcam <...>/record-03/av-cam.bin
# -> ETAP2: 16/16 checks passed
```

**Wniosek:** na poziomie danych firmware traktuje 3:2 (w tym pełny odczyt 7952×5304) jako
regularny, pierwszoklasowy aspekt — to natywny pełny odczyt, z którego 16:9 jest wycinane.
Open Gate pozostaje **niepotwierdzony jako wykonalny** dopóki nie wykażemy wyboru tej kolumny
przez tor wideo i utrzymania timingu 5304 linii. **Czekam na decyzję przed ETAPEM 3.**
