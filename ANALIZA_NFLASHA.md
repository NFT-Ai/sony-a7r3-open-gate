# Sony A7R III (ILCE-7RM3) — analiza obrazu `nflasha`

**Stan prac:** 29 listopada 2026  
**Projekt:** SONY VIRTUAL CAMERA LAB / Open Gate  
**Repozytorium na Macu:** `~/sony-a7r3-open-gate`  
**Gałąź robocza:** `a7r3-firmware-analysis` (według wcześniejszych danych projektu)  
**Oryginalny obraz (TYLKO ODCZYT):** `~/Sony-PMCA-RE/nflasha`  
**Docelowy dokument:** `~/Desktop/REA/a7rIII/ANALIZA_NFLASHA.md`

## 1. Cel

Odtworzyć organizację pamięci i oprogramowania aparatu Sony A7R III, znaleźć moduły odpowiedzialne za odczyt matrycy, przetwarzanie obrazu (ISP), skalowanie/kadrowanie, kodowanie wideo i konfigurację trybów nagrywania. Następnie ustalić, czy tryb Open Gate jest ograniczony przez konfigurację oprogramowania, czy przez tor sprzętowy. **Nie ma obecnie dowodu, że Open Gate można uruchomić.**

## 2. Materiał źródłowy i kontrola integralności

- Zrzut `nflasha`: **1 954 545 664 bajty** (rozmiar z wcześniejszej analizy).
- SHA-256 zapisany wcześniej: `6b1e4ffad41c500c677d96b895769bd2179bd86f727cf73cbb1e90dc22d609dc` — można zweryfikować ponownie poleceniem `shasum -a 256 ~/Sony-PMCA-RE/nflasha`.
- Pierwsze 8 bajtów obrazu: ASCII `82461.00`.
- Brak rozpoznanego standardowego MBR/GPT na początku; widoczny jest niestandardowy nagłówek i regularne rekordy.
- Analiza ma charakter **statyczny**: nie uruchamiać skryptów aktualizacyjnych ani binariów ARM z obrazu i nie zapisywać nic do aparatu.

## 3. Co odkryliśmy — kolejność i dowody

### 3.1. Sygnatury w całym zrzucie

`binwalk` 3.1.0 wykrył między innymi:

| Offset bezwzględny | Wykrycie | Status |
|---|---|---|
| `0x0002C200` | CramFS little-endian, 4 354 048 B, deklarowane 562 pliki | potwierdzony przez `file` i ekstrakcję |
| `0x0045818F` | gzip | sygnatura, zawartość jeszcze niezweryfikowana |
| `0x02DC0200` | EXT | sygnatura, wymaga weryfikacji początku woluminu |
| `0x034CD228` | Linux `3.0.27_nl-rt106+`, Sony CE Linux 8.2.5.7, kompilacja 2019-11-06 | ciąg w obrazie |
| `0x035B7250` | CPIO | sygnatura |
| `0x0A400000` | EXT | sygnatura, wymaga weryfikacji |
| `0x2D800000` | EXT | **potwierdzony EXT2 od początku tego offsetu** |

Uwaga: sama sygnatura `EXT` w raporcie Binwalk nie wyznacza jednoznacznie początku systemu plików; dla EXT standardowy superblok zaczyna się 1024 bajty od początku woluminu.

### 3.2. Środowisko aktualizacyjne CramFS

CramFS wycięto z `0x2C200` (4 354 048 bajtów) do `virtual-camera-lab/output/cramfs.img`, a następnie rozpakowano do:

`virtual-camera-lab/output/cramfs/cramfs.img.extracted/0`

W środku znaleziono m.in. `usr/bin/ud_darwin_init.elf`, `ud_darwin_firmup.elf`, `us_darwin_init.sh`, `us_darwin_firm.sh`, `execute_ufp.sh`, `insmod.sh`, `sauu`, `crypter.elf`, `ud_spirom_firmup.elf`, a także moduły `emmc.ko`, `devno.ko`, `stream.ko`, `stream2.ko`, `i2c.ko`.

`common.src` definiuje m.in.:

```sh
P2_MNT_DIR=/setting
P3_MNT_DIR=/system
P2_DEV=/dev/nflasha2
P3_DEV=/dev/nflasha3
UPDATER_STORAGE_DEV=/dev/nflasha13
```

To **definicje nazw**, nie potwierdzenie rzeczywistych granic partycji ani miejsca montowania `/dev/nflasha3`. `execute_ufp.sh` używa m.in. `/dev/nflasha1` i `/dev/nflasha2` przy aktualizacji; `insmod.sh` ładuje `emmc.ko` z parametrem `tbl=0x80000000` (znaczenie parametru wymaga zbadania).

