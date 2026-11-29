# A7R III: kopia nflasha i inwentarz systemu — 2026-11-29

**Wynik: wykonano lokalną kopię całego dostarczonego pliku `nflasha` i odczyt systemów FAT oraz ext2. Nie wykonano żadnego testu na aparacie ani patchowania. Open gate i zapis 10-bit na A7R III pozostają niepotwierdzone.**

## Pochodzenie i zakres

- Użytkownik potwierdził aparat **Sony A7R III / ILCE-7RM3**. W obrazie znaleziono też ciągi `ILCE-7RM3`, m.in. pod offsetami `0x87d304`, `0x9478b4`, `0x9484b8`.
- Wejście: istniejący lokalny plik `nflasha` z katalogu Sony-PMCA-RE. Sposób i kompletność pierwotnego pozyskania z aparatu nie były sprawdzane w tej sesji.
- Wielkość: **1 954 545 664 bajty**; identyfikator pierwszych 8 bajtów: `82461.00`.
- SHA-256: `6b1e4ffad41c500c677d96b895769bd2179bd86f727cf73cbb1e90dc22d609dc`.
- Kopia bajtowa została zweryfikowana ponownym odczytem; po ekstrakcji oryginał i kopia nadal mają powyższą sumę.
- Lokalny Sony-PMCA-RE pochodzi z `ma1co/Sony-PMCA-RE`, checkout `a82f5ba`. To narzędzie upstream, nie autorstwa EKIPA.TV.
- Wersja firmware widoczna w menu aparatu: **nieustalona**. `version.txt` zawiera wewnętrzne oznaczenie `37113_08.2019110603`; nie utożsamiamy go z numerem wersji w menu. Dawny `history/update.log` nie dowodzi bieżącej wersji.

To kopia dostępnego obrazu do badań, nie sprawdzony pakiet przywracania aparatu. Nie wykazano, że `nflasha` obejmuje wszystkie pamięci, kalibrację i dane potrzebne do odtworzenia. Kopia jest na tym samym komputerze co oryginał.

## Struktura obrazu

Hipoteza tablicy: od `0x20`, rekordy po 16 bajtów, little endian `<IIII>`. Pierwsze dwa pola zachowują się jak offset i rozmiar w bajtach. Znaczenia dwóch pozostałych nie ustalono. Pod `0x08` znajduje się liczba 30, zgodna z liczbą rekordów mieszczących się w nagłówku 512 B. Wszystkie zakresy są ciągłe i mieszczą się w pliku; 16 rekordów ma niezerowy rozmiar.

| Rekord | Offset | MiB | Rozpoznanie |
|---:|---:|---:|---|
| 1 | `0x00010000` | 7,9375 | FAT12; boot, kernel, initrd cramfs |
| 2 | `0x00800000` | 20 | FAT12; ustawienia, Backup.bin, DmmConfig.bin |
| 3 | `0x01C00000` | 48 | FAT12; av-cam.bin, kernel, initrd ext2 |
| 4 | `0x04C00000` | 12 | format nieustalony; prefiks CMMe |
| 5 | `0x05800000` | 60 | format nieustalony; prefiks WBI1 |
| 6 | `0x09400000` | 16 | FAT12; brak aktywnych plików w odczycie |
| 7 | `0x0A400000` | 8 | ext2; katalogi głównego systemu |
| 10 | `0x0AC00000` | 12 | FAT12; konfiguracja i pliki robocze |
| 11 | `0x0B800000` | 500 | FAT16; brak aktywnych plików w odczycie |
| 12 | `0x2AC00000` | 40 | FAT12; brak aktywnych plików w odczycie |
| 13 | `0x2D400000` | 4 | FAT12; historia aktualizacji |
| 15 | `0x2D800000` | 300 | ext2; biblioteki, kodeki, moduły |
| 16 | `0x40400000` | 140 | format nieustalony |
| 17 | `0x49000000` | 100 | FAT16; brak aktywnych plików w odczycie |
| 18 | `0x4F400000` | 20 | FAT12; pliki obiektywów |
| 23 | `0x50800000` | 2 | MBR i FAT12 od względnego offsetu 512; licencje |

Numer rekordu nie jest jeszcze formalnym dowodem numeracji urządzenia. Ciągi w `/sbin/init` z initrd wskazują m.in. `/dev/nflasha3`, `/system`, `/dev/nflasha15`, `/usr`, co wspiera tę interpretację; nie wykonano analizy przepływu kodu montowania.

Korekty wcześniejszych hipotez:

