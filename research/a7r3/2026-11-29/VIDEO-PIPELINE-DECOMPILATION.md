# A7R III — dekompilacja toru wideo (wyniki) — 2026-11-29

Dekompilacja Ghidra 12.2 (JDK 25, heap 8G) na wyodrębnionych binariach record-15 oraz
analiza `av-cam.bin` (record-03). Każde ustalenie oznaczone: **POTWIERDZONE** (z kodu/danych
binarnych), **PRAWDOPODOBNE** (przesłanki), **NIEZWERYFIKOWANE** (hipoteza). Adresy to adresy
ELF/offsety plikowe, **nie** zweryfikowane adresy RAM. Nie uruchamiano kodu aparatu.

## Pliki i sumy

| Plik | SHA-256 | Format / arch |
|---|---|---|
| `lib/libmpr.so` | `cc79c1cffb01b73fc206f2f4da7f6ae6ec5dfe322844fed6d67664fbe6195a12` | ELF ARM 32-bit LE |
| `lib/libsencore.so` | `829c782a56e724f3d414838b61efc4bea19c6733f44991aa114f0ca611bdc383` | ELF ARM 32-bit LE |
| `lib/libObj.so` | `94ce6ec47c2b394aa1a4f781bfb3e9ec3337f6a2b8558fa025f42e87b2dda19b` | ELF ARM 32-bit LE |
| `codec/vcd_firmware.bin` | `18b06ba859d7849c702b3d77c9e86c9141f29b70c0989aa036758dc8f1c09cb2` | blob kodeka (`SW_VER_12_21_31_…`) |
| `scenario/CAMERA_SCN_MOVIE_REC_START.so` | `37c2cf6cc6a11d608ca9e51a592df3f84a2a855148a44ba91477f3a3526f3e7d` | ELF ARM 32-bit LE (Thumb) |

## 1. Tablica trybów wideo w `av-cam.bin` — POTWIERDZONE (dane binarne)

W `av-cam.bin` pod offsetem ~`0x80d140` znajduje się tablica wierszy 24-bajtowych
(6×u32): `[marker, W_canvas, H_canvas, W_padded, H_padded, flag]`. Odczytane wiersze:

| Offset | canvas | padded | flag | Interpretacja |
|---|---|---|---|---|
| `0x80d140` | 1620×1080 | 1664×1080 | 0 | **FHD Open Gate 3:2** |
| `0x80d158` | 3840×2160 | 3840×2160 | 1 | 4K 16:9 |
| `0x80d170` | 2880×2160 | 2880×2160 | 1 | 4:3 |
| `0x80d188` | **3240×2160** | **3264×2160** | 1 | **4K Open Gate 3:2** |
| `0x80d1a0` | 640×480 | 640×480 | 0 | VGA |

Tablica powtarza się (drugi blok od ~`0x80d1b0`, m.in. 1920×1080). **Te same geometrie
open-gate 3:2 (4K 3240×2160/3264 i FHD 1620×1080/1664) występują w publicznej analizie
ZV-E10** (ten sam typ krzemu), ale tutaj odczytane z NASZEGO `av-cam.bin`.

**Znaczenie:** geometria canvas/padded dla open-gate 3:2 jest **zdefiniowana w firmware A7R III**.
NIEZWERYFIKOWANE: czy `flag` oznacza „tryb dostępny", oraz czy wiersze dotyczą nagrywania wideo,
podglądu czy HDMI — do potwierdzenia przez xref do konsumenta tablicy.

## 2. Geometria sensora w `av-cam.bin` — POTWIERDZONE (dane binarne)

Region ~`0x891db0` zawiera m.in. pary: **7952×4472** (16:9 pełnej szerokości), **7952×5304**
(pełne **3:2**, cała matryca), oraz wartości 6000/4000 i 6048/4024 w sąsiednich regionach
(`0x86e0`, `0x8a34`). Pełny odczyt 3:2 (7952×5304) ma więc zdefiniowaną geometrię sensora.

## 3. `MprIf::SetMovieRecMode` — POTWIERDZONE (dekompilacja)

- `MprIfMcmd::SetMovieRecMode(long argc, char** argv)` @ ELF `0x8816a4` — wrapper komendy:
  parsuje `argv[1]` → id trybu (`FUN_0071fade`), woła `MprIf::SetMovieRecMode(mode)`, loguje błędy.
