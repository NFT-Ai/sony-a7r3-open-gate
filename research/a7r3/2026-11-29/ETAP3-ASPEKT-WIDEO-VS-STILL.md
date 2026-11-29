# ETAP 3 — porównanie 3:2 vs 16:9 i śledzenie konsumenta aspektu — 2026-11-29

Cel: (1) porównać konfiguracje 3:2 i 16:9 pole po polu i (2) **wyśledzić konsumenta** aspektu
— kod, który *wybiera* aspekt dla nagrywania — żeby odpowiedzieć na H2 (czy tor wideo może
wybrać 3:2). Pivot z `av-cam.bin` (adresowanie względne bazy, xref niemożliwy) na `libmpr.so`,
który ma pełne symbole dynamiczne (3595) i daje się analizować xref-ami.

Każde twierdzenie odtwarzalne: [`scripts/verify_etap3.py`](../scripts/verify_etap3.py)
(**6/6 PASS**), na `libmpr.so` SHA-256 `cc79c1c…6195a12`. Adresy = ELF vaddr (= adresy `nm`).
Aparat nietknięty.

---

## 0. Przeramowanie: 3:2 pełny odczyt JEST używany — ale dla ZDJĘĆ

`7952×5304 = 42,18 MP` — to **maksymalna rozdzielczość zdjęć** A7R III (42,4 MP, matryca 3:2).
Czyli matryca fizycznie odczytuje pełne 3:2 (potwierdzone w [ETAP2](ETAP2-STRUKTURY-GEOMETRII.md)
jako kolumna 3:2 grupy pełnego odczytu). Pytanie H2 nie brzmi więc „czy sensor umie 3:2"
(umie — robi to do zdjęć), lecz **„czy tor WIDEO może wybrać ten odczyt 3:2"**.

| aspekt | zdjęcie | wideo |
|---|---|---|
| 3:2 (7952×5304, 42 MP) | **TAK** (natywny pełny odczyt) | ? (H2) |

---

## 1. Dwa osobne typy aspektu: `MPR::SAspect` (zdjęcia) vs `MPR::VAspect` (wideo)

Symbole `libmpr` ujawniają dwa **rozłączne** typy aspektu i osobne konwertery
(`MprMonCtrl::Cnv*`). To jest sedno.

### 1a. `MPR::SAspect` (zdjęcia) — **zawiera 3:2** — POTWIERDZONE
`MprMonCtrl::CnvStillAspect(MPR::SAspect)` @ `0x8561bc`:
```asm
cmp   r1, 3                 ; zakres 0..3
itet  ls
ldrls r3, [0x8561d0]        ; = 0xafacfc  (tablica 4 wskaźników na stringi)
ldrhi r0, [0x8561d4]        ; = 0xaa2f6c  ("invalid")
ldrls r0, [r3, r1, lsl 2]   ; return tablica[SAspect]
```
Tablica `0xafacfc` (4 wpisy):

| SAspect | string |
|---|---|
| 0 | `normal` |
| 1 | **`3:2`** |
| 2 | `16:9` |
| 3 | `1:1` |

### 1b. `MPR::VAspect` (wideo) — **NIE zawiera 3:2** — POTWIERDZONE
`MprMonCtrl::CnvVideoAspect(MPR::VAspect)` @ `0x857a8c` — switch po `r1`:
```asm
cmp r1, 2 / beq / bgt / cbz r1 / cmp r1,1 / cmp r1,3 / cmp r1,0xff ...
  VAspect 0   -> *0x857ac0 = 0xa8241d -> "4:3"
  VAspect 1   -> *0x857ad4 = 0xa8243d -> "16:9"
  VAspect 2   -> *0x857ac4 = 0xafb27c -> "HYBRID"
  VAspect 3   -> *0x857ac8 = 0x9a0920 -> "15:9"
  VAspect 0xff-> *0x857acc = 0xa823f9 -> "INVALID"
  default     -> *0x857ad0 = 0xa81baf -> "Unknown"
```

| VAspect | string |
|---|---|
| 0 | `4:3` |
| 1 | `16:9` |
| 2 | `HYBRID` |
| 3 | `15:9` |
| 0xff | `INVALID` |

**Wideo zna aspekty {4:3, 16:9, HYBRID, 15:9} — nie ma wśród nich 3:2.**
(Reszta toru nagrywania używa tego właśnie typu: `MprIf::SetRecAspect(VAspectParam*, ulong)`,
`FeaIf::SetRecAspect`, `MprIfMcmd::SetRecAspect` — wszystkie operują na `VAspect`, nie `SAspect`.)

---

## 2. Przekazanie aspektu do enkodera: tylko 4:3 i 16:9 — POTWIERDZONE (kluczowe dla H4)