### 3.3. Moduły eMMC i nazwy urządzeń

`strings` na `devno.ko` zwrócił:

```text
nflasha
nflashaB0
nflashaB1
dnflasha
```

`nm devno.ko` zwrócił m.in. `udif_devnodes`. **Hipoteza:** moduł opisuje węzły urządzeń. Nie potwierdzono jeszcze, jak mapują się na fizyczne obszary eMMC.

`nm emmc.ko` wykazał m.in. `emmc_blk_probe`, `emmc_blk_init`, `emmc_seq_switch_partition`, `g_wbi_devices`, `uz_emmc_lzp_part_size`. `strings emmc.ko` zawiera `emmc_load_partition_tbl`, `ptbl->n_partition`, `ptbl->partitions`, `wbi_dev->sector_st`, `wbi_dev->sector_sz` i komunikat `Invalid compressed image in LZP partition, skip register dnflasha%d`.

**Wniosek:** istnieje obsługa tablic partycji oraz szczególnych/skompresowanych partycji LZP; szczegóły formatu i przypisania urządzeń pozostają do odtworzenia. Nazwy widoczne przez `strings` nie muszą być eksportowanymi symbolami `nm`.

### 3.4. Tablica rekordów w nagłówku `nflasha`

`xxd -g 1 -l 512 ~/Sony-PMCA-RE/nflasha` ujawnił regularne 16-bajtowe rekordy od **offsetu `0x20`**, czytane jako cztery 32-bitowe liczby little-endian: `(start, size, type, param)`. Wcześniejszy skrypt zaczął od `0x10`, więc **wiersz `00` jest metadanymi nagłówka, a nie wiarygodną partycją**. Numeracja w poniższej tabeli zachowuje indeksy z tamtego skryptu (`pos = 0x10 + 16*i`) tylko dla łatwego porównania.

| Indeks roboczy | Start | Rozmiar | MiB | Typ |
|---:|---:|---:|---:|---:|
| 01 | `0x00010000` | `0x007F0000` | 7,9375 | 1 |
| 02 | `0x00800000` | `0x01400000` | 20 | 1 |
| 03 | `0x01C00000` | `0x03000000` | 48 | 1 |
| 04 | `0x04C00000` | `0x00C00000` | 12 | 0 |
| 05 | `0x05800000` | `0x03C00000` | 60 | 2 |
| 06 | `0x09400000` | `0x01000000` | 16 | 1 |
| 07 | `0x0A400000` | `0x00800000` | 8 | 0 |
| 08–09 | `0x0AC00000` | `0` | 0 | 0 |
| 10 | `0x0AC00000` | `0x00C00000` | 12 | 1 |
| 11 | `0x0B800000` | `0x1F400000` | 500 | 1 |
| 12 | `0x2AC00000` | `0x02800000` | 40 | 1 |
| 13 | `0x2D400000` | `0x00400000` | 4 | 1 |
| 14 | `0x2D800000` | `0` | 0 | 0 |
| **15** | **`0x2D800000`** | **`0x12C00000`** | **300** | **0** |
| 16 | `0x40400000` | `0x08C00000` | 140 | 0 |
| 17 | `0x49000000` | `0x06400000` | 100 | 1 |
| 18 | `0x4F400000` | `0x01400000` | 20 | 1 |
| 19–22 | `0x50800000` | `0` | 0 | 0 |
| 23 | `0x50800000` | `0x00200000` | 2 | 1 |
| 24–30 | `0x50A00000` | `0` | 0 | 0 |

**Ważne:** indeksy tabeli nie są potwierdzonymi numerami urządzeń `/dev/nflashaN`. Pole `type` nie zostało zdekodowane. Zera w rekordach mogą oznaczać puste wpisy. Ciągłość zakresów silnie wskazuje na mapę alokacji, ale format nagłówka trzeba potwierdzić przez analizę sterownika.

**Korekta wcześniejszej odpowiedzi:** podane kiedyś rozmiary 127/320/768 MiB były błędne — wynikły z niewłaściwego przeliczenia liczb szesnastkowych. W tabeli powyżej zastosowano `MiB = bajty / 1 048 576`.

### 3.5. Potwierdzony EXT2 w rekordzie 15

Dane z `xxd`:

- `0x2D800000`: początek obszaru zawiera zera.
- `0x2D800400`: początek superbloku EXT.
- `0x2D800438`: sygnatura `53 EF` (little-endian `0xEF53`).
- `file partition_15.ext`: `Linux rev 1.0 ext2 filesystem data`.
- UUID: `22ee6808-c042-4712-80f7-2a91b42a5026`.
- Wyodrębniony plik: `virtual-camera-lab/output/partitions/partition_15.ext`, **314 572 800 bajtów (300 MiB)**.
- Superblok: 51 400 i-węzłów, 204 801 bloków, `s_log_block_size=0` → blok 1024 B; deklarowany system plików ma ok. **200,00098 MiB**, czyli mniej niż 300 MiB przydzielonego obszaru. Dane superbloku można ponownie sprawdzić `dumpe2fs -h`.

