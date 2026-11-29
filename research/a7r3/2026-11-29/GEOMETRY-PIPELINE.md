# A7R III — ścieżka geometrii obrazu: dekompilacja + emulacja — 2026-11-29

Kolejny etap po [H1-H2-OPEN-GATE.md](H1-H2-OPEN-GATE.md). Cel: uruchomić w Unicorn ścieżkę
konfiguracji geometrii (`FUN_003e4628` i funkcje, które woła), ustalić, **które pola obiektu
konfiguracji runtime `*(this+0x14)` to szerokość i wysokość**, i sprawdzić, **czy firmware nakłada
limit wysokości/aspektu** blokujący Open Gate na poziomie bufora nagrywania.

Tagi: **POTWIERDZONE** (kod/wykonanie), **PRAWDOPODOBNE**, **NIEZWERYFIKOWANE**.
Adresy ELF = offsety plikowe; **Ghidra = ELF + 0x10000**. Aparat nietknięty; uruchamiano wyłącznie
wycięte funkcje `libmpr.so` w emulatorze z kontrolowanym wejściem.

> **Uwaga metodologiczna (słusznie podniesiona w zadaniu):** samo podstawienie syntetycznych
> wartości do emulatora **nie dowodzi**, że aparat nagra Open Gate. Dlatego: (1) mapowanie pól
> wyprowadzamy z **dekompilacji realnego kodu** (nie zgadujemy), (2) geometrie testowe to
> **autentyczne wymiary z `av-cam.bin`** (4K 16:9 `3840×2160`, 4K 3:2 `3240×2160`, pełny odczyt
> 3:2 `7952×5304`), (3) wynik czytamy jako „czy *ten etap* ma limit", a nie „czy cały aparat
> potrafi Open Gate". Limit sensora/timingu i wystawiania trybów to osobne, otwarte pytania.

## 1. Mapowanie pól geometrii — POTWIERDZONE (dekompilacja)

`FUN_003e4628` (@ ELF `0x3d4628`) kopiuje pary pól z obiektu konfiguracji `cfg = *(this+0x14)`:

| cfg offset | rola (wyprowadzona z użycia) |
|---|---|
| `+0xa0` | **szerokość W0** (płaszczyzna 0) |
| `+0xa8` | **wysokość H0** (płaszczyzna 0) |
| `+0xb0` | szerokość W1 (płaszczyzna 1 / padded) |
| `+0xb4` | wysokość H1 (płaszczyzna 1) |
| `+0x150`/`+0x154` | kolejna para (W,H) → `FUN_00585490` |
| `+0x10`/`+0x14`, `+0x290`/`+0x294`, `+0x30`/`+0x34` | dalsze pary parametrów |

Przez `FUN_0058ce9c(new(0x1110), 0xd, &pola)`: `memcpy(obj+0x30, pola, 0x48)`, a następnie
**`FUN_0070b00c(obj, W0, H0, 0xff0, W1, H1, 0xff0)`** — właściwy builder deskryptora bufora.

### Dowód, że `+0xa8` to wysokość: `FUN_0070b00c` (@ ELF `0x6fb00c`)
```c
*obj      = W0;                         // obj[0]
obj[1]    = FUN_0036838c(W0,W0,W1,H1);  // = W0 - W1  (padding szerokości)
obj[2]    = H0 >> 5;                    // wysokość / 32  (grupy linii / stride)
obj[5]=W0; obj[6]=W0-W1; obj[7]=H0>>5;
obj[0x13] = 0xff0;                      // stride cap
```
`H0` wchodzi wyłącznie jako `H0 >> 5` (liczba linii / 32) → to **wysokość**. `W0` to szerokość.
`0xff0` (4080) to limit/stride bajtów linii.

## 2. Czy jest limit wysokości/aspektu? — POTWIERDZONE: NIE (na tym etapie)

Walidatory w tej ścieżce (dekompilacja):
- `FUN_0036838c(a,b,c) = a - c` — zwykłe odejmowanie (padding), **bez porównania z limitem**.
- `FUN_00573c20(p) = *(u8*)(p+0x10)` — odczyt **flagi dostępności sprzętu** (ustawianej przez
  `FUN_0070ac60`, które otwiera urządzenie `/dev` i zawsze zwraca 0), **nie** kontrola wymiarów.
- `FUN_0070fa6c` — `switch` czytający globalną tablicę formatów; nie limituje W/H.

**Nigdzie w `FUN_003e4628 → FUN_0058ce9c → FUN_0070b00c` nie ma porównania szerokości/wysokości
z maksimum ani odrzucenia aspektu 3:2.** Wysokość jest przetwarzana liniowo (`H>>5`). To
**wynik negatywny o dużej wartości**: etap bufora nagrywania **nie jest** miejscem blokady Open Gate.

