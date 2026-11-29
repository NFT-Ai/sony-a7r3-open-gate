# ETAP 4 — próba obalenia wniosku z ETAP 3: bypass, HYBRID/15:9, enkoder — 2026-11-29

Cel: **sfalsyfikować** wniosek z [ETAP3](ETAP3-ASPEKT-WIDEO-VS-STILL.md) (wideo nie ma 3:2).
Szukamy obejścia na trzech frontach: (1) oś *rozdzielczości* wideo niezależnie od osi aspektu,
(2) co naprawdę robią `HYBRID`/`15:9`, (3) czy enkoder jest ogranicznikiem. Metoda jak w
nauce: próbujemy wykazać, że da się, a nie że się nie da.

Odtwarzalne: [`scripts/verify_etap4.py`](../scripts/verify_etap4.py) (**5/5 PASS**),
`libmpr.so` SHA-256 `cc79c1c…6195a12`. Aparat nietknięty; firmware niemodyfikowany.

---

## 1. Oś rozdzielczości wideo — też bez 3:2 — POTWIERDZONE

`MprLibCore::GetPictureSize(MPR::VResolution, u16* w, u16* h)` @ `0x860364` mapuje enum
rozdzielczości wideo na wymiary. To tablica skoków `tbb` ograniczona do **13 rozdzielczości**
(`cmp r0, 0xc; bhi → "invalid resolution"`). Prześledzone wymiary:

| VResolution | W×H | aspekt |
|---|---|---|
| 1280×720 | 1.778 | 16:9 |
| 1440×1080 | 1.333 | 4:3 |
| 1920×1080 | 1.778 | 16:9 |
| **3840×2160** | 1.778 | **16:9 (max)** |
| 720×576 | 1.25 | 5:4 (PAL SD) |
| 720×480 | 1.5 | SD NTSC (anamorf.) |
| 640×480 | 1.333 | 4:3 |
| 800×480 | 1.667 | 15:9 |
| 640×360 | 1.778 | 16:9 |
| 480×270 | 1.778 | 16:9 |

**Maksymalna rozdzielczość wideo to 3840×2160 (4K 16:9).** Wyższe aspekty (4:3, 5:4, 15:9)
istnieją **tylko** w rozdzielczościach legacy/SD. Co istotne: **kodowania `mov.w` dla 2560
(wysokość 4K 3:2) i 2880 (wysokość 4K 4:3) są NIEOBECNE** w tej funkcji — mimo że tablica
sensora w `av-cam.bin` (ETAP 2) zawiera `3840×2560` (4K 3:2) i `3840×2880` (4K 4:3). **Wideo
API nigdy ich nie wystawia.** Oś rozdzielczości potwierdza więc oś aspektu: brak 3:2 wysokiej
rozdzielczości w torze wideo.

---

## 2. `HYBRID` i `15:9` — nie są furtką — POTWIERDZONE (przez ograniczenie)

Nie trzeba w pełni dekodować `HYBRID`, by go ograniczyć. Niezależnie, czym jest:
- `GetPictureAspectForCodecDrv` (ETAP 3 F3) mapuje **tylko** VAspect 0 (4:3)→2 i 1 (16:9)→3;
  `HYBRID` (2) i `15:9` (3) → **0**. Do kodeka nie trafia żaden kod 3:2 ani nic specjalnego.
- `GetPictureSize` (§1) **nie ma** rozdzielczości wyższej niż 4K 16:9. `15:9` realizuje się
  jako `800×480` (legacy). Żaden z tych aspektów nie może dać wyjścia 3:2 wysokiej rozdzielczości.