`debugfs -R 'ls -l /' partition_15.ext` **zadziałał**. Katalog główny:

```text
bin
codec
kmod
lib
local
sabin
sbin
scenario
share
tool
wifi-scripts
wlan
```

Daty katalogów: 6 listopada 2019. To rozbudowany zestaw komponentów systemowych. **Nie potwierdzono jeszcze, że zawiera implementację nagrywania lub że jest głównym systemem aparatu.**

## 4. Co nam to daje

1. Możemy czytać rzeczywiste pliki systemu z obrazu, bez ingerowania w aparat.
2. Mamy punkt odniesienia do dalszego wyodrębniania partycji i porównywania ich z sygnaturami Binwalk.
3. Możemy identyfikować pliki wykonywalne, biblioteki, moduły jądra i konfiguracje związane z wideo.
4. Możemy analizować zależności pomiędzy komponentami oraz rekonstruować ścieżkę: sensor → ISP → skalowanie/crop → enkoder → zapis.
5. Samo znalezienie EXT2 **nie dowodzi** możliwości Open Gate ani możliwości modyfikacji firmware.

## 5. Instrukcja krok po kroku — co robić dalej

### Krok 0. Zabezpiecz i sprawdź pliki

```bash
cd ~/sony-a7r3-open-gate
shasum -a 256 ~/Sony-PMCA-RE/nflasha
ls -lh virtual-camera-lab/output/partitions/partition_15.ext
```

Nie zmieniaj oryginalnego `nflasha`. Wszystkie operacje wykonuj na kopiach.

### Krok 1. Zidentyfikuj katalogi EXT2 (najbliższe zadanie)

```bash
cd ~/sony-a7r3-open-gate
IMG="virtual-camera-lab/output/partitions/partition_15.ext"
DBG="$(brew --prefix e2fsprogs)/sbin/debugfs"
for DIR in bin codec scenario lib kmod sabin sbin local tool; do
  echo "========== /$DIR =========="
  "$DBG" -R "ls -l /$DIR" "$IMG" 2>/dev/null
done
```

**Gdzie szukać:** `codec` (kodeki), `scenario` (konfiguracje/scenariusze — nazwa nie dowodzi funkcji), `bin` i `sbin` (programy), `lib` (biblioteki), `kmod` (sterowniki), `local` i `tool` (konfiguracje/narzędzia). Zapisz wyniki do pliku, żeby można je było porównywać.

### Krok 2. Zrób inwentarz wszystkich plików bez uruchamiania ich

```bash
cd ~/sony-a7r3-open-gate
IMG="virtual-camera-lab/output/partitions/partition_15.ext"
DBG="$(brew --prefix e2fsprogs)/sbin/debugfs"
mkdir -p virtual-camera-lab/output/reports
"$DBG" -R 'ls -p -l /' "$IMG" > virtual-camera-lab/output/reports/partition_15_root.txt 2>&1
"$DBG" -R 'ls -l /codec' "$IMG" > virtual-camera-lab/output/reports/partition_15_codec.txt 2>&1
"$DBG" -R 'ls -l /scenario' "$IMG" > virtual-camera-lab/output/reports/partition_15_scenario.txt 2>&1
```

Dla pełnego drzewa można użyć `debugfs -R 'rdump / <katalog_docelowy>'` **wyłącznie do nowego katalogu roboczego**; najpierw sprawdź wolne miejsce i rozmiar systemu. `rdump` eksportuje pliki, nie wykonuje ich.

### Krok 3. Wyeksportuj pliki do katalogu analizy

```bash
cd ~/sony-a7r3-open-gate
IMG="virtual-camera-lab/output/partitions/partition_15.ext"
DBG="$(brew --prefix e2fsprogs)/sbin/debugfs"
OUT="virtual-camera-lab/output/partition_15_files"
mkdir -p "$OUT"
"$DBG" -R "rdump / $OUT" "$IMG"
```

Po ekstrakcji:

```bash
find "$OUT" -type f | wc -l
find "$OUT" -type f \( -name '*.so' -o -name '*.ko' -o -name '*.elf' \) | head -100
find "$OUT" -type f | grep -Ei 'sensor|movie|video|record|codec|encode|isp|crop|scale|xavc|avc|h264'
```

