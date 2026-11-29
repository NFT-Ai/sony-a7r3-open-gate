# A7R III — Open Gate: wykonalność i co dalej (2026-11-29)

Dokument odpowiada wprost na pytanie „jak włączyć Open Gate i zrobić to na aparacie?".
**Uczciwy stan: jeszcze nie wiadomo, czy jest to możliwe na A7R III, i nie ma gotowego,
bezpiecznego przepisu.** Poniżej co jest potwierdzone, czego brakuje, i jaka jest najbezpieczniejsza
droga do odpowiedzi — bez ryzyka uszkodzenia aparatu.

## Werdykt w jednym akapicie
Geometria Open Gate 3:2 **istnieje w firmware A7R III** (tablica trybów wideo i pełny odczyt sensora
7952×5304 — [VIDEO-PIPELINE-DECOMPILATION.md](VIDEO-PIPELINE-DECOMPILATION.md)). To dobra wiadomość,
ale **nie dowód**, że da się nagrywać Open Gate stabilnie. Najbliższa publiczna próba (A7 III, inny
model) uzyskała pełną wysokość obrazu, lecz aparat **restartował się** z powodu timingu odczytu.
A7R III ma **inny, większy sensor (42 MP)** i firmware 3.10 — adresów/rejestrów z A7 III/A7S III/
ZV-E10 **nie wolno kopiować**. Dlatego dziś nie ma odpowiedzialnego „kliknij, by włączyć".

## Co jest POTWIERDZONE (na naszych binariach)
- Wpisy wideo 3:2: 4K `3240×2160` (padded `3264`), FHD `1620×1080` (padded `1664`) — `av-cam.bin`.
- Pełny odczyt sensora 3:2 `7952×5304` zdefiniowany w geometrii sensora.
- Wysokość bufora nagrywania jest **sterowana tablicami** (`MovieRecConvParam`), nie zahardkodowana.
- Tor jest **komunikatowy** (OSAL/UIPC) — zmiana trybu idzie komunikatem, nie prostym zapisem.

## Czego BRAKUJE do odpowiedzi „czy zadziała"
1. Czy tryb 3:2 jest **wystawialny** (filtr `flag`/lista trybów) — do ustalenia (xref w `av-cam.bin`).
2. Czy **timing odczytu** pełnej wysokości mieści się w budżecie klatki wideo (najtwardszy limit).
3. Czy **enkoder** (`vcd_firmware.bin`) przyjmie tę rozdzielczość/klatkaż (i osobno: 10-bit).
4. Jaki **komunikat OSAL/UIPC** ustawia tryb (id `0x00dc…`) — potrzebny do jakiegokolwiek testu.

## Najbezpieczniejsza droga do „włączenia" (kolejność)
Zasada: **najpierw emulator i analiza, dopiero potem — i tylko jeśli — odwracalny test na sprzęcie.**

1. **Dokończyć analizę offline** (trwa): xref tablicy trybów (H1), pola timingu w `MovieRecConvParam`
   (H2), profile enkodera (H3), sterownik sensora (`senser_res`).
2. **Emulator komponentowy** ([EMULATOR-IMPLEMENTATION-PLAN.md](EMULATOR-IMPLEMENTATION-PLAN.md)):
   uruchomić `SetMovieRecMode`/`SetBaseRecBufInitParam` z realnymi tablicami, zmierzyć parametry
   bufora dla trybu 3:2 vs 16:9. To pokaże, czy ścieżka danych jest spójna — **bez dotykania aparatu**.
3. **Dopiero po tym** — projekt **odwracalnego** eksperymentu na aparacie:
   - **Dostęp: tryb serwisowy (senser)**, nie updater — firmware A7R III jest **podpisane**, więc
     wgranie zmodyfikowanego firmware przez updater jest zablokowane (PMCA-RE README). Realna droga
     to wstrzyknięcie w locie przez funkcje serwisowe (rodzina `jiritsu`/`libJit.so`), jak w kitach
     A7 III — ale z adresami/wartościami **wyprowadzonymi dla 7RM3/3.10**, nie skopiowanymi.
   - **Odwracalność:** każdy test musi weryfikować oryginalne bajty przed zmianą, działać tylko w
     RAM/na czas sesji i mieć krok „putback" + reset (wyjęcie baterii). Zgodnie z inheritowanymi
     kitami: zmiana nie może być trwała.
   - **Dowód sukcesu:** porównanie pola widzenia z fotografią pełnoklatkową + analiza realnego
     bitstreamu, nie sam nagłówek MP4.

## Czego NIE zrobię automatycznie (i dlaczego)
- **Nie wykonam fizycznej modyfikacji/flashowania aparatu** ani kroków w trybie serwisowym w Twoim
  imieniu. To działanie **nieodwracalne i ryzykowne** (możliwe zablokowanie aparatu), a wykonalność
  nie jest udowodniona. Fizyczne kroki wymagają Twojej decyzji i rąk (USB, bateria, karta).
- Nie przeniosę adresów/rejestrów z innego modelu na A7R III „na wiarę" — to główna droga do brick.

## Co możesz zrobić po przebudzeniu (decyzje)
- **Opcja bezpieczna (zalecana):** dać zielone światło na dokończenie analizy + prototyp emulatora.
  Wtedy ocenimy H1–H3 pomiarowo i dopiero zdecydujemy o teście sprzętowym.
- **Opcja testu sprzętowego:** jeśli zechcesz iść na aparat, przygotuję **jawnie gated, odwracalny**
  plan testu dla dokładnej wersji 3.10 (dostęp przez tryb serwisowy), z krokiem putback i kryterium
  dowodu — ale uruchomienie na aparacie wykonujesz Ty, świadomie akceptując ryzyko.

## Stan
Open Gate na A7R III: **niepotwierdzony, niewykonany**. Aparat nietknięty, obraz `nflasha`
niezmodyfikowany. Cała wiedza powyżej pochodzi z analizy offline kopii plików.