- Pierwszy napis `FAT12` znajduje się pod **`0x10036`**; pod `0x1002B` zaczyna się etykieta `NO NAME`.
- Początkowe zera nie oznaczają pustego obszaru: rekordy 7 i 15 są ext2.
- W rekordzie 3 BPB opisuje 33 310 720 B (~31,77 MiB), choć cały obszar ma 48 MiB. Zachowano cały obszar.
- Po końcu opisanych zakresów `0x50A00000` pozostaje **601 882 624 B / 574 MiB** do końca pliku `0x74800000`. Ten obszar jest zachowany w pełnej kopii; jego zawartości nie sklasyfikowano.

## Odczyt i walidacja

| Źródło | Zwykłe pliki | Wynik |
|---|---:|---|
| 10 woluminów FAT | 107 | 0 zgłoszonych błędów |
| ext2, rekord 7 | 131 | 0 błędów po obsłudze kolizji nazw |
| ext2, rekord 15 | 751 | 0 zgłoszonych błędów |
| ext2, initrd z rekordu 3 | 17 | 0 zgłoszonych błędów |
| **Razem** | **1006** | Liczba kopii plików, nie liczba unikalnych treści |

Wielkość i SHA-256 wyodrębnionych plików sprawdzono przy zapisie i ponownym odczycie. Sumy źródłowych obrazów ext2 pozostały niezmienione. 146 dowiązań zapisano jako metadane; nie tworzono dowiązań ani urządzeń na hoście i nie uruchamiano kodu aparatu.

System plików macOS nie rozróżnia tutaj wielkości liter. Pierwszy odczyt rekordu 7 ujawnił 10 kolizji, np. `libxt_dscp.so` / `libxt_DSCP.so`. Poprawiony odczyt zachowuje oba pliki, dodając do kolidującej nazwy `.__inode_N`; manifest zachowuje oryginalną ścieżkę. Wcześniejszy niepełny odczyt pozostał lokalnie jako zapis diagnostyczny i nie wchodzi do powyższej liczby.

Zachowano surowe obrazy wszystkich 16 niepustych zakresów. Cramfs z rekordu 1 oraz dane nierozpoznanych obszarów nie zostały rozpakowane. Zagnieżdżony FAT rekordu 23 został odczytany katalogowo, lecz nie wliczony do 1006 wyodrębnionych plików. Usuniętych plików ani slack space nie odzyskiwano. Pełny obraz zachowuje te bajty.

Pełne lokalne manifesty zawierają ścieżki, rozmiary, SHA-256 i błędy. [inventory.json](inventory.json) publikuje podsumowanie oraz identyfikatory wybranych binariów; surowe obrazy i prywatne dane aparatu pozostają lokalne.

## Porównanie z odziedziczonym kodem

Baza forka podczas analizy: `41b3f1236c4963728c33e1604fbb57467c6ec7e9`. `PROVENANCE.json` zachowuje pochodzenie zestawu `m3kit1_v1` i odwołania do prac upstream. Historyczne testy nie są wynikami EKIPA.TV.

**K1/K2 w tym forku dotyczą A7 III / ILCE-7M3, firmware 4.04**, mimo nazwy repozytorium. Potwierdzają to `expected_404.json`, `predictions.json` oraz `EXPECTED_MODEL` / `EXPECTED_FIRMWARE` w `m3og.py`. Nie uruchamiano tych zestawów na A7R III.

- Nasze `av-cam.bin`, `libJiritsu.so` i `libsencore.so` różnią się od sum referencyjnych zestawu A7 III.
- Nasz `codec/vcd_firmware.bin` ma 5 445 340 B i SHA-256 **`18b06ba859d7849c702b3d77c9e86c9141f29b70c0989aa036758dc8f1c09cb2`** — identyczny z sumą zapisaną w odziedziczonym manifeście A7 III 4.04. Porównano z manifestem, nie z niezależnie pobraną aktualizacją A7 III.
- `libmpr.so`, `libObj.so`, `libsencore.so` z obrazu są identyczne z wcześniej istniejącymi luźnymi kopiami użytkownika z Sony-PMCA-RE.
- Trzy powyższe biblioteki mają nagłówki ELF 32-bit little-endian ARM EABI5. Automatyczne rozpoznanie `av-cam.bin` przez `file` jako PCX jest kolizją sygnatur i nie podstawą do traktowania firmware jako grafiki.

Wspólny firmware kodeka daje konkretny punkt porównania z A7 III. Nie dowodzi możliwości 10-bit, identycznego sprzętu ani przenoszalności adresów RAM.

## Open gate i 10-bit: stan dowodów

