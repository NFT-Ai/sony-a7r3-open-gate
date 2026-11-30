# ETAP 11 — Tryb crop + pierwszy scaler: czy omijają blokadę i dają wysokość ponad 16:9?

**Data:** 2026-11-30 · **Pliki:** av-cam.bin, libmpr.so ·
**Aparat:** ILCE-7RM3, fw 3.10 — **nietknięty, firmware niemodyfikowany, pliki read-only.**
Metoda: stringi + dezasemblacja Thumb (rizin). Analiza statyczna; aparatu nie dotykamy.

## Pytanie (trop z forum)
Ktoś z community zasugerował dwie rzeczy (metoda z A7S1):
1. „Try on 1.185x crop (same height as 16:9), you will probably get it" — zagrać geometrią
   okna readout trybu crop zamiast etykietą aspektu.
2. „enlarge the first scaler too, so you'll get more detail" — powiększyć pierwszy scaler.

`1.185` nie jest przypadkowe: `5304 / 4472 = 1.186` = pionowy stosunek pełnego 3:2 do kadru
16:9. ETAP 11 sprawdza, czy tor **crop readout + pierwszy scaler** na R3 potrafi wypchnąć
wysokość klatki ponad 16:9 **bez** przejścia przez zablokowaną tablicę rozdzielczości wideo.

## Co znaleziono

### 1. Geometria wideo wychodzi WYŁĄCZNIE z GetPictureSize — crop nie jest jej wejściem
`MprLibCore::GetPictureSize(MPR::VResolution, ushort* w, ushort* h)` @`0x860364`:
sygnatura przyjmuje **tylko indeks VResolution** — żadnego parametru crop/APS-C. Ciało to
czysty `switch` (`cmp r0,0xc; tbb [pc,r0]`, 13 przypadków) wpisujący stałe W,H:

```
case 0  1280x720     case 5  720x480     case 9   640x360
case 1  1440x1080    case 6  720x576     case 12  480x270
case 2  1920x1080    case 7  640x480     case 4/10/11 -> invalid (ret 0)
case 3  3840x2160    case 8  800x480
```
Dekodowane z bajtów: `mov.w r3,#W; strh r3,[r1]` (szerokość), `mov.w r3,#H; strh r3,[r2]`
(wysokość). **Najwyższa wysokość = 2160** (case 3, 4K 16:9). Brak 2560 (4K 3:2) i 2880
(4K 4:3) — zgodnie z ETAP 4, teraz z pełną tablicą.

**Wniosek 1:** skoro crop **nie jest argumentem** GetPictureSize, tryb crop nie może zmienić
zwracanej wysokości. Geometria wideo jest funkcją samego VResolution, a ten jest ograniczony.

### 2. Tryb crop istnieje, ale działa na FoV — nie na wysokości wyjścia
av-cam.bin ma realną maszynerię crop: `CheckSetAPSCMode`, `SetAPSCMode[%d]`, `e_apsc_mode`,
`capture_crop_type`, `FULL_CROP`/`FULL_CROP_PT2`, `H:2+/2 V:2+/2 CROP`. To wybór **okna
odczytu z sensora** (kadrowanie pola widzenia / binning), a nie źródło rozdzielczości
wyjściowej enkodera. Enkoder i tak dostaje geometrię z toru MPR (EncOpen/EncStart →
GetPictureSize, ETAP 8).

`[ENCHANDLER]InputCropEnable/InputCropHOffset/InputCropVOffset` potwierdzają: crop na wejściu
enkodera **wycina pod-okno** z `InputHSize×InputVSize` — może tylko **zmniejszyć** kadr,
nigdy nie zrobi go wyższym niż InputVSize (a to pochodzi z GetPictureSize).