Jeśli `rdump` zgłosi błędy, zachowaj komunikaty; nie modyfikuj obrazu narzędziami naprawczymi.

### Krok 4. Analizuj typy plików i teksty

```bash
cd ~/sony-a7r3-open-gate
OUT="virtual-camera-lab/output/partition_15_files"
find "$OUT" -type f -print0 | xargs -0 file > virtual-camera-lab/output/reports/partition_15_filetypes.txt
# Wyszukiwanie tylko w wyeksportowanych plikach:
grep -RInaE 'XAVC|H\.264|AVC|movie|video|sensor|crop|scale|3840|2160|6000|4000' "$OUT" 2>/dev/null | head -150
```

`grep` w plikach binarnych może niewiele pokazać. W następnym etapie stosować `strings -a` dla wybranych ELF/SO i analizę ARM32 w Ghidrze, Cutterze albo radare2. Uważać na fałszywe trafienia liczb rozdzielczości.

### Krok 5. Powiąż pliki z torem wideo

Szukaj w tej kolejności:

1. Konfiguracje profili wideo: tryby 4K/Full HD, klatkaż, crop, rozmiar odczytu matrycy.
2. Biblioteki/serwisy sensora i ISP: inicjalizacja matrycy, tryby odczytu, przesyłanie klatek.
3. Interfejsy enkodera: rozdzielczości wejściowe, formaty pikseli, przepustowość, bufory.
4. Mechanizmy wyboru trybów i kontroli zgodności parametrów.
5. Zależności i wywołania pomiędzy komponentami; sprawdź, czy odpowiednie procesy działają w głównym systemie, czy w innym obszarze pamięci.

Każdy wniosek zapisuj jako **PEWNE / PRAWDOPODOBNE / NIEZWERYFIKOWANE** z nazwą pliku, offsetem/symbolem i sposobem potwierdzenia.

### Krok 6. Zweryfikuj pozostałe systemy plików

Najpierw sprawdzaj podejrzane offsety przez `xxd` i `file` na **kopii wyciętego zakresu**, zgodnie z mapą rekordów. Dla EXT szukaj `53 EF` pod offsetem `początek + 0x438`; nie zakładaj, że każda sygnatura Binwalk to początek partycji. Wyodrębniaj tylko zakresy mieszczące się w pliku źródłowym.

### Krok 7. Odtwórz format tablicy partycji z kodu

W `emmc.ko` zbadaj wywołania związane z `emmc_load_partition_tbl`, `emmc_blk_probe`, `g_wbi_devices`, `uz_emmc_lzp_part_size`, a w `devno.ko` strukturę `udif_devnodes`. Potwierdź rozmiar rekordu, semantykę pól i sposób mapowania `nflashaN`/`dnflashaN`. Nie utożsamiaj indeksu w tabeli z numerem urządzenia bez dowodu.

### Krok 8. Raport końcowy i kryterium Open Gate

Zbuduj tabelę: **plik → funkcja → dowód → powiązane tryby wideo → poziom pewności**. Dopiero po znalezieniu konkretnych ograniczeń w torze wideo można ocenić wykonalność Open Gate. Nie tworzyć ani nie wgrywać zmodyfikowanego firmware na tym etapie.

## 6. Najbliższe polecenie do wykonania

```bash
cd ~/sony-a7r3-open-gate
IMG="virtual-camera-lab/output/partitions/partition_15.ext"
DBG="$(brew --prefix e2fsprogs)/sbin/debugfs"
for DIR in bin codec scenario lib kmod; do
  echo "========== $DIR =========="
  "$DBG" -R "ls -l /$DIR" "$IMG" 2>/dev/null
done
```

**Oczekiwany wynik:** lista nazw plików w katalogach, która pozwoli wskazać konkretne binaria do analizy, zamiast zgadywać ich rolę.

## 7. Otwarte pytania

- Czy wykryte rekordy odpowiadają dokładnie urządzeniom `/dev/nflashaN`?
- Co oznaczają pola `type` i `param` oraz wpisy zerowe?
- Czy w innych partycjach znajduje się właściwy proces sterowania sensorem/ISP/enkoderem?
- Jakie ograniczenia rozdzielczości i przepustowości występują w sprzęcie?
- Czy Open Gate wymaga wyłącznie zmiany konfiguracji, czy ingerencji w binaria, a może jest niewykonalny na tym sprzęcie?

---

**Zasada bezpieczeństwa:** analiza offline; nie uruchamiać `sauu`, `crypter.elf`, `ud_darwin_firmup.elf`, `execute_ufp.sh` ani żadnych narzędzi aktualizacji z obrazu. Nie montować i nie naprawiać oryginalnego zrzutu w trybie zapisu.