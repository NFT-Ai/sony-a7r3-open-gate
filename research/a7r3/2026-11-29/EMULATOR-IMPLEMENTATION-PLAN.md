# A7R III — plan emulatora toru wideo — 2026-11-29

Cel: uruchamiać autentyczne komponenty firmware A7R III, aby **obserwować i zmieniać konfigurację
trybu nagrywania** (wysokość/odczyt/bufory) bez modyfikowania aparatu. Oparte na ocenie
istniejących projektów ([EMULATOR-FEASIBILITY.md](EMULATOR-FEASIBILITY.md)) i dekompilacji
([VIDEO-PIPELINE-DECOMPILATION.md](VIDEO-PIPELINE-DECOMPILATION.md)). Nie budujemy całego BIONZ X.

## Zasada: komponentowo, nie pełnosystemowo (najpierw)

Nasz cel to funkcje konfiguracyjne (`SetMovieRecMode`, `SetBaseRecBufInitParam`, `senser_res`),
a nie bootowanie całego aparatu. Dlatego **Unicorn Engine** (wykonywanie wybranych funkcji z
hookami) jest tańszy i celniejszy niż pełny QEMU. Reużywalne (oba MIT):
- `ivica00/bionz-x-research` — pythonowy silnik Unicorn ARMv7 + loader ELF + hook/`mmio_read_stubs`.
- `qn06142/zv-e10-re` — bare-metal harness „Senser" i kontrakty rejestrów tej samej generacji.
QEMU (`ma1co/qemu`, GPL-2.0) tylko jako referencja map pamięci CXD9001x, gdyby trzeba pełnego bootu.

## Etap A — środowisko uruchomieniowe komponentu (ELF)
- Załadować `libmpr.so`/`libObj.so` w Unicorn (ARM, LE). Zmapować segmenty, obsłużyć relokacje
  i GOT/PLT (stuby dla importów `libc`/`libstdc++`/`libosal_uipc`).
- Zidentyfikować brakujące zależności (lista NEEDED), zaślepić wywołania zewnętrzne stubami.
- **Test minimalny:** wywołać `MprIf::SetMovieRecMode(mode)` (@`0x892ed0`) i przechwycić argument
  oraz wywołanie `FUN_005431ba`. Kryterium: deterministyczne wejście do dyspozytora z danym id.

## Etap B — minimalne modele interfejsów sprzętowych
Tylko to, czego wymaga uruchomienie analizowanych funkcji:
- Pamięć RAM + segmenty biblioteki; globalne wskaźniki (`DAT_*`) zainicjować jako kontrolowane obiekty.
- `mmio_read_stubs` dla rejestrów odczytywanych w ścieżce (wzorzec z bionz-x-research).
- **Model magistrali OSAL/UIPC** (kluczowe — tor jest komunikatowy): przechwytywać
  `osal_snd_sync_direct`/`u_osal_snd_sync_direct`, logować `{dest_id, command_id, payload}`.
  Punkt zaczepienia: stała `0x00dc…`/`0xfffd00dc` w scenariuszach. Nie trzeba pełnego RTOS —
  wystarczy zarejestrować i zwrócić kontrolowaną odpowiedź.

## Etap C — emulacja toru wideo (obserwacja parametrów)
Środowisko umożliwiające:
- wywołanie `SetBaseRecBufInitParam(RecLineInfo*, MovieRecConvParam*, ContentType, BaseRecBufferInitParam*)`
  @`0x3e952c` z **realnymi tablicami** wyciętymi z `av-cam.bin`/bibliotek;
- przechwycenie zapisów do `BaseRecBufferInitParam +0x24/+0x28` (parametry linii bufora) dla
  różnych id trybu — bezpośredni pomiar, jak zmienia się wysokość bufora między 16:9 a 3:2;
- rejestrowanie żądań do kodeka (bez emulacji sprzętowego kodeka; FFmpeg tylko jako zastępczy
  enkoder testowy, nie model Sony).
- symulowanie odpowiedzi „sensora" przez zwracanie geometrii z tablic (7952×5304 vs 7952×4472).

## Etap D — eksperymenty Open Gate (w emulatorze, nie na aparacie)
- Podmieniać id trybu / wpisy tablic (`flag`, `MovieRecConvParam`) i porównywać wynikowe
  parametry bufora/timingu z wartościami dla trybów stockowych.
- Oddzielać **wynik symulacji** (co firmware policzyło) od **możliwości sprzętu** (czego nie
  rozstrzygnie emulator bez modelu timingu sensora — patrz H2 w
  [OPEN-GATE-CONSTRAINTS.md](OPEN-GATE-CONSTRAINTS.md)).

## Czego emulator NIE rozstrzygnie
- Rzeczywistego **timingu odczytu sensora** przy klatkażu (najtwardszy limit open-gate) — to wymaga
  albo modelu czasowego front-endu, albo testu na sprzęcie.
- Stabilności enkodera/pasma na realnym krzemie.
Emulator odpowie na: „jakie parametry firmware wylicza dla trybu X" i „czy ścieżka danych dla 3:2
jest spójna" — nie na „czy sprzęt to utrzyma bez restartu".

## Organizacja
- Kod i prototyp w `virtual-camera-lab/` (istnieje). Dokumentacja w `research/a7r3/2026-11-29/`.
- Nie dodawać dużych binariów/dumpów do Git (gitignore już to wymusza).
- Licencyjnie reużywalne bez zastrzeżeń: bionz-x-research (MIT), zv-e10-re (MIT), ma1co/qemu (GPL-2.0).
  `OpenMemories-CI` (brak licencji) — tylko jako wzorzec, re-implementować samodzielnie.
