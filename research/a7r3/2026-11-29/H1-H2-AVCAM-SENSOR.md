# A7R III — H1 (lista trybów) + H2 (timing sensora) w `av-cam.bin` — 2026-11-29

Po wykluczeniu toru bufora record ([GEOMETRY-PIPELINE.md](GEOMETRY-PIPELINE.md)) atakujemy dwa
pozostałe kandydaty blokady Open Gate, oba **poza `libmpr`**, w `av-cam.bin`:
H1 — kto buduje listę wystawianych trybów; H2 — odczyt/timing sensora dla 3:2 vs 16:9.

Tagi: **POTWIERDZONE** / **PRAWDOPODOBNE** / **NIEZWERYFIKOWANE**. Aparat nietknięty;
`av-cam.bin` tylko do odczytu, nic nie uruchamiano na sprzęcie.

## 0. Przełom: format i baza `av-cam.bin` — POTWIERDZONE

Wcześniej nie dało się robić xref w `av-cam.bin` (brak znanej bazy). Teraz zdekodowany nagłówek:

| plik | wartość | znaczenie |
|---|---|---|
| `0x00` | `0xea00000a` | ARM `b 0x30` (skok do entry) |
| `0x04` | `0x4c49524f` | magic **"ORIL"** |
| `0x0c`+ | `0x635c6044`, `0x635c6058`, … | wektory/handlery → **baza ładowania `0x635c6000`** |

Self-pointery (`0x635c6044` → plik `0x44` = `push`) potwierdzają: **obraz ładowany ciągle pod
`0x635c6000`, VA = offset_pliku + `0x635c6000`.** (Ta sama baza co w publicznej analizie ZV-E10.)
To odblokowuje wszelką dalszą analizę `av-cam.bin`.

**SHA-256 `av-cam.bin`** (record-03, 18 268 416 B): patrz `PROVENANCE`/[VIDEO-PIPELINE-DECOMPILATION.md].

## 1. H1 — tablice trybów i deskryptorów

- **Tablica geometrii trybów wideo** (z wcześniejszej analizy): plik `0x80d140` → **VA `0x63dd3140`**.
  Zawiera wpisy Open Gate 3:2 (4K `3240×2160`/`3264`, FHD `1620×1080`/`1664`) obok 16:9/4:3.
- **Tablica wskaźników deskryptorów**: plik `0x10f8378` → VA `0x646be378`, ~27 wskaźników do
  regionu `0x80dxxx`. **Uwaga:** wskazywane sloty są **zerowane** (wypełniane w runtime) — to
  tablica obiektów runtime, nie statyczne deskryptory. Statyczna treść trybów jest w tablicy
  geometrii (`0x80d140`) i tablicy pełnej geometrii (§2), nie tutaj.
- **Status H1:** builder listy trybów to **kod** (region niższych offsetów) sięgający tych struktur
  przez globalne wskaźniki. Namierzenie i analiza wymaga dekompilacji `av-cam.bin` w Ghidra przy
  bazie `0x635c6000` (w toku — patrz §3). Do tego czasu: **brak dowodu, że 3:2 jest aktywnie
  filtrowane**; równie możliwe, że menu wideo A7R III po prostu nie definiuje pozycji 3:2
  (aparat fotocentryczny, Open Gate nie był funkcją) — **NIEZWERYFIKOWANE**.

## 2. H2 — geometria i odczyt sensora

**Pełna tablica geometrii** @ plik `0x891db0` → **VA `0x63e57db0`** (u16 pary W×H). Odczytane:

| rola | W×H |
|---|---|
| **pełny odczyt 16:9** | **7952×4472** |
| **pełny odczyt 3:2** | **7952×5304** |
| 4K 16:9 | 3840×2160 |
| 4:3 | 3840×2880 |
| **3:2 (4K-class)** | **3840×2560** |
| FHD i niższe | 1920×1080, 1440×1080, 1616×1080, 1280×720, … |

**POTWIERDZONE:** sensor ma zdefiniowany **pełny odczyt 3:2 `7952×5304`** (5304 linie vs 4472 dla
16:9) oraz wyjścia 3:2. Geometria 3:2 istnieje na każdym poziomie (sensor → canvas).

**Tablica rejestrów/timingu sensora** @ plik `0x1eb5f4` → VA `0x637b15f4`: wiersze kluczowane
szerokością `7952` z sekwencjami wartości rejestrowych (konfiguracja odczytu SLVS/front-end).
To tutaj siedzi **timing** (długość linii, blanking, zegary) — najtwardszy limit H2.

