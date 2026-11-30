# ETAP 8 — EncOpen/EncStart: „co da się zrobić" (powierzchnia modyfikacji)

**Data:** 2026-11-30 · **Plik:** libmpr.so (SHA-256 `cc79c1c…6195a12`) ·
**Aparat:** ILCE-7RM3, fw 3.10 — **nietknięty, firmware niemodyfikowany, pliki read-only.**
Metoda: dezasemblacja Thumb (rizin). Dekompilator Ghidry niedostępny (OOM na 2 GB heap) —
analiza na instrukcjach, jak w ETAP 2–5.

## Pytanie
Skoro `EncOpen` i `EncStart` to jedyne dwa wejścia enkodera i jedyni wywołujący choke point
`GetPictureAspectForCodecDrv`, to **co dokładnie dałoby się tam zrobić**, gdyby ktoś chciał
wymusić 3:2 na wejściu kodeka — i co by to i tak zablokowało?

---

## 1. Choke point — potwierdzenie z bajtów (@0x860290)

```
push {r7,lr}; add r7,sp,0
cbz  r0, 0x86029c        ; VAspect==0 ->
cmp  r0, 1
bne  0x8602a4            ; VAspect!=1 -> default
b    0x8602a0            ; VAspect==1 ->
0x86029c: movs r3, 2     ; 0 (4:3)  -> kod 2
0x8602a0: movs r3, 3     ; 1 (16:9) -> kod 3
0x8602a4: movs r3, 0     ; reszta   -> kod 0
0x8602a6: strb r3,[r1]   ; zapis bajtu aspektu
movs r0, 1; pop {r7,pc}  ; ZAWSZE zwraca 1
```
Kody aspektu kodeka: **2=4:3, 3=16:9, 0=brak**. Nie ma gałęzi ani wartości dla 3:2.
Funkcja **zawsze zwraca 1** — więc w wywołujących `cbz r0` po niej nigdy nie przerywa.

## 2. Jak EncOpen (@0x860768) i EncStart (@0x8609a8) jej używają

Obie budują strukturę parametrów dla sterownika kodeka i wołają po kolei konwertery
„…ForCodecDrv"; każdy zwraca 0 = błąd (skok do `movs r0,5`). Istotne pola:

| pole | źródło | zapis w strukturze (EncOpen / EncStart) |
|---|---|---|
| **wymiary klatki w,h** | `GetPictureSize(VResolution)` @0x860364 | `[r7,0x3c]/[r7,0x3e]` / `[r7,0x14]/[r7,0x16]` |
| typ (scan) | `GetPictureTypeForCodecDrv(ScanMode)` | `[r7,0x4d]` / `[r7,0x1a]` |
| **aspekt (bajt)** | `GetPictureAspectForCodecDrv(VAspect)` @0x860290 | `[r7,0x4f]` / `[r7,0x1b]` |
| jakość | `GetPictureQualityForCodecDrv(VQuality)` | `[r7,0x4e]` / `[r7,0x19]` |
| codec/format | `GetCodecInfoForCodecDrv(...)` | — |

Po skompletowaniu struktury:
- EncOpen → `bl 0x354c60` (otwarcie sterownika kodeka),
- EncStart → `bl 0x354844` (start sterownika kodeka).

**Kluczowy wniosek:** w strukturze **geometria i aspekt to DWA NIEZALEŻNE pola**.
Wymiary klatki biorą się z `GetPictureSize(VResolution)`, a NIE z bajtu aspektu.
`EncOpen`/`EncStart` niczego nie wyliczają — tylko marszałkują wyniki helperów i przekazują
strukturę do sterownika kodeka.

---

## 3. Co da się zrobić PRZY SAMYCH EncOpen/EncStart

**Praktycznie nic sensownego.** To konsumenci, nie decydenci:
- nie wybierają rozdzielczości (robi to `GetPictureSize`),
- nie wybierają aspektu (robi to `GetPictureAspectForCodecDrv`),
- jedynie kopiują pola i wołają sterownik kodeka.

Patch „na siłę 3:2" wpisany tutaj (np. nadpisanie bajtu `[r7,0x4f]`) da **najwyżej klatkę
16:9 OZNACZONĄ jako 3:2** — bo `w,h` i tak pochodzą z tablicy rozdzielczości, w której 3:2
nie ma (ETAP 4). To nie jest Open Gate, tylko błędna etykieta na materiale 16:9.

## 4. Pełna powierzchnia modyfikacji dla PRAWDZIWEGO 3:2 (hipotetycznie)

Open Gate wideo wymagałby **skoordynowanej zmiany w ≥4 miejscach + 2 warstwach poza tym
binarium** (wszystko = modyfikacja firmware, poza zakresem i wbrew zasadzie „nie modyfikuj"):

1. **`GetPictureSize` @0x860364** — dodać realną rozdzielczość 3:2 (np. 3840×2560 lub pełne
   7952×5304) + nowy identyfikator `VResolution`.
2. **Ścieżka wyboru `VResolution`** (menu/UI → pole param) — udostępnić i przekazać ten nowy id.
3. **`GetPictureAspectForCodecDrv` @0x860290** — dodać gałąź emitującą kod aspektu 3:2
   (i zdefiniować kod, który rozumie sterownik kodeka).
4. **`VAspect` / `CnvVideoAspect` @0x857a8c** + pole aspektu w `EncOpenParam`/`EncStartParam`
   (offset 0x18 / 0x10) — dodać wartość 3:2 i ją trasować.
5. **Sterownik kodeka** za `bl 0x354c60` / `bl 0x354844` oraz **`vcd_firmware.bin` / poziom
   HEVC** — musiałby zaakceptować nową geometrię + aspekt. **NIEZWERYFIKOWANE** z tego
   binarium; prawdopodobna realna ściana fizyczna.
6. **Tor sensora/ISP dla WIDEO** — musiałby realnie dostarczać pełnowysokie klatki 3:2 do
   bufora record z klatkażem wideo. Największa niewiadoma: pełny odczyt 3:2 to tryb ZDJĘĆ
   (czas odczytu rolling-shutter, pasmo, termika).

## 5. Odpowiedź na pytanie „co da się zrobić"

- **W niemodyfikowanym firmware: nic** — potwierdzone na instrukcjach. Bajt aspektu to zawsze
  0/2/3, geometria tylko z ograniczonej tablicy rozdzielczości, obie konsumowane przez jedno
  otwarcie/start sterownika kodeka. EncOpen/EncStart nie dają punktu zaczepienia.
- **Jako ćwiczenie „gdyby modyfikować":** to nie jest patch jednobajtowy. Minimalny *uczciwy*
  zestaw to geometria (`GetPictureSize`) + kod aspektu (`GetPictureAspectForCodecDrv`) +
  akceptacja po stronie sterownika kodeka — a i tak realność rozbija się o warstwę
  kodeka/`vcd` i o tor odczytu sensora dla wideo, których ten plik nie rozstrzyga.
- **Decyzja projektu stoi:** aparatu nie dotykamy, firmware nie modyfikujemy. To pozostaje
  analizą powierzchni, nie instrukcją patchowania.

## Dowody (reprodukowalne)
```
rizin -N -q -c 'pd 16  @ 0x860290' libmpr.so   # choke point
rizin -N -q -c 'pd 130 @ 0x860768' libmpr.so   # EncOpen
rizin -N -q -c 'pd 140 @ 0x8609a8' libmpr.so   # EncStart
```
libmpr.so SHA-256: `cc79c1cffb01b73fc206f2f4da7f6ae6ec5dfe322844fed6d67664fbe6195a12`