`MprLibCore::GetPictureAspectForCodecDrv(MPR::VAspect, unsigned char*)` @ `0x860290` — funkcja,
która **mówi sterownikowi kodeka, jaki jest aspekt obrazu**. Pełne ciało (28 B):
```asm
cbz  r0, L2            ; VAspect==0 ?
cmp  r0, 1
bne  L0               ; VAspect!=1 -> else
b    L1
L2: movs r3, 2         ; VAspect 0 (4:3)  -> kod kodeka 2
    b    OUT
L1: movs r3, 3         ; VAspect 1 (16:9) -> kod kodeka 3
    b    OUT
L0: movs r3, 0         ; cokolwiek innego -> 0
OUT: strb r3, [r1]     ; *out = kod
     movs r0, 1
```
Bajty: `80 b5 00 af 10 b1 01 28 04 d1 01 e0 02 23 02 e0 03 23 00 e0 00 23 0b 70 01 20 80 bd`.
Emitowane stałe kodu kodeka to dokładnie **{2, 3, 0}** — tylko dla VAspect 0 (4:3) i 1 (16:9).
**Żadna gałąź nie wystawia aspektu 3:2 do sterownika kodeka.** `HYBRID`/`15:9` też mapują się
na 0 na tej ścieżce.

---

## 3. Porównanie 3:2 vs 16:9 pole po polu (synteza ETAP 2 + 3)

| warstwa | 16:9 | 3:2 (Open Gate) | wniosek |
|---|---|---|---|
| odczyt sensora | 7952×4472 (dla wideo) / — | 7952×5304 (**dla zdjęć**, 42 MP) | 3:2 istnieje, ale wiązane ze ścieżką zdjęć |
| bufor record (ETAP 2) | brak limitu | brak limitu | nie tu leży blokada |
| **typ aspektu wideo** | `VAspect 1` | **brak wartości** | **blokada** |
| **przekaz do kodeka** | kod 3 | **nieosiągalny** | **blokada** |

Różnica nie jest ilościowa (wysokość/pasmo) na tym poziomie — jest **jakościowa/typowa**:
tor wideo nie ma symbolu aspektu 3:2, a funkcja przekazu do kodeka nie ma dla niego gałęzi.

---

## 4. Wnioski ETAP 3

**POTWIERDZONE (bajty + odtwarzalny skrypt, 6/6):**
- Zdjęcia (`SAspect`) obejmują 3:2; wideo (`VAspect`) obejmuje {4:3, 16:9, HYBRID, 15:9} — **bez 3:2**.
- Funkcja `GetPictureAspectForCodecDrv` przekazuje do kodeka aspekt tylko dla 4:3 i 16:9;
  wszystko inne → 0. **Nie istnieje ścieżka wystawiająca 3:2 do enkodera** w standardowym torze.
- To **lokalizuje ograniczenie Open Gate**: nie w geometrii sensora (3:2 istnieje, używane do
  zdjęć) ani w buforze record (brak limitu — ETAP 2), lecz w **warstwie typu aspektu wideo i
  przekazu do kodeka** (`VAspect` / `GetPictureAspectForCodecDrv`).

**Aktualizacja statusu hipotez:**
- **H2 (3:2 dostępne dla toru wideo): ODRZUCONE w standardowym torze** — brak wartości `VAspect`
  dla 3:2; `SetRecAspect` operuje na `VAspect`.
- **H3 (programowy filtr blokujący 3:2): DOPRECYZOWANE** — nie „filtr", lecz **brak reprezentacji**.
  3:2 nie jest odrzucane przez warunek — po prostu nie istnieje jako aspekt wideo.
- **H4 (enkoder przyjmie 3:2): częściowo ODRZUCONE na wejściu** — sterownik kodeka nigdy nie
  dostaje aspektu 3:2 (`GetPictureAspectForCodecDrv` → {2,3,0}). Czy sam enkoder *fizycznie*
  przyjąłby profil 3:2, gdyby go podać — niezbadane (vcd_firmware.bin).
- **H5 (timing/pasmo): nieaktywne jako przyczyna pierwotna** — blokada występuje *wcześniej*,
  na poziomie typu aspektu; do timingu nie dochodzi.

**NIEZWERYFIKOWANE / granice:**
- Czy istnieje **niestandardowa/serwisowa** ścieżka omijająca `VAspect` (np. tryb senser,
  bezpośredni zapis rejestrów sensora z §3 ETAP 2) — nie wykluczone, nie wykazane.
- Znaczenie `HYBRID` i `15:9` (czy to furtka do nietypowych proporcji) — NIEZWERYFIKOWANE.
- Czy dodanie wartości `VAspect=3:2` wystarczyłoby (reszta toru: bufor bez limitu, sensor umie
  3:2) — to **hipoteza modyfikacji**, poza zakresem (nie modyfikujemy firmware).

## Reprodukcja
```bash
python3 research/a7r3/scripts/verify_etap3.py \
  --libmpr <...>/record-15/files/lib/libmpr.so
# -> ETAP3: 6/6 checks passed
```

**Wniosek:** Open Gate (wideo 3:2) **nie jest wykonalny w standardowym torze firmware 3.10**,
ponieważ wideo nie ma typu aspektu 3:2, a przekaz do kodeka obsługuje tylko 4:3 i 16:9 —
mimo że matryca czyta pełne 3:2 do zdjęć, a bufor nagrywania nie ma limitu geometrii. Blokada
jest **typowa (brak reprezentacji aspektu), nie geometryczna ani timingowa**. **Czekam na
decyzję przed ETAPEM 4.**
