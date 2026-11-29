# ETAP 6 — Kontrola jakości (QC) całego dochodzenia — 2026-11-29

Cel: niezależnie zweryfikować, że cały łańcuch (ETAP 1–5) jest **reprodukowalny z jednego
checkoutu**, wewnętrznie **spójny** i **bez sprzeczności**, oraz że żadne nośne twierdzenie nie
opiera się na niesprawdzonym założeniu. Aparat nietknięty; pliki tylko do odczytu.

## 1. Reprodukowalność — wszystkie weryfikatory z jednego miejsca

Suma kontrolna binariów (ponowne potwierdzenie przy QC):

| plik | SHA-256 |
|---|---|
| `av-cam.bin` | `35e3ff3f931fa725928ab8c7493d4b9842e1f90c3fa7b90ab4e23274256dd800` |
| `libmpr.so` | `cc79c1cffb01b73fc206f2f4da7f6ae6ec5dfe322844fed6d67664fbe6195a12` |

Wyniki pełnego przebiegu (ta sama gałąź, te same binaria):

| etap | skrypt | wynik |
|---|---|---|
| 1 | `verify_claims.py` | **20/20** |
| 2 | `verify_etap2.py` | **16/16** |
| 3 | `verify_etap3.py` | **6/6** |
| 4 | `verify_etap4.py` | **5/5** |
| 5 | `verify_etap5.py` | **3/3** (2/2 bez Unicorn) |
| 4/5 | harness `unittest` | **10/10 testów** |
| **razem** | | **50/50 asercji + 10/10 testów** |

```bash
pip install unicorn capstone   # dla części dynamicznej (ETAP5 D3 / harness)
AV=.../record-03/av-cam.bin ; LM=.../record-15/files/lib/libmpr.so
python3 research/a7r3/scripts/verify_claims.py --avcam $AV --libmpr $LM
python3 research/a7r3/scripts/verify_etap2.py  --avcam $AV
python3 research/a7r3/scripts/verify_etap3.py  --libmpr $LM
python3 research/a7r3/scripts/verify_etap4.py  --libmpr $LM
python3 research/a7r3/scripts/verify_etap5.py  --libmpr $LM
python3 -m unittest discover -s virtual-camera-lab/tests
```

## 2. Kontrola spójności (brak sprzeczności między etapami)

| temat | ETAP 2 | ETAP 3 | ETAP 4 | ETAP 5 | spójne? |
|---|---|---|---|---|---|
| geometria 3:2 7952×5304 istnieje | tak (kol. 3:2) | 42 MP = zdjęcia | — | — | ✅ |
| bufor record bez limitu | tak | — | — | — | ✅ |
| wideo bez aspektu 3:2 | — | VAspect bez 3:2 | brak rozdz. 3:2 | — | ✅ |
| przekaz do kodeka tylko 4:3/16:9 | — | {2,3,0} statycznie | — | {0,2,3} dynamicznie | ✅ (statyka=dynamika) |
| jedyne wejścia enkodera | — | — | — | EncOpen/EncStart | ✅ |

Statyczny odczyt bajtów `GetPictureAspectForCodecDrv` (ETAP 3: kody {2,3,0}) **zgadza się**
z dynamicznym wykonaniem w Unicorn (ETAP 5: kody {0,2,3}) — niezależne metody, ten sam wynik.

## 3. Rejestr korekt (udokumentowane, nie usunięte — zgodnie z zasadą)

| # | wcześniejsze twierdzenie | korekta | gdzie |
|---|---|---|---|
| K1 | `SetBaseRecBufInitParam` ustawia wysokość linii | ustawia **klatkaż** (fps) | ETAP 1, PR #7 |
| K2 | kolumna `flag` wystawia/ukrywa Open Gate | `flag` = klasa 4K/2160 (identyczna dla 3:2 i 16:9) | ETAP 1/2 |
| K3 | `0x637b15f4` = „tablica rejestrów timingu" | to **kod** (akcesory rejestrów sensora) | ETAP 2 |
| K4 | pytanie „czy sensor umie 3:2" | przeramowane: umie (zdjęcia 42 MP); pytanie o **wideo** | ETAP 3 |

## 4. Audyt założeń (czy coś wisi na niesprawdzonym)

| założenie | podstawa | ryzyko |
|---|---|---|
| VA = offset + 0x635c6000 (av-cam) | nagłówek `b 0x30`, „ORIL", self-ptr | niskie (zweryfikowane C1) |
| ELF vaddr = adres `nm` (libmpr) | LOAD0 p_vaddr=p_offset=0 | niskie (mapowanie w skryptach) |
| `GetPictureAspectForCodecDrv` jedynym źródłem aspektu | dekodowanie **wszystkich** BL/BLX | niskie (kompletne skanowanie) |
| brak ukrytej komendy senser | wykaz symboli dynamicznych | **średnie** (symbole mogą nie być kompletne) — zadeklarowane jako granica |
| enkoder vcd przyjąłby 3:2 gdyby podać | — | NIEZWERYFIKOWANE — zadeklarowane |

## 5. Wnioski QC

- **Reprodukowalność: potwierdzona** — 50/50 asercji + 10/10 testów z jednego checkoutu na
  binariach o potwierdzonych sumach kontrolnych.
- **Spójność: potwierdzona** — brak sprzeczności; statyka i dynamika dają ten sam wynik na
  kluczowym choke poincie.
- **Korekty: udokumentowane** (K1–K4), nic nie usunięto.
- **Granice: jawnie zadeklarowane** — ukryte komendy serwisowe i żywy sprzęt poza zakresem.

QC nie wykryło błędu podważającego werdykt. Łańcuch dowodowy jest spójny i reprodukowalny.
Przejście do [ETAP 7 — raport zbiorczy](ETAP7-RAPORT-ZBIORCZY.md).
