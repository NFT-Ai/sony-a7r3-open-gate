# A7R III — wnioski z sesji REA (2026-11-29)

**Cel sesji:** sprawdzić przez REA, co realnie da się zrobić na tym aparacie i czy open gate
jest wykonalny. **Wynik: nie uruchomiono żadnego testu na aparacie i nie wykonano
dekompilacji.** Open gate i 10-bit na A7R III pozostają **niepotwierdzone**. Poniżej są tylko
ustalenia z analizy statycznej lokalnych kopii plików.

## Co analizowano

- Źródło: lokalne pliki wyodrębnione z obrazu `nflasha` (patrz [REPORT.md](REPORT.md)).
- Model: **ILCE-7RM3** potwierdzony ciągami w obrazie. Firmware z menu: **3.10** — wg
  dokumentu przekazania sesji [`SONY_A7RIII_FILESYSTEM_CODEX_HANDOFF.md`](../../../../SONY_A7RIII_FILESYSTEM_CODEX_HANDOFF.md)
  (Product ID `0032829330`, region `CX62001_CEC`, obiektyw `0x15a08038` fw `3.00`); w tej sesji
  REA nie wyprowadzono 3.10 niezależnie z obrazu. `version.txt` zawiera wewnętrzny znacznik
  `37113_08.2019110603` (nie utożsamiamy go z numerem z menu).
- **Krytyczne:** fizyczny aparat to A7R III **fw 3.10**, nie A7 III (ILCE-7M3) fw 4.04 z
  odziedziczonej dokumentacji. Adresów/modyfikacji między tymi modelami nie wolno przenosić.
- Platforma (z handoff, powłoka serwisowa): Linux `3.0.27_nl-rt106+`, ARMv7 Sony `CXD900X0`,
  4 rdzenie, BusyBox `ash 1.13.4`. Żywa tablica `/proc/mounts`: `nflasha7`→`/` (ext2 ro),
  `nflasha15`→`/usr` (ext2 ro), `nflasha3`→`/system`, `nflasha2`→`/setting`, `nflasha18`→`/lens`,
  `nflasha12`→`/cert`, `nflasha11`→`/log`, `nflasha10`→`/tmp`+`/etc` (vfat rw). Zgodne z
  interpretacją rekordów w [REPORT.md](REPORT.md).
- Analizowane ARM ELF (32-bit, LE): `libsencore.so`, `libJiritsu.so`, `libmpr.so`, `libObj.so`.

## Stan narzędzia REA w tym środowisku

- **Początkowo** żaden silnik dekompilacji nie był skonfigurowany (`open_binary`+`binary_overview`
  → `provider_unavailable`; brak Ghidra/IDA/Hopper/Kuna/Rizin).
- **Rozwiązane w tej sesji:** zainstalowano **Ghidra 12.2**, **Rizin 0.9.1** i **JDK 25**, oraz
  wpięto je do rejestracji MCP REA (`~/.claude.json`). Szczegóły i ścieżki:
  [ENGINES-SETUP.md](ENGINES-SETUP.md). Test headless Ghidry: `Import succeeded`.
  Narzędzia REA użyją silników **po restarcie** serwera MCP; w tej sesji dekompilację prowadzono
  bezpośrednio przez Ghidrę/Rizin (CLI).
- **Pierwsze wyniki dekompilacji** `libsencore.so` i ocena przenośności metod Open Gate z
  A7 III/A7 IV: [PORTABILITY-FROM-A7III-A7IV.md](PORTABILITY-FROM-A7III-A7IV.md).

## Ustalenia techniczne