### 3. Pierwszy scaler = oś detalu, nie wysokości
Podsystem resize (`RcResize`, `ModuleResize`, `DistResizeHV_RC`, `ApiDevelopResize`…)
skaluje duży odczyt sensora do rozmiaru enkodera. „Powiększenie" pierwszego scalera =
czytanie większego obszaru sensora przy tym samym wyjściu = **więcej oversamplingu/detalu**,
realna poprawa jakości — ale **wymiary wyjścia pozostają** jedną z wartości z pkt. 1.
Scaler nie tworzy nowej, wyższej rozdzielczości wyjściowej.

### 4. Osobna oś: pixel aspect / anamorfoza (nie Open Gate)
`SarWidth/SarHeight` (SAR strumienia H.265) + wpis `1440×1080` (4:3 w pamięci, 16:9 na
wyświetlaniu) to realny mechanizm anamorficzny — inny wymiar, nie pełnoklatkowe 3:2.

## Wnioski ETAP 11
1. **Jako trasa na stock firmware — sugestia z forum na R3 nie daje Open Gate.** Wysokość
   klatki wideo wychodzi wyłącznie z `GetPictureSize(VResolution)`, która jest
   **crop-agnostyczna** i **ograniczona do 2160**. Tryb crop zmienia FoV, nie wysokość
   wyjścia; pierwszy scaler zmienia oversampling/detal, nie wymiary wyjścia; crop na wejściu
   enkodera potrafi tylko wyciąć mniejsze pod-okno.
2. **Dlaczego mogło zadziałać na A7S1:** to zupełnie inna matryca i pipeline (12 MP, starszy
   SoC) — tam tabela rozdzielczości/scaler mogły mieć inną strukturę lub lukę. Na R3
   równoważny efekt wymagałby **modyfikacji firmware** w ≥4 miejscach (tablica rozdzielczości
   + wybór VResolution + choke point + akceptacja po stronie kodeka/vcd), czyli dokładnie
   wektora opisanego w ETAP 8 — nie darmowego obejścia trybem crop.
3. Realna wartość tropu: **oversampling (pierwszy scaler) i anamorfoza (SAR)** to prawdziwe,
   osobne możliwości jakościowe — ale żadna nie daje pełnoklatkowego 3:2 wideo.

## Granice (czego ETAP 11 nie rozstrzyga)
- av-cam.bin to płaski, wieloсегmentowy obraz; odwołania do stringów nie idą przez literal
  pool ani proste MOVW/MOVT w bazie `0x635c6000` (zweryfikowanej dla tablicy geometrii).
  Dlatego **nie zdezasemblowałem bezpośrednio** konfiguratora pierwszego scalera ani settera
  `ENCHANDLER.InputVSize` w av-cam — wnioski o nich wynikają z interfejsu MPR (GetPictureSize,
  EncOpen/EncStart) i słownika stringów, nie z pełnego śladu bajtowego w av-cam.
- Czy **zmodyfikowany** firmware (łatka scalera/ENCHANDLER wprost) wyprodukuje wyższe wyjście
  — fizycznie to scaler, więc możliwe w zasadzie, ale to modyfikacja firmware + akceptacja
  kodeka/vcd (nieznana), spójne z ETAP 8. Poza zakresem (aparatu nie dotykamy).

## Dowody (reprodukowalne)
```
L=libmpr.so ;  B=av-cam.bin
rizin -N -q -c 'af @ 0x860364; pdf @ 0x860364' $L     # pełna tablica GetPictureSize
strings -n4 $B | grep -iE 'apsc|capture_crop_type|FULL_CROP|H:2\+/2 V:2\+/2 CROP'
strings -n4 $B | grep -iE '\[ENCHANDLER\](Input(HSize|VSize|Crop|BufferWidth)|Sar(Width|Height))'
strings -n4 $B | grep -iE 'RcResize|ModuleResize|DistResizeHV_RC'
```
av-cam.bin SHA-256: 35e3ff3f…dd800 · libmpr.so SHA-256: cc79c1c…6195a12
