# A7R III — gdzie ograniczana jest wysokość obrazu wideo? — 2026-11-29

Pytanie: na którym etapie **Sensor → ISP → bufor → enkoder → zapis** ograniczana jest wysokość
nagrywanego obrazu, i czy Open Gate wymaga tylko zmiany konfiguracji, czy też modyfikacji toru.
Poniżej synteza z dekompilacji ([VIDEO-PIPELINE-DECOMPILATION.md](VIDEO-PIPELINE-DECOMPILATION.md))
i wzorców z ZV-E10. **Open Gate na A7R III niepotwierdzony. Nic nie uruchamiano na aparacie.**

## Co już wiemy na pewno (POTWIERDZONE na naszych binariach)

1. **Geometria open-gate 3:2 ISTNIEJE w firmware A7R III.** Tablica trybów wideo w `av-cam.bin`
   (`0x80d140`) zawiera wpisy 3:2: 4K `3240×2160` (padded `3264×2160`) i FHD `1620×1080`
   (padded `1664`), obok 4K 16:9 `3840×2160`.
2. **Pełny odczyt sensora 3:2 ISTNIEJE.** Region geometrii sensora zawiera `7952×5304` (pełne 3:2)
   i `7952×4472` (16:9 pełnej szerokości).
3. **Wysokość bufora jest sterowana DANYMI, nie zahardkodowana.** `SetBaseRecBufInitParam`
   ustawia parametry linii bufora (`BaseRecBufferInitParam +0x24/+0x28`) z tablicy
   `MovieRecConvParam` (krok `0x14c`, pola `+0x74`/`+0xb8`) wg flag z `RecLineInfo`.
4. **Wybór trybu to przekazanie id**: `SetMovieRecMode(mode)` → `FUN_005431ba`; wymiary nie są
   w tej ścieżce, pochodzą z tablic indeksowanych id trybu.
5. **Sterowanie przez OSAL/UIPC** (komunikaty), nie bezpośrednie wywołania.

**Wniosek nadrzędny:** ograniczenie wysokości **nie wynika z braku danych geometrii** — one są.
Ogranicza je coś innego. Poniżej kandydaci, uszeregowani.

## Gdzie najpewniej jest ograniczenie (ranking hipotez)

### H1 — Ekspozycja/filtrowanie trybów (która pozycja tablicy jest wybieralna) — PRAWDOPODOBNE
Tablica `0x80d140` ma kolumnę `flag` (0/1); wiersze 3:2 i 16:9 bywają `1`, VGA/FHD-OG `0`.
Logika budowy listy trybów menu/record prawdopodobnie filtruje wpisy wg flag/warunków modelu.
Jeśli tak, open-gate 3:2 mógłby być „obecny, lecz niewystawiony". **Do potwierdzenia:** xref do
konsumenta tablicy `0x80d140` i do pola `flag` (następny krok dekompilacji `av-cam.bin`).

### H2 — Timing odczytu sensora przy klatkażu wideo — PRAWDOPODOBNE (najtwardszy limit)
Najbliższa próba (A7 III, inny model) pokazała: pełna wysokość **docierała**, ale aparat
**restartował się** — problem timingu (następna klatka startowała ~1 ms za wcześnie). Pełne 3:2
(5304 linii) ma znacznie więcej linii niż 2160 → dłuższy odczyt; przy 24/25p może nie zmieścić się
w budżecie klatki. To ograniczenie toru **sprzętowego/timingowego**, nie samej konfiguracji.
**Do potwierdzenia:** parametry timingu w `MovieRecConvParam` (`+0x74`/`+0xb8` i sąsiednie pola)
oraz rejestry odczytu w `av-cam.bin`/sensorze.

### H3 — Enkoder (`vcd_firmware.bin`) i przepustowość/bufory — NIEZWERYFIKOWANE
Enkoder musi przyjąć rozdzielczość wejściową i klatkaż. `vcd_firmware.bin` (wspólny z A7 III 4.04)
— obsługiwane profile wejścia i 10-bit to **osobne, nierozstrzygnięte** pytanie. Rozmiar bufora
(`BaseRecBufferInitParam`) skaluje się z wysokością → większe zapotrzebowanie pasma/pamięci.

### H4 — Brak ograniczenia w samej konfiguracji (gdyby H1 odpadło) — do wykluczenia
Gdyby tryb był wybieralny i timing się mieścił, open-gate mógłby działać samą zmianą danych. Mało
prawdopodobne w świetle H2 i doświadczenia A7 III, ale nie wykluczone dla **niższego** open-gate
(np. 1620×1080 3:2, mniej linii) wcześniej niż dla 4K 3:2.

## Odpowiedź na pytanie „konfiguracja czy tor sprzętowy?"

**Najpewniej oba, etapami:** sama geometria jest w danych (konfiguracja mogłaby wystawić tryb —
H1), ale stabilne nagrywanie zależy od **timingu odczytu** (H2) i **enkodera** (H3), czyli toru.
To zgadza się ze stanem A7 III: dane dało się zmienić, stabilności nie osiągnięto. Dlatego sama
zmiana jednej stałej rozdzielczości **nie wystarczy** — co podkreślał też brief.

## Następne kroki dekompilacji (konkret)

1. `av-cam.bin`: xref do tablicy `0x80d140` i pola `flag` → kto buduje listę trybów (H1).
2. `MovieRecConvParam` (krok `0x14c`): zmapować pola `+0x74`, `+0xb8` i timingowe; porównać wiersz
   16:9 (2160) z 3:2 (open-gate) — różnice w liniach/timingu (H2).
3. `senser_res`/`senser_init` (libObj) + sterownik sensora: tryby odczytu i ich timing.
4. `vcd_firmware.bin`: format i tablice profili enkodera (H3, 10-bit osobno).
5. OSAL/UIPC: komunikat ustawiający tryb (id `0x00dc…`) — potrzebny do eksperymentu i emulatora.