- `MprIf::SetMovieRecMode(unsigned long mode)` @ ELF `0x892ed0` — cienki setter: log
  (`MprIfLog::SyncApiCall`) + `FUN_005431ba(*this, mode)` (właściwy dyspozytor) + log.
- Analogicznie `ClearMovieRecMode` @ `0x8816 3c`/`0x892e9c` → `FUN_005431d0`.

**Wniosek:** `SetMovieRecMode` nie ogranicza wysokości — przekazuje **id trybu** do dyspozytora
`FUN_005431ba`. To id selekcjonuje konfigurację (dane z tablic), nie zawiera wymiarów.

## 4. `MRecFltMgr_bni::SetBaseRecBufInitParam` — POTWIERDZONE (dekompilacja + emulacja) ⭐

> **KOREKTA (2026-11-29, później tego dnia).** Wcześniejsza wersja tego punktu twierdziła, że
> `+0x24`/`+0x28` to „aktywne bajty linii / odstęp linii" i że funkcja ta ustawia **wysokość**
> bufora (analogia do writer-a ZV-E10). **To było błędne.** Dekompilacja funkcji pomocniczej
> `FUN_0071dc00` i **wykonanie na żywo w emulatorze** (patrz [H1-H2-OPEN-GATE.md](H1-H2-OPEN-GATE.md)
> i `virtual-camera-lab/unicorn_harness.py`) dowodzą, że ta funkcja ustawia **KLATKAŻ (fps)**,
> nie wysokość obrazu. Poniżej wersja poprawiona.

Symbol ELF (`is`): `0x3d952c` (Ghidra = ELF + `0x10000`, czyli `0x3e952c` w projekcie Ghidra —
rozbieżność image-base, nie dwie różne funkcje). Sygnatura:
`(RecLib_RecLineInfo* p1, MovieRecorder::MovieRecConvParam* p2, MPR::ContentType p4, BaseRecBufferFilter::BaseRecBufferInitParam* p5)`.
Pełny pseudokod (jedyne zapisy do `p5` w całej funkcji to `+0x24` i `+0x28`):

```c
for (i=0; i < p1[0]; i++) {            // RecLineInfo, krok 0x88 B (0x22 int)
    if (p1[2] == p4) {                 // dopasuj ContentType
        iVar8 = p1[1];                 // indeks wiersza MovieRecConvParam
        cVar7 = (char)p1[7];           // flaga @+0x1c  (tryb S&Q / HFR?)
        cVar5 = *(char*)(p1 + 0x1d);   // flaga @+0x1d
    }
    p1 += 0x22;
}
p2 = iVar8*0x14c + p2;                 // MovieRecConvParam, krok 0x14c B (332)
uVar1 = FUN_0071dc00(*(p2+0x74));      // FPS z indeksu fps w polu +0x74
uVar6 = (cVar7 && !cVar5) ? *(u16*)(p2+0xb8) : uVar1;  // alternatywny FPS (+0xb8)
*(p5+0x24) = uVar1;                    // -> bufor: KLATKAŻ nagrywania (record fps)
*(p5+0x28) = uVar6;                    // -> bufor: alternatywny FPS (ujęcie S&Q)
```

Kluczowa funkcja pomocnicza — **POTWIERDZONE, że to tablica klatkażu**:

```c
FUN_0071dc00(idx):   // @ ELF 0x70dc00
    if (idx < 10) return fps_table[idx];   // fps_table @ ELF 0xaa6334
    else          return 30;               // 0x1e
// fps_table = { 24, 24, 25, 30, 50, 60, 100, 120, 200, 240 }  <- odczytane z bajtów pliku
```

`{24,25,30,50,60}` to standardowe klatkaże wideo; `{100,120,200,240}` to tryby S&Q
(high-frame-rate). Domyślne `30` dla indeksu ≥ 10.