### Ważne doprecyzowanie o „wysokości" Open Gate
Wyjściowy Open Gate 4K to `3240×2160` — **ta sama wysokość 2160** co 16:9 `3840×2160`, tylko
węższy (3:2 przez mniejszą szerokość). „Wyższy" jest dopiero **odczyt matrycy**: pełne 3:2
`7952×5304` (5304 linie) vs 16:9 `7952×4472`. Różnica wysokości, która realnie obciąża tor, jest
**po stronie sensora/timingu**, nie w buforze record (który i tak jest 2160-liniowy dla 4K).

## 3. Weryfikacja emulacyjna — POTWIERDZONE (wykonanie realnego kodu)

`virtual-camera-lab/unicorn_harness.py` uruchamia **realny `FUN_0070b00c`** z autentycznymi
wymiarami z `av-cam.bin`. Źródło argumentów to pola configu `cfg+0xa0/+0xa8/+0xb0/+0xb4` (Test 4),
dokładnie jak robi `memcpy` w `FUN_0058ce9c`:

| tryb | W×H (cfg) | buf.W | buf.stride=H>>5 | odrzucony? |
|---|---|---|---|---|
| 4K 16:9 | 3840×2160 | 3840 | 67 | nie |
| 4K 3:2 OG | 3240×2160 | 3240 | 67 | nie |
| FHD 3:2 OG | 1620×1080 | 1620 | 33 | nie |
| **pełny 3:2** | **7952×5304** | 7952 | **165** | **nie** |
| 16:9 readout | 7952×4472 | 7952 | 139 | nie |

Stride = `H>>5` dla **każdej** wysokości, łącznie z pełnym 3:2 `5304` (→165), bez odrzucenia.
Builder geometrii akceptuje geometrię Open Gate i pełnoklatkową 3:2 bez limitu.

## 4. Poprawki wiarygodności emulatora (zgłoszone w zadaniu)

- **Obsługa błędów:** usunięto `except UcError: pass`. Teraz wywołanie jest „clean" tylko gdy
  emulacja osiągnie adres-wartownik powrotu **bez** `UcError` i **bez** wyczerpania budżetu
  instrukcji; każdy fault pamięci, zła instrukcja lub zapętlenie → **zgłaszany jako błąd**
  (`EmuError`). Test `test_5_bad_call_is_reported_not_silently_passed` to wymusza.
- **Resolver PLT/GOT:** harness parsuje `.rel.plt` i rozwiązuje wywołania importów (ARM veneery
  `add ip,pc; add ip,ip; ldr pc,[ip,#off]!`, też tail-calle `b.w`) po nazwie: `operator new`
  → bump-allocator, `memcpy`/`memset` → realna operacja, pozostałe importy → `return 0`. Dzięki
  temu nie wykonuje się niezrelokowany stub (GOT==0 → skok w adres 0).
- **Determinizm:** logger/urządzenia/pod-konstruktory stubowane; `FUN_0071dc00`, `FUN_0070b00c`,
  `FUN_0036838c`, `FUN_00573c20` wykonują **realny** kod.

### Czego harness NIE dowodzi
- Że sensor odczyta 5304 linie w budżecie klatki (timing — H2, poza modelem).
- Że enkoder/pasmo utrzyma tryb (H3).
- Że tryb 3:2 jest **wystawiany** w menu (H1, builder listy trybów — osobny etap).
Harness odpowiada tylko: „builder bufora nagrywania nie odrzuca geometrii Open Gate ani
pełnego 3:2 i liczy stride liniowo z wysokości".

## 5. Wnioski i następne kroki
**Zawężenie lokalizacji limitu:** skoro (a) geometria OG jest w `av-cam.bin`, (b) `flag` to klasa
4K nie gate OG, (c) bufor record nie ma limitu W/H — **ograniczenie Open Gate nie leży w torze
geometrii `libmpr`.** Pozostają dwa realne kandydaty, oba poza `libmpr`:
1. **Wystawianie trybów (H1):** builder listy trybów konsumujący tablicę `av-cam.bin` — ustalić,
   kto i wg czego wybiera wiersze (wymaga mapy wielobazowego `av-cam.bin`).
2. **Timing/odczyt sensora (H2):** 5304 vs 4472 linii przy 24/25/30p — ścieżka `sens_adjCmd`/
   sterownik, poza `libmpr`.

Open Gate na A7R III: **nadal niepotwierdzony, niewykonany.** Ten etap wyklucza tor bufora record
jako przyczynę i daje działający, wiarygodny harness gotowy do dalszych funkcji.
