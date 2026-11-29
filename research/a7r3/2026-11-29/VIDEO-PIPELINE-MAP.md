# A7R III — mapa toru wideo (plik → warstwa → symbol) — 2026-11-29

Mapa oparta na **wyodrębnionym rekordzie 15** (ext2, `/usr` głównego systemu aparatu) i symbolach
z `nm -D` (bez dekompilacji). Każda warstwa modyfikacji Open Gate opisana dla A7 IV ma tu
odpowiednik w naszym A7R III. **To mapa „gdzie szukać", nie dowód wykonalności Open Gate ani
zweryfikowane parametry rozdzielczości.** Open Gate niepotwierdzony; nie dotykano aparatu.

Źródło: `analysis/2026-11-29-nflasha/extfs/record-15/files` (751 plików, lokalnie; do repo nie
trafiają binaria ani surowe dane). record-15: 128 bibliotek, 53 binaria `/bin`, 35 scenariuszy.

## Warstwy A7 IV ↔ pliki/symbole A7R III

| Warstwa (A7 IV) | Plik w A7R III | Symbole / dowód |
|---|---|---|
| **A. Odczyt sensora** | `lib/libsencore.so`, `lib/libObj.so`, `codec/` (`av-cam.bin` w record-03) | `senser_init`, `senser_res`, `senser_sus`, `udtr_senser_exit` (libObj); `LoadSenserMode`/`SetSenserModeNormal` (libsencore, wrappery stanu) |
| **B. Przetwarzanie / bufory / skalery** | `lib/libmpr.so` | `MRecFltMgr_bni::SetBaseRecBufInitParam(RecLib_RecLineInfo*, …, BaseRecBufferInitParam*)` — inicjalizacja buforów nagrywania z **informacją o liniach** (wysokość/odczyt) |
| **C. Enkoder wideo** | `lib/libmpr.so` + `codec/vcd_firmware.bin` | `MovieEncoderIf::RecCodecType`, `RecMovieMulti::SetMovieInfo(... RecCodecType, CodecType, ProxyRecType ...)`; `vcd_firmware.bin` = firmware kodeka (5 445 340 B) |
| **D. Zapis MP4 / kontener** | `lib/libmpr.so` | `mxfIfo_CommonSequence::CnvRecModeMBtoMPR`, `AviMMgr::*`, `MovieRecorder::*` |
| **E. Wybór trybu nagrywania** | `lib/libmpr.so` | `MprIf::SetMovieRecMode(unsigned long)`, `MprIf::ClearMovieRecMode`, `MprIf::SetCreateParam_MultiMovieRec` |
| **F. Menu aparatu** | `lib/libObj.so` | widgety `GEN_*` (`GEN_Button`, `GEN_EditBox`, `ux::wgtsys::Widget`) — warstwa UI do dodania pozycji trybu |
| **Orkiestracja** | `scenario/*.so` | `CAMERA_SCN_MOVIE_REC_START.so` (→ `camera_movie_rec_mode_start.cpp`), `AVBB_SCN_START_VIDEO.so`, `AVBB_SCN_START_HDMI.so`, `CAMERA_SCN_EXTERNAL_RAW_RECORD.so` |

Scenariusze `.so` to cienkie dispatchery; logika jest w `libmpr.so`/`libObj.so`/`libsencore.so`
oraz `av-cam.bin`.

## Codec (record-15 `/codec`)
`vcd_firmware.bin` (5 445 340 B) — SHA-256 zgodny z manifestem A7 III 4.04 (wspólny kodek, patrz
[REPORT.md](REPORT.md)); dodatkowo `vcd_firmware_testing.bin`, `bni_firmware.bin`, `bnl_firmware.bin`
i odpowiadające `*_ipl.bin`. Wspólny kodek to punkt porównania, **nie** dowód 10-bit.

## Najważniejsze cele do dekompilacji (Ghidra 12.2, już skonfigurowana)
Aby przejść od nazw do **rzeczywistych parametrów** wysokości/odczytu/rozdzielczości:

1. `libmpr.so` → `MRecFltMgr_bni::SetBaseRecBufInitParam` i struktura `RecLib_RecLineInfo`
   (liczba linii, wysokość bufora nagrywania) oraz `BaseRecBufferInitParam`.
2. `libmpr.so` → `MprIf::SetMovieRecMode` / `RecMovieMulti::SetMovieInfo` (tablica trybów,
   rozdzielczości wejściowe/wyjściowe, `RecCodecType`).
3. `libObj.so` → `senser_res` i `senser_init` (konfiguracja odczytu matrycy) — powiązać z
   `av-cam.bin` (najpierw ustalić format i mapę ładowania).
4. `codec/vcd_firmware.bin` → format, architektura, obsługiwane profile (osobne pytanie 10-bit).

Dowodem Open Gate będzie dopiero porównanie pola widzenia z fotografią pełnoklatkową i analiza
realnego bitstreamu, nie sam nagłówek MP4.
