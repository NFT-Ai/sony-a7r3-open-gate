# ETAP 9 — Ścieżka serwisowa (DEBUG SETREC / SetRecAspect): czy omija blokadę?

**Data:** 2026-11-30 · **Plik:** libmpr.so (SHA-256 `cc79c1c…6195a12`) ·
**Aparat:** ILCE-7RM3, fw 3.10 — **nietknięty, firmware niemodyfikowany, pliki read-only.**
Metoda: stringi + dezasemblacja Thumb (rizin). Analiza statyczna; aparatu nie dotykamy.

## Pytanie
ETAP 5/7 zostawiły „ukrytą warstwę serwisową" jako zadeklarowaną granicę. ETAP 9 sprawdza
konkretnie: czy konsola serwisowa (`MPR REC SetRecAspect`, `DEBUG SETREC` z wolnym resH/resV)
**omija** tablicę rozdzielczości / choke point i potrafi wstrzyknąć 3:2 do toru wideo.

## Co znaleziono (stringi)
Istnieje realna konsola serwisowa/debug:
- `TestMode <ON/OFF>` @0x00ac83c0, `msm set HDTVsystem …` @0x00b13aa7
- `MPR REC SetRecAspect [line] [NORMAL/WIDE/HFR]` @0x00b0ecdf
- `SetRec<recMode> … <resH(0-)> <resV(0-)> <Aspect(4/16/1)>` @0x00af684e
- `DEBUG SETREC … <resH(0-)> <resV(0-)> <Aspect(4/16/1)> …` @0x00af8eb8

Dodatkowo: **`HYBRID` to system TV** (`NTSC(0)/PAL(1)/NONE(2)/HYBRID(3)`, @0x00b13aa7), nie
tryb klatki — domyka trop z ETAP 4. Istnieje też osobna oś **pixel aspect / anamorfoza**
(`emPixelAspectRatio`) — inny wymiar, nie pełnoklatkowe 3:2.

## Rozbiór ścieżki (dowód z bajtów)

### 1. `MprIfMcmd::SetRecAspect(long, char**)` @0x008790ac — parser konsoli
Dla każdego argumentu porównuje token ze stałymi napisami i mapuje:
- `NORMAL` → 0, `WIDE` → 1, `HFR` → 3 (stringi @0xa86ed0 / @0xa86ef3 / @0xa20862).
- brak dopasowania → wypisuje pomoc `ex) MPR REC SetRecAspect [line] [NORMAL/WIDE/HFR]`.
- na końcu woła `MprIf::SetRecAspect(VAspectParam*, n)`.

Czyli **słownik wejścia to trzy symbole {NORMAL, WIDE, HFR} → VAspect {0,1,3}** — żadnych
wolnych liczb, żadnego 3:2.

### 2. `FeaCore::SetRecAspect(VAspectParam*, n)` @0x00521c78 — rdzeń z walidacją
```
ldr r3,[r0,0x2bc]; subs r3,3; cmp r3,1; bhi -> ret 0xa   ; bramka STANU: [+0x2bc]∈{3,4}
ldrb r6,[mb_isRecParamDisableOn]; cbnz -> ret 0           ; globalna flaga wyłączająca
cbz n / cmp n,4; bhi -> ret 5                             ; n (liczba pozycji) ∈ 1..4
...
ldr r3,[r5+r6+4]; cmp r3,5; bhi -> ret 5                  ; wartość aspektu ≤ 5
movs r2,1; lsls r2,r3; tst.w r2, 0x2b; bne -> accept      ; WHITELIST bitmaska 0x2b
```
`0x2b = 0b101011` → akceptowane `aspect ∈ {0,1,3,5}`, **odrzucane {2,4}**.

## Wnioski ETAP 9
1. **Ścieżka serwisowa NIE jest obejściem.** Wejście aspektu to zamknięta lista symboli
   (NORMAL/WIDE/HFR), a rdzeń dodatkowo twardo whitelistuje wartość VAspect maską `0x2b`
   = {0,1,3,5}. **3:2 w tej liście nie istnieje.**
2. Nawet gdyby ustawić dowolną z dozwolonych wartości, to i tak jest to **VAspect**, który
   przy enkodowaniu przechodzi przez ten sam choke point `GetPictureAspectForCodecDrv`
   (ETAP 5) — emitujący wyłącznie 4:3/16:9/brak. Brak trasy do kodu 3:2.
3. Zmiana jest dodatkowo **bramkowana stanem nagrywania** (`[+0x2bc]∈{3,4}`) i globalną
   flagą `mb_isRecParamDisableOn`.
4. **Realne ukryte funkcje istnieją, ale to nie Open Gate:** `HFR` (wysoki klatkaż),
   `TestMode`, `msm set`, oraz anamorfoza (pixel aspect). To osobne zdolności serwisowe,
   żadna nie daje pełnoklatkowego 3:2 wideo.

Tym samym **H6 (bezpieczna metoda serwisowa → Open Gate wideo) zostaje przebadane i
odrzucone** dla ścieżki aspektu, a nie tylko zadeklarowane jako granica.

## Granice (czego ETAP 9 nie rozstrzyga)
- Surowa ścieżka `DEBUG SETREC` z wolnym `resH/resV` (@0xaf8eb8) — prześledziliśmy tor
  **aspektu**; pełny tor **geometrii** (czy raw resV omija `GetPictureSize` i co wtedy robi
  kodek) pozostaje niezbadany. Nawet jednak przy wolnym resV brak kodu aspektu 3:2 do kodeka.
- Akceptacja po stronie sterownika kodeka / `vcd_firmware.bin` — niezmiennie poza zakresem.

## Dowody (reprodukowalne)
```
rizin -N -q -c 'izz~HYBRID'        libmpr.so
rizin -N -q -c 'is~SetRec'         libmpr.so
rizin -N -q -c 'pd 130 @ 0x008790ac' libmpr.so   # MprIfMcmd::SetRecAspect
rizin -N -q -c 'pd 70  @ 0x00521c78' libmpr.so    # FeaCore::SetRecAspect (maska 0x2b)
```
libmpr.so SHA-256: `cc79c1cffb01b73fc206f2f4da7f6ae6ec5dfe322844fed6d67664fbe6195a12`
