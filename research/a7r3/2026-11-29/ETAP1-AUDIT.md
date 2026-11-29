# ETAP 1 — Audyt dotychczasowych badań (niezależna weryfikacja) — 2026-11-29

Niezależny audyt PR #5–#8. **Nie przyjęto opisów PR jako dowodu** — każde nośne twierdzenie
sprawdzono bezpośrednio na binariach skryptem reprodukcyjnym
[`scripts/verify_claims.py`](scripts/verify_claims.py) (**20/20 PASS**). Aparat nietknięty; pliki
tylko do odczytu.

## Sumy kontrolne (SHA-256) — POTWIERDZONE
| Plik | Rozmiar | SHA-256 | Zgodność z PR |
|---|---|---|---|
| `av-cam.bin` | 18 268 416 | `35e3ff3f931fa725928ab8c7493d4b9842e1f90c3fa7b90ab4e23274256dd800` | (nowo zapisane) |
| `libmpr.so` | 12 527 948 | `cc79c1cffb01b73fc206f2f4da7f6ae6ec5dfe322844fed6d67664fbe6195a12` | ✅ zgodne |
| `libObj.so` | 19 483 804 | `94ce6ec47c2b394aa1a4f781bfb3e9ec3337f6a2b8558fa025f42e87b2dda19b` | ✅ zgodne |
| `libsencore.so` | 337 068 | `829c782a56e724f3d414838b61efc4bea19c6733f44991aa114f0ca611bdc383` | ✅ zgodne |
| `vcd_firmware.bin` | 5 445 340 | `18b06ba859d7849c702b3d77c9e86c9141f29b70c0989aa036758dc8f1c09cb2` | ✅ zgodne |

## Tabela twierdzeń — fakt vs hipoteza

| # | Twierdzenie | Adres (VA) | Offset (plik) | Dowód | Status |
|---|---|---|---|---|---|
| C1 | Baza obrazu av-cam.bin | `0x635c6000` | `0x0` | `b 0x30` (`0xea00000a`), magic „ORIL", self-ptr `0x635c6044`→`push` @`0x44` | **POTWIERDZONE** |
| C2 | Tablica trybów wideo | `0x63dd3140` | `0x80d140` | wiersze: 1620×1080/1664 flag0, 3840×2160 flag1, **3240×2160/3264 flag1 (4K OG 3:2)** | **POTWIERDZONE** |
| C2b | Kolumna `flag` = klasa 2160p/4K, **nie** gate OG | — | — | flag=1 dla 3840×2160 **i** 3240×2160 **i** 2880×2160; flag=0 dla sub-2160 | **POTWIERDZONE (korekta wcześniejszej hipotezy)** |
| C3 | Geometria sensora 3:2 i 16:9 | `0x63e57db0` | `0x891db0` | w oknie u16 obecne: 7952, **5304 (3:2)**, 4472 (16:9) | **POTWIERDZONE** |
| C4 | Tablice sięgane **względnie** (0 literałów absolutnych) | — | — | 0× literał `0x63dd3140`, 0× `0x63e57db0` w całym pliku | **POTWIERDZONE** |
| C5 | Tablica klatkażu (fps) w libmpr | `0xaa6334` (ELF) | `0xaa6334` | `{24,24,25,30,50,60,100,120,200,240}`; literał @`0x70dc14`→`0xaa6334` | **POTWIERDZONE** |
| C6 | `SetBaseRecBufInitParam` ustawia **fps**, nie wysokość | `0x3d952c` (ELF) | `0x3d952c` | prolog `2de9f04f`; pisze `+0x24`=record fps, `+0x28`=S&Q fps (patrz PR #7, test emulacyjny) | **POTWIERDZONE (korekta)** |
| C7 | Bufor record **nie** ma limitu wysokości/aspektu | — | — | emulacja realnego `FUN_0070b00c` akceptuje 7952×5304 (stride=H>>5=165) — PR #7, `unicorn_harness.py` | **POTWIERDZONE (emulacja, reprodukowalne)** |

### Twierdzenia NIEZWERYFIKOWANE (hipotezy do dalszych etapów)
| # | Hipoteza | Status | Dlaczego nieudowodnione |
|---|---|---|---|
| H1 | firmware zawiera konfigurację pełnego odczytu 3:2 | **POTWIERDZONE częściowo** | geometria 7952×5304 istnieje (C3); pełna *konfiguracja odczytu* (rejestry) nie zdekodowana |
| H2 | konfiguracja 3:2 dostępna dla toru wideo | **NIEZWERYFIKOWANE** | brak wykazanej ścieżki danych tryb-3:2 → enkoder |
| H3 | istnieje programowy filtr blokujący 3:2 w nagrywaniu | **NIEZWERYFIKOWANE** | builder listy trybów nieosiągalny statycznie (C4); brak dowodu filtra **ani** jego braku |
| H4 | enkoder przyjmie 3:2 | **NIEZWERYFIKOWANE** | `vcd_firmware.bin` nie zbadany pod kątem profili wejścia |
| H5 | ograniczenie = timing/pasmo/sprzęt | **NIEZWERYFIKOWANE (wiodąca)** | tablica rejestrów timingu @`0x637b15f4` zlokalizowana, nie zdekodowana; 5304 vs 4472 linii |
| H6 | istnieje bezpieczna, odwracalna metoda testu bez flashowania | **NIEZWERYFIKOWANE** | tryb serwisowy (senser) to kandydat (PR #5), nie zweryfikowany praktycznie |

## Rozbieżności i korekty znalezione w audycie
1. **`SetBaseRecBufInitParam` = klatkaż, nie wysokość** — wczesne PR (#5) opisywały `+0x24/+0x28`
   jako „aktywne bajty linii / odstęp" (wysokość). Skorygowane w PR #7; audyt potwierdza: to fps.
2. **Kolumna `flag`** — wczesna hipoteza „flag wystawia/ukrywa OG" **odrzucona**: flag = klasa 4K.
3. **Baza av-cam.bin** — wcześniej nieznana (uniemożliwiała xref); teraz potwierdzona `0x635c6000`.

## Reprodukcja
```bash
python3 research/a7r3/scripts/verify_claims.py \
  --avcam  <…>/record-03/av-cam.bin \
  --libmpr <…>/record-15/files/lib/libmpr.so
# -> 20/20 checks passed
```

## Wniosek Etapu 1
Dotychczasowe wyniki są **rzetelne i niezależnie potwierdzone** w warstwie danych/binariów.
Fakty: baza av-cam.bin, tablica trybów (z wpisami OG 3:2), geometria sensora (pełne 3:2 5304),
tablica fps, semantyka `SetBaseRecBufInitParam` (fps), brak limitu w buforze record. Dwie wcześniejsze
interpretacje były błędne i zostały skorygowane (udokumentowane, nie usunięte).
**Otwarte (do Etapów 2–6):** czy 3:2 jest realnie wybieralne dla wideo (H2/H3) i czy timing/enkoder
to utrzymają (H4/H5) — oba wymagają analizy dynamicznej (av-cam init) lub mapy rejestrów sensora.

**Czekam na decyzję przed przejściem do Etapu 2.**