Zatem `HYBRID`/`15:9` **nie stanowią obejścia** do Open Gate. (Dokładne znaczenie `HYBRID`
pozostaje NIEZWERYFIKOWANE, ale jest ograniczone powyżej do „nie-3:2-hi-res".)

---

## 3. Enkoder (`vcd_firmware.bin`) — nie jest ogranicznikiem pierwotnym — PRAWDOPODOBNE

`vcd_firmware.bin` to firmware kodeka **HEVC/H.264** (obecny m.in. łańcuch
`profile.range_extension_flag_9bit`). Jest **parametryczny** — koduje podaną mu klatkę, nie ma
sztywnej listy dozwolonych rozdzielczości jak `GetPictureSize`. Czyli enkoder **nie jest**
miejscem blokady 3:2 (blokada jest wcześniej — ETAP 3). Dwa doprecyzowania:
- **Pełny 3:2 (7952×5304 = 42 MP)** przekracza limity *poziomów* HEVC dla wideo o rząd
  wielkości (nawet Level 6/8K to ~35 MP/klatkę) — fizycznie niewykonalne jako strumień wideo.
- **4K 3:2 (3840×2560 = 9,8 MP)** mieści się wymiarowo w zasięgu kodeka, ale **nie jest
  wystawiane wyżej** (§1), więc i tak nie dociera do enkodera.

(Pełna weryfikacja limitów poziomu enkodera z `vcd_firmware.bin` — NIEZWERYFIKOWANE, osobny blob.)

---

## 4. Pozostała realna furtka: ścieżka serwisowa/senser (do ETAP 5)

Jedyne nieobalone obejście to **ścieżka niestandardowa omijająca `VAspect`/`GetPictureSize`**:
bezpośrednie programowanie rejestrów sensora przez akcesory z [ETAP2 §3](ETAP2-STRUKTURY-GEOMETRII.md)
(`0x637b15f8`, adresowanie względem bazy) w trybie serwisowym/test (`senser`, libsencore:
`LoadSenserModeAdj`, `SetSenserModeNormal`, `AdjustControlFunc`). To mogłoby ustawić odczyt 3:2,
ale **nie dowodzi**, że powstanie z tego strumień wideo (tor enkodera nadal dostaje aspekt via
`GetPictureAspectForCodecDrv`). Wymaga analizy dynamicznej — **ETAP 5**.

---

## 5. Wnioski ETAP 4

**POTWIERDZONE (5/5):**
- Oś rozdzielczości wideo (`GetPictureSize`) jest ograniczona do 13 trybów, max 4K 16:9;
  **brak 4K 3:2 (3840×2560) i 4K 4:3 (3840×2880)** mimo ich obecności w tablicy sensora.
- `HYBRID`/`15:9` nie są furtką (mapują do kodu kodeka 0; brak rozdzielczości >4K).

**Status hipotez (aktualizacja):**
- **H2/H3/H4: utrzymane jako ODRZUCONE** w standardowym torze — teraz na **obu** osiach
  (aspekt *i* rozdzielczość) oraz na wejściu enkodera.
- **H4 (enkoder): doprecyzowane** — enkoder parametryczny, nie jest blokadą; pełny 3:2 i tak
  przekracza poziomy HEVC, a 4K 3:2 nie dociera.
- **H6 (bezpieczna metoda serwisowa): jedyna otwarta ścieżka** — senser/tryb serwisowy
  (ETAP 5, dynamika).

**NIEZWERYFIKOWANE:** dokładna semantyka `HYBRID`; limity poziomu z `vcd_firmware.bin`;
wykonalność ścieżki serwisowej senser.

## Reprodukcja
```bash
python3 research/a7r3/scripts/verify_etap4.py \
  --libmpr <...>/record-15/files/lib/libmpr.so
# -> ETAP4: 5/5 checks passed
```

**Wniosek:** Próba obalenia ETAP 3 **nie powiodła się** — brak 3:2 wideo potwierdza się także
na osi rozdzielczości i na wejściu enkodera; `HYBRID`/`15:9` to nie furtka. Open Gate w
standardowym torze **pozostaje niewykonalny**. Jedyna nieobalona ścieżka to tryb serwisowy
senser (dynamika — ETAP 5). **Czekam na decyzję przed ETAPEM 5.**