[Arcane Lantern — A7S III](https://github.com/ArcaneLantern/a7siii-open-gate-test) opisuje wynik na **ILCE-7SM3, firmware 5.01**: pełna wysokość obrazu, HEVC 3840×2560 przy 23,976 fps, 4:2:2 10-bit. To raport autorów/testerów upstream, nie nasz pomiar. Źródło techniczne: [PORT_NOTES.md, przypięty commit](https://github.com/ArcaneLantern/a7siii-open-gate-test/blob/1ead389eef210ad71bad00aaa96512f2d104741c/PORT_NOTES.md).

Ich opis rozdziela konfigurację odczytu sensora, format danych wejściowych, bufory i skalowanie, rozmiar wyjścia oraz encoder/recorder i podgląd. Kolejne testy korygowały błędne założenia o rejestrach, timingu i formacie danych; sama zmiana rozdzielczości pliku nie wystarczała do pełnego obrazu.

A7S III już fabrycznie ma [zapis 10-bit według Sony](https://support.d-imaging.sony.co.jp/support/ilc/hevc/01/en/index.html). Dlatego ten port nie stanowi dowodu dodania enkodowania 10-bit do aparatu bez takiej funkcji. [Specyfikacja A7R III](https://www.sony.com/electronics/support/e-mount-body-ilce-7rm3-series/ilce-7rm3/specifications) podaje m.in. wyjście HDMI 4:2:2 8-bit. Możliwość uzyskania rzeczywistego 10-bit w A7R III pozostaje otwarta; należy rozróżnić głębię danych sensora, przetwarzania i zakodowanego wideo.

## Następne badania offline

1. Ustalić wersję firmware aparatu i porównać wybrane pliki z odpowiadającą jej oficjalną aktualizacją.
2. Zaimportować ARM ELF `libmpr.so`, `libObj.so`, `libsencore.so` i `libJiritsu.so` do narzędzia analizy. Dla `av-cam.bin` i kodeka najpierw ustalić format, architekturę i mapę ładowania.
3. Zidentyfikować tryby pełnej wysokości sensora A7R III, ich timing, bufory, skalery oraz powiązania z kodem nagrywania. Nie kopiować adresów z A7 III/A7S III.
4. Osobno ustalić profile i formaty wejściowe kodeka: czy istnieje obsługiwana ścieżka zapisu 10-bit, a nie tylko podobna nazwa, parametr lub głębia RAW.
5. Dopiero po walidacji offline przygotować jawnie gated, odwracalny eksperyment dla dokładnego modelu i wersji. Dowodem open gate powinno być porównanie pola widzenia z fotografią i analiza prawdziwego bitstreamu, nie sam nagłówek MP4.

## Powtórzenie odczytu

Z katalogu głównego repozytorium; `$HOME/Sony-PMCA-RE/nflasha` musi być tym samym lokalnym obrazem. Skrypt FAT jest celowo przypięty do jego SHA-256, a katalog docelowy musi być nowy. Zapewnić przynajmniej trzykrotność rozmiaru obrazu wolnego miejsca.

```sh
python3.15 -m venv .venv-analysis
.venv-analysis/bin/python -m pip install -r tools/offline/requirements-fat.txt
.venv-analysis/bin/python tools/offline/extract_nflasha.py "$HOME/Sony-PMCA-RE/nflasha" analysis/backup

python3.14 -m venv .venv-extfs
.venv-extfs/bin/python -m pip install -r tools/offline/requirements-extfs.txt
.venv-extfs/bin/python tools/offline/extract_extfs.py analysis/backup/partitions/record-07.bin analysis/extfs/record-07
.venv-extfs/bin/python tools/offline/extract_extfs.py analysis/backup/partitions/record-15.bin analysis/extfs/record-15
.venv-extfs/bin/python tools/offline/extract_extfs.py analysis/backup/files/record-03/initrd.img analysis/extfs/record-03-initrd
```

FAT odczytano przez pyfatfs 1.1.0; ext2 przez dissect.extfs 3.15. Dla dissect użyto Python 3.14: w lokalnym Python 3.15 zależność dissect.cstruct nie przechodziła importu (`re.Scanner`, capturing groups). Uruchomienie nie wymaga REA ani połączenia USB.

Walidacja narzędzi: 4 testy integralności kopiowania przeszły (dokładny zakres, zachowanie źródła, odmowa nadpisania i odrzucanie zakresu poza obrazem), `py_compile` dla ekstraktora ext2 oraz `git diff --check` bez błędów. Dodatkowy końcowy przebieg zweryfikował wszystkie 1006 zapisanych plików względem rozmiarów i SHA-256 manifestów oraz ponownie całe `nflasha` i jego kopię.

```sh
.venv-analysis/bin/python -m unittest discover -s tools/offline -v
```