**Status H2:** geometria pełnego 3:2 jest obecna; **różnica obciążenia to 5304 vs 4472 linii** na
klatkę. Czy mieści się w budżecie klatki przy 24/25/30p — rozstrzyga timing w tablicy rejestrów
(`0x637b15f4`) i sterowniku sensora. Dekodowanie sekwencji rejestrowych bez datasheet sensora jest
**NIEZWERYFIKOWANE**; wymaga albo mapy rejestrów (z analizy ZV-E10 jako wzorca, do weryfikacji),
albo pomiaru. Doświadczenie A7 III: pełna wysokość docierała, ale aparat **restartował się** —
wskazuje, że to właśnie timing jest realną barierą, nie geometria.

## 3. Dekompilacja `av-cam.bin` (Ghidra @ base 0x635c6000) — WYKONANA, wynik rozstrzygający

Import raw ARM/Thumb 18 MB przy bazie `0x635c6000` **zakończony sukcesem** (analiza Ghidra OK).
Uruchomiono xref + próbę dekompilacji konsumentów tablic. **Wynik rozstrzygający, ale negatywny
dla metody statycznej:**

- **Liczba literałów absolutnych wskazujących na tablice:** tablica trybów `0x63dd3140` → **0**,
  geometria sensora `0x63e57db0` → **0**, rejestry sensora `0x637b15f4` → **0**, początek tablicy
  trybów `0x63dd30f8` → **0**. Jedyny literał to sama tablica deskryptorów (`0x646be378`, 1×, w
  regionie danych).
- **Wniosek:** **żadna z tablic nie jest adresowana absolutnym wskaźnikiem w kodzie.** Konsumenci
  sięgają je przez **adresowanie względne (base + offset)** od wskaźników ustawianych w runtime
  (prawdopodobnie przez loader av-cam kopiujący/wiążący segmenty). Dlatego **statyczny xref
  absolutny nie może znaleźć kodu buildera listy trybów (H1) ani ścieżki timingu (H2).**
- Ref zgłoszony przez Ghidrę do `0x637b15f4` (z `0x637b15d2`) oraz kandydat „handlera" `0x637af44f`
  okazały się **danymi**, nie kodem (dekompilacja → „bad instruction data"). Auto-analiza surowego
  bloba bez sekcji/symboli nie odtwarza pełnej grafu wywołań.

**Co to oznacza dla dalszej pracy (uczciwie):** dojście do kodu buildera/timingu wymaga
**analizy dynamicznej** — emulacji inicjalizacji `av-cam.bin` (loader kopiuje segmenty i ustawia
wskaźniki bazowe; przechwycenie tych wskaźników pozwoli zlokalizować konsumentów), albo **mapy
rejestrów sensora** (do odczytania timingu wprost z tablicy `0x637b15f4`). Oba to osobne, większe
etapy. Harness Unicorn z PR #7 jest podstawą pod pierwszy wariant.

## Wniosek końcowy
- **H1:** zlokalizowano tablice trybów (`0x63dd3140`) i deskryptorów (`0x646be378`) oraz bazę
  `av-cam.bin`. **Brak dowodu aktywnego filtra 3:2.** Tablice sięgane względnie → builder-kod
  nieosiągalny statycznie; hipoteza „menu A7R III po prostu nie definiuje pozycji 3:2" pozostaje
  najprostszym wyjaśnieniem, **niezweryfikowana**.
- **H2:** pełny odczyt 3:2 `7952×5304` **istnieje** (VA `0x63e57db0`); realna bariera to **timing
  odczytu** (5304 vs 4472 linii/klatkę), fizycznie w tablicy rejestrów `0x637b15f4` — do odczytania
  potrzebna mapa rejestrów sensora lub pomiar. Zgodne z zachowaniem A7 III (restart przy pełnej
  wysokości).

Open Gate A7R III: **nadal niepotwierdzony.** Rzetelny postęp tego etapu: zdekodowano format
`av-cam.bin` (baza `0x635c6000`), zaadresowano wszystkie kluczowe tablice, **i ustalono, dlaczego
dalsze kroki wymagają analizy dynamicznej** (adresowanie względne, 0 literałów absolutnych) — to
zamyka drogę „na skróty" przez statyczny xref i wyznacza konkretny następny krok.