**Znaczenie (poprawione):** `SetBaseRecBufInitParam` wypełnia **pola klatkażu**
`BaseRecBufferInitParam` (`+0x24` = fps nagrywania, `+0x28` = alternatywny/S&Q fps ujęcia),
wybierając je z tablicy `MovieRecConvParam` (pole `+0x74` = indeks fps; `+0xb8` = alternatywny
fps u16) i flag z `RecLineInfo`. **Ta funkcja NIE ustawia wysokości/geometrii obrazu.**
Geometria (wysokość) jest składana w wywołującym `FUN_003e4628` z pól **obiektu konfiguracji
w runtime** (`*(this+0x14)`: m.in. +0xa0, +0xb0, +0x150, +0x290, +0x30), przez
`operator_new(0x1110)` + `FUN_0058ce9c(obj, 0xd, ...)` — czyli wartości wysokości **nie są
statyczną tablicą**, lecz zależą od stanu runtime (stąd potrzeba emulatora do ich odczytu).

**Weryfikacja emulacyjna (POTWIERDZONE wykonaniem):** `virtual-camera-lab/unicorn_harness.py`
ładuje realny `libmpr.so` do Unicorn i uruchamia obie funkcje. Wyniki zgodne z pseudokodem:
`FUN_0071dc00(0..9)` → `{24,24,25,30,50,60,100,120,200,240}`, `(≥10)` → 30;
`SetBaseRecBufInitParam`: (fps_idx=3, bez flag) → `+0x24=30, +0x28=30`;
(fps_idx=0, flag7=1, flag5=0, alt=120) → `+0x24=24, +0x28=120` (record 24p / ujęcie 120 S&Q);
(flag5=1) → alternatywny maskowany do record.

## 4a. `senser_*` w `libObj.so` = cykl życia, NIE geometria — POTWIERDZONE (dekompilacja)

Dekompilacja `senser_init` (@`0x8385bc`), `senser_sus` (@`0x838650`), `senser_res` (@`0x8386cc`)
w `libObj.so`:
- To **zarządzanie cyklem życia** podsystemu „senser": `init` / `sus` = suspend / `res` = **resume**
  (nie „resolution"!). `senser_res(8)` na zdarzeniu wznowienia reinicjalizuje i woła
  `sens_adjCmd_init`; `senser_sus` sygnalizuje semafory i `sens_adjCmd_exit`.
- **Nie zawierają** wymiarów ani konfiguracji odczytu — delegują do `sens_adjCmd_*` i `FUN_0083913x`.

**Korekta nazewnictwa (ważna):** `senser_res` to *resume*, nie *resolution*. Zgodnie z ostrzeżeniem
briefu: nazwa nie przesądza funkcji. Geometria odczytu sensora leży w `av-cam.bin` (tablice z §2)
i ścieżce `sens_adjCmd`/sterownika, nie w tych wrapperach `libObj`.

## 5. Architektura scenariuszy = OSAL/UIPC — POTWIERDZONE

- `scenario/*.so` eksportują `scenario_run(argc,argv)`, zależą od **`libosal_uipc.so`** i wołają
  **`osal_snd_sync_direct`**; `AVBB_SCN_START_VIDEO` dodatkowo `dataflowInfraFramework.so`
  (`DataflowInfraReceiver::ReceiveASync`).
- `CAMERA_SCN_MOVIE_REC_START::scenario_run` @ `0x7ac` (Thumb): przygotowuje ramkę logu
  (`cam_scn_ulogio_frm`), zapisuje stałą **`0xfffd00dc`** (identyfikator w rodzinie `0x00dc….`,
  strona RTOS wg analizy ZV-E10) i wywołuje `cam_set_mv_rec_ulogio_record_1byte(...)`.

**Wniosek:** tor jest **sterowany komunikatami OSAL/UIPC**, nie bezpośrednimi wywołaniami między
komponentami — emulator musi modelować magistralę UIPC (osobny dokument planu).

## Powtórzenie

```sh
GHIDRA_HEADLESS_MAXMEM=8G \
/opt/homebrew/Cellar/ghidra/12.2/libexec/support/analyzeHeadless <proj> mpr \
  -import <record-15>/lib/libmpr.so -scriptPath <scripts> \
  -postScript DecompileFuncs.java out.c SetMovieRecMode SetBaseRecBufInitParam
```
(Skrypt `DecompileFuncs.java` — GhidraScript w Javie; Ghidra 12.2 nie ma już Jythona, skrypty
`.py` wymagają PyGhidra.)
