# A7R III — CramFS to rootfs aktualizatora firmware (2026-11-29)

**Wynik zweryfikowany:** CramFS znaleziony przez binwalk w obrazie `nflasha` to **system plików
aktualizatora / recovery firmware**, a nie główny system aparatu. Ekstrakcja zawartości jest
**już wykonana** (wcześniejsza sesja). Open Gate nadal niepotwierdzony; nie dotykano aparatu.

## Lokalizacja i autentyczność

- Offset w obrazie: `0x2C200` (180736), rozmiar 4 354 048 B. Magic CramFS `0x28cd3d45`
  potwierdzony odczytem `nflasha` w tym offsecie.
- `file`: *Linux Compressed ROM File System, little endian, version #2, sorted_dirs,
  CRC 0x0e099ee0, 2323 blocks, 562 files* — zgodne z [ANALIZA_NFLASHA.md](../../../../ANALIZA_NFLASHA.md).
- Wyodrębniony obraz i zawartość (checkout `~/sony-a7r3-open-gate`, gałąź `a7r3-firmware-analysis`):
  `virtual-camera-lab/output/cramfs.img` oraz `…/output/cramfs/cramfs.img.extracted/0/`
  (451 plików zwykłych + katalogi).

## Czym to jest — dowody

Zawartość to środowisko aktualizacji firmware Sony, nie tor obrazowy:

- `sbin/init` — skrypt powłoki (busybox ARM w `bin/busybox`), `version.txt` = `100.101.005a`
  (wersja aktualizatora, nie numer z menu aparatu).
- **Proces aktualizacji „Darwin":** `usr/bin/us_darwin_firm.sh` wywołuje
  `ud_darwin_firmup.elf darwin_boo.bin darwin_core.bin` i loguje „Darwin update START/END".
- **Weryfikacja podpisu/integralności:** `etc/VerificationKey.pem` oraz `usr/bin/hash_check.sh`,
  `hash_update.sh`, `hash_drop.sh`.
- Liczne skrypty `updater_storage_*`, `usb_insmod.sh`, `mkramdsk.sh`, `prepare-usb.sh`,
  `is_valid_boot.sh`.
- Obecna jest też kopia `usr/lib/libsencore.so` (druga, obok tej z record-15 głównego systemu).

## Dlaczego to ważne dla Open Gate

- Aktualizator **weryfikuje firmware kluczem** (`VerificationKey.pem`) i sumami (`hash_check.sh`).
  To brama, która blokuje wgranie dowolnie zmodyfikowanego firmware przez normalny proces Darwin.
- Dlatego eksperymentalne metody Open Gate (A7 III/A7 IV) **omijają flashowanie** i wstrzykują
  kod w locie przez funkcje serwisowe (`jiritsu` → `/tmp/jiritsu/libJit.so` → `dlopen`), zamiast
  podmieniać podpisane partycje. Zob. [PORTABILITY-FROM-A7III-A7IV.md](PORTABILITY-FROM-A7III-A7IV.md).
- **Kod sensora/Open Gate nie jest tutaj.** Tor obrazowy to `av-cam.bin` i biblioteki z
  record-15 (`/usr`), już wyodrębnione — patrz [REPORT.md](REPORT.md).

## Stan zadań z ANALIZA_NFLASHA.md

| Zadanie | Stan |
|---|---|
| Wypakować CramFS | **Wykonane** (451 plików w `cramfs.img.extracted/0`) |
| Pełny spis plików | Częściowe — drzewo wyodrębnione; formalny manifest z SHA-256 do zrobienia |
| Skrypty startowe i konfiguracja | Zidentyfikowane: proces Darwin + weryfikacja podpisu (wyżej) |
| Pozostałe systemy plików | ext2 record-07 i record-15 oraz 10 woluminów FAT już odczytane (REPORT.md) |
| Biblioteki ARM i zależności | Rozpoczęte (libsencore/libmpr/libObj; silniki skonfigurowane) |
| Architektura uruchamiania | Updater vs główny OS rozdzielone; pełny flow boot do zrobienia |
| Emulacja | Nieuruchomiona |

## Uwaga o dwóch checkoutach
Prace binwalk/CramFS i `virtual-camera-lab` są w osobnym checkoutcie `~/sony-a7r3-open-gate`
(gałąź `a7r3-firmware-analysis`, lokalnie 14 commitów przed origin, niewypchnięte). Ten plik
jest w czystym checkoutcie `repository/`. Warto scalić te dwa strumienie, żeby uniknąć rozjazdu.
