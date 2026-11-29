# Przenośność Open Gate z A7 III / A7 IV na A7R III — ocena (2026-11-29)

**Pytanie:** czy metody Open Gate z innych aparatów (A7 IV custom firmware, A7 III ArcaneLantern,
A7S III / A6700 / FX30 open-gate kity) można przenieść na nasz **ILCE-7RM3, firmware 3.10**?

**Krótka odpowiedź: mechanizm dostarczenia — prawdopodobnie tak; konkretne wartości (rejestry,
adresy, tablice) — nie.** Każdy parametr trzeba wyprowadzić od nowa dla sensora 42 MP i firmware
3.10. Poniżej z podziałem na to, co się przenosi, a co nie, z dowodami z naszych binariów.

> Opisy projektów upstream poniżej pochodzą z materiału przekazanego przez użytkownika i z
> publicznych repozytoriów. To **nie są** nasze wyniki ani zweryfikowane pomiary.

## 1. Co blokuje bezpośrednie skopiowanie

### A. Inny sensor — to jest najważniejsze
- **A7 III = sensor 24 MP (IMX410).** Rejestry `0x0728–0x072B` opisywane w projekcie A7 III to
  **pionowy obszar odczytu IMX410**.
- **A7R III = sensor 42,4 MP BSI (Exmor R), inny układ.** Pełna klatka to ok. 7952×5304, nie
  6000×4000 jak w A7 III. **Geometria odczytu, numeracja i znaczenie rejestrów są inne.**
- **Wniosek:** wartości rejestrów `0x0728–0x072B` i liczby wierszy (np. „do 4000 px", „329 vs 45
  wierszy przed obrazem" z kitów A7 III) **nie przenoszą się** na A7R III. Trzeba znaleźć
  odpowiedniki dla naszego sensora.

### B. Inny firmware
- Nasz aparat: **3.10**. Projekty A7 III/kit: **4.04** (inny model). Odziedziczony `m3kit2_v14`
  ma `EXPECTED_FIRMWARE = "4.04"`. Adresy RAM/offsety plików różnią się między wersjami i modelami
  — kopiowanie jest niedozwolone (zob. `AGENTS.md`).

### C. Nawet u źródła nie ma gotowego, stabilnego Open Gate
- Raporty A7 III (ArcaneLantern): obraz pełnej wysokości pojawiał się na chwilę, po czym
  **aparat się restartował** (problem timingu toru obrazowego). To dowód częściowej kontroli,
  **nie** działającego Open Gate. Nie ma skończonego przepisu do skopiowania nawet dla A7 III.

## 2. Co prawdopodobnie się przenosi (mechanizm, nie wartości)

Mechanizm „wgraj bibliotekę serwisową i podmień parametry w locie" **jest obecny na A7R III**:

- `libJiritsu.so` istnieje w naszym obrazie (`jiritsu_init`, `CImJiritsu::init`, `jiritsu_logrec`).
- Ścieżka `/tmp/jiritsu/libJit.so` i polecenie `adj_cmd_set_file2` → `dlopen` to ta sama rodzina
  funkcji serwisowych, której używa kit A7 III.
- Warstwy do modyfikacji opisane dla A7 IV (odczyt sensora → przetwarzanie → enkoder → zapis MP4
  → menu) odpowiadają podsystemom, które u nas istnieją: `av-cam.bin`, `libsencore.so`,
  `libmpr.so`, `codec/vcd_firmware.bin`.

To oznacza, że **droga wstrzyknięcia** jest realistyczna do zbadania. Same **adresy i tablice**
są do wyprowadzenia dla 7RM3/3.10.

## 3. Dowody z dekompilacji naszych binariów (Ghidra 12.2 / rizin 0.9.1)

Silnik analizy skonfigurowano w tej sesji (patrz [ENGINES-SETUP.md](ENGINES-SETUP.md)).
Pierwsze odczyty z `libsencore.so` (A7R III):

| Funkcja | Offset (ELF) | Rozmiar | Obserwacja |
|---|---|---:|---|
| `senser_normal_mode_start` | `0x0000f3e4` | 36 B | start trybu |
| `senser_usb_mode_start` | `0x0000f3b4` | 48 B | start trybu USB/serwis |
| `LoadSenserMode` | `0x000174ec` | 104 B | odczyt trybu |
| `LoadSenserModeAdj` | `0x000174d0` | 28 B | wariant adj |
| `StoreSenserMode` | `0x00017554` | 60 B | zapis + log przez Jiritsu (`CHECK_MTS`), deleguje do `fcn.000173e4` |
| `GetSenserMode` | `0x00017590` | 16 B | getter |
| `SetSenserModeNormal` | `0x000175a0` | 20 B | **tylko zapisuje 0 do globalnej zmiennej** (flaga „normal") |

**Kluczowy wniosek:** te funkcje to **cienkie wrappery stanu/logowania**, a nie kod zapisujący
wiersze odczytu sensora. `SetSenserModeNormal` ustawia flagę; `StoreSenserMode` loguje i deleguje.
Nazwy z poprzedniego raportu (`S_FULLSCAN_ONOFF`, `A_LENGTH_WIDTH`, `S_IMAGER_CURTAINMODE`,
`LINEOUT_STDWIDE`) to **polecenia diagnostyczne/ciągi**, też punkty startu — nie dowód ścieżki
Open Gate. Rzeczywista geometria odczytu i timing są poza tymi wrapperami, najpewniej w
`av-cam.bin` (różni się od A7 III wg [REPORT.md](REPORT.md)).

## 4. Plan na A7R III (bez przenoszenia adresów)

1. **Sensor:** ustalić dokładny układ sensora 7RM3 i jego tablice trybów/rejestrów odczytu
   pionowego — odpowiednik tego, czym `0x0728–0x072B` jest dla IMX410. Źródło: `av-cam.bin`
   (najpierw format i mapa ładowania) oraz sterownik sensora.
2. **Tor obrazowy:** powiązać tryb sensora z buforami, skalerami i timingiem (restart w A7 III
   był problemem timingu — ten sam ryzykowny punkt u nas).
3. **Enkoder/zapis:** osobno ustalić obsługiwane formaty wejścia/wyjścia i tablice rozdzielczości
   w `vcd_firmware.bin`/`libmpr.so`; 10-bit pozostaje osobnym, niepotwierdzonym pytaniem.
4. **Dostarczenie:** mechanizm Jiritsu/`libJit.so` jako odwracalny, jawnie gated eksperyment —
   dopiero po walidacji offline, z weryfikacją oryginalnych bajtów przed zmianą.
5. **Dowód:** Open Gate uznajemy za potwierdzony dopiero przy porównaniu pola widzenia z
   fotografią pełnoklatkową i analizie realnego bitstreamu, nie po samym nagłówku MP4.

**Stan: Open Gate na A7R III niepotwierdzony. Nie uruchomiono niczego na aparacie.**