### 1. Sterowanie sensorem — kandydaci w `libsencore.so`
W tablicy symboli/ciągach A7R III występują m.in.:
`senser_normal_mode_start`, `senser_usb_mode_start`, `LoadSenserMode`/`StoreSenserMode`/
`GetSenserMode`/`SetSenserModeNormal`, oraz polecenia diagnostyczne
`S_FULLSCAN_ONOFF`, `A_LENGTH_WIDTH`, `S_IMAGER_CURTAINMODE`, `LINEOUT_STDWIDE`,
`PANELLINE_TESTPATTERN`, zestaw `AVBB_SCN_START_HDMI*`, `IMGDSP_SET_MODE`.

To są **nazwy-kandydaci** powiązane z trybem odczytu sensora, pełnym skanem i wyjściem
obrazu — dokładnie obszar, który trzeba zrozumieć dla pełnej wysokości/open gate. **Nie
dowodzą** istnienia obsługiwanej ścieżki open gate; wymagają dekompilacji i analizy użycia
(timing, bufory, skalery), a nie samych nazw.

### 2. Mechanizm z odziedziczonego zestawu — obecny, ale nieprzeniesiony
Odziedziczony zestaw `m3kit2_v14` (`K2_open_gate/m3og.py`) celuje w **ILCE-7M3, firmware 4.04**
(`EXPECTED_MODEL`/`EXPECTED_FIRMWARE`). Działa przez wgranie biblioteki `jiritsu`
(`adj_cmd_set_file2` → `dlopen` `/tmp/jiritsu/libJit.so`) i zmianę wierszy odczytu sensora.

- Podsystem **jiritsu istnieje też na A7R III**: obraz zawiera `libJiritsu.so`
  (`jiritsu_init`, `CImJiritsu::init`, `jiritsu_cpp_logrec` itd.).
- **Ale:** adresy, `predictions.json` i założenia zestawu są przypięte do A7 III 4.04. Zestawu
  **nie uruchamiano i nie portowano** na A7R III. Kopiowanie adresów między modelami jest
  niedozwolone (inny sprzęt, inny firmware).

### 3. Open gate / 10-bit — stan dowodów bez zmian
- A7R III wg specyfikacji: wyjście HDMI **4:2:2 8-bit**. 10-bit w A7R III pozostaje otwartą
  kwestią; trzeba rozróżnić głębię danych sensora, przetwarzania i zakodowanego wideo.
- Port open gate dla A7S III **nie jest dowodem** dla A7R III — A7S III fabrycznie ma 10-bit.
- Wspólny `codec/vcd_firmware.bin` z A7 III 4.04 (identyczny SHA-256 wg manifestu) to punkt
  porównania, nie dowód przenoszalności ani 10-bit.

## Odpowiedź na pytanie „co da się zrobić na tym aparacie dzięki REA"

- **Teraz, offline:** inwentaryzować i statycznie badać biblioteki aparatu (eksporty, ciągi,
  zależności). REA nie łączy się z aparatem i niczego na nim nie zmienia.
- **Po dodaniu silnika (Ghidra 12.2+):** dekompilować `libsencore.so`/`libmpr.so`, śledzić
  funkcje trybu sensora i kodeka, mapować realne użycie szerokości/wysokości i profili.
- **Czego REA nie zrobi:** nie włączy open gate ani 10-bit i nie wykona testu na aparacie.
  Każdy test aparatu wymaga osobnego, jawnie gated i odwracalnego planu dla dokładnego
  modelu i wersji — po walidacji offline.

## Następny krok (konkret)
1. Skonfigurować Ghidra 12.2+ dla REA, otworzyć `libsencore.so`, zdekompilować
   `SetSenserModeNormal`/`LoadSenserMode` i `S_FULLSCAN_ONOFF`/`A_LENGTH_WIDTH`, ustalić xref i
   parametry (wiersze odczytu, wysokość ramki).
2. Ustalić wersję firmware z menu i porównać pliki z odpowiadającą jej oficjalną aktualizacją.
3. Dla `av-cam.bin` (prefiks `ORIL`, nagłówek ARM wektorów) najpierw ustalić format i mapę
   ładowania; potem powiązać tryby sensora z timingiem/buforami.
