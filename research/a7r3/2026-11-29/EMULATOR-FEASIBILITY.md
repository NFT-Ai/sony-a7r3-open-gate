# A7R III — ocena istniejących emulatorów Sony (2026-11-29)

Przegląd 6 zewnętrznych projektów pod kątem uruchamiania komponentów firmware A7R III
(ILCE-7RM3, ARMv7 Sony CXD900X0, Linux 3.0.27). Ustalenia z inspekcji kodu/metadanych repo
(nie z opisów). Tagi: **POTWIERDZONE** (widziane w kodzie/metadanych), **PRAWDOPODOBNE**,
**NIEZWERYFIKOWANE**. **Żaden projekt nie emuluje A7R III** — to punkt wyjścia, nie gotowe narzędzie.

## Podsumowanie dla decyzji

| Repo | Technika | Pokrycie A7R III | Licencja | Aktywność | Wartość dla nas |
|---|---|---|---|---|---|
| **ivica00/bionz-x-research** | QEMU + **Unicorn** (komponentowo) | brak (tylko w docs offline) | MIT | **bardzo aktywny** | **Najwyższa** — silnik Unicorn ARMv7 + hook `libmpr` |
| **ma1co/qemu** | QEMU (full-system) | brak (jest CXD90014/90045) | GPL-2.0 | uśpiony (2021) | Wysoka — modele peryferiów CXD9001x ARMv7 |
| **ma1co/OpenMemories-CI** | QEMU (CI) | brak | **brak licencji** | uśpiony (2021) | Średnia — pipeline rozpakowania firmware |
| **qn06142/zv-e10-re** | QEMU + bare-metal Senser | **ta sama generacja krzemu** | MIT | **bardzo aktywny** | **Najwyższa** — kontrakty rejestrów + Open Gate |
| **darthnut/a7rv-firmware-analysis** | analiza statyczna | inna generacja (Gen5/AArch64) | **brak licencji** | aktywny | Niska — tylko wzorce OSAL/UIPC |
| **ma1co/Sony-PMCA-RE** | narzędzie (host) | używane przez nas | MIT | stabilny | Wysoka — dostęp (senser mode) |

## A. ivica00/bionz-x-research (MIT, bardzo aktywny)
- Projekt dowodowo-dokumentacyjny + realne narzędzia: QEMU-maszyny (`hw/arm/sony_a6400.c` itd.) oraz
  **silnik Unicorn** (`src/a6400/execution/unicorn_machine.py`, `UC_ARCH_ARM`/`UC_MODE_ARM`, hooki
  `UC_HOOK_CODE/INTR/MEM`). ARMv7 Cortex-A5; mocne CXD90045/CXD90014.
- Peryferia: PL011 UART, INTC/GIC+timery, NAND, DMA, USB DWC3, kamera/sensor front-end, I2C.
- Ładowanie: zImage `0x00108000`, cramfs initramfs `0x00700000`, ATAGS `0x00103000`, `machineID 0xDA9`.
- **Robi dokładnie to, co my chcemy:** komponentowe wykonywanie z hookowaniem i walidacją wobec
  przechwyconych hooków `libmpr`. ELF tooling (`process_elf.py`, `elf_symbols.py`, `disasm_im_elf.py`).
- **A7R III**: tylko jako dane offline (mapy platform), nie jako maszyna. **Do adaptacji:** silnik
  Unicorn ARMv7, loader ELF, modele UART/INTC/timer/NAND. **Brak:** maszyny i mapy pamięci A7R III.

## B. ma1co/qemu (GPL-2.0, uśpiony 2021)
- Fork QEMU z maszynami BIONZ w `hw/arm/bionz.c`: `cxd90014`/`cxd90045` → Cortex-A5 (**ARMv7-A**),
  starsze CXD4108/4115/4132. Peryferia `bionz_*` (INTC, timery, DMA, NAND, JPEG, power-IC) z pełnymi
  mapami pamięci (CXD90014: DDR `0x80000000` 1 GB, bootrom `0xffff0000`).
- Pełnosystemowy (TCG), **bez przechwytywania userspace** — uruchamia całe firmware, nie pojedynczy
  `libmpr.so`. Najbliższy ARMv7 match (CXD9001x) jako **baza modeli peryferiów** dla maszyny A7R III.

## C. ma1co/OpenMemories-CI (brak licencji, uśpiony 2021)
- Harness CI bootujący aparaty w ma1co/qemu. Wartość: **toolchain rozpakowania firmware**
  (`archive.py` FAT/cramfs, `nand.py`, `zimage.py` unpack/patch, `kernel_patch.py`, `qemu.py`).
- **Blocker:** brak licencji = ryzyko prawne reużycia; pełnosystemowy, nie komponentowy.

## D. qn06142/zv-e10-re (MIT, bardzo aktywny) — najcenniejsze dla nas
- Fork PMCA-RE rozbudowany o emulator (`emulator/qemu/hw/arm/zve10.c`), bare-metal harness „Senser"
  i głęboką analizę `av-cam.bin`. SoC **CXD90057 + IMX284** — wg analizy ta sama generacja co A7R III.
- **OSAL/UIPC**: dwie przestrzenie ID (bus `0x00dc0000` vs command-id w komunikacie), OSAL 4.2;
  `libosal_uipc.so` potrzebne przez 166 binariów; eksporty `u_osal_snd_sync_direct` itd. — **zgodne
  z tym, co znaleźliśmy** (nasze scenariusze wołają `osal_snd_sync_direct`).
- **Sensor**: pełny łańcuch IMX284→SLVS-EC→SIF→IFMT→DFE→RdcW0 DMA z kontraktami rejestrów;
  tryb fabryczny 6048×4024 16-bit Bayer (sprzętowo zweryfikowane u nich).
- **Open Gate**: tablica profili wideo z natywnymi wpisami 3:2; aktywne prace nad patchem open-gate/UVC.
- ⚠ **To adresy ZV-E10** (av-cam @ `0x635c6000`, tablica @ `0x63e43c98`), **nie A7R III** — służą jako
  wzorzec „czego szukać", każdy VA trzeba zweryfikować na naszym `av-cam.bin`.

## E. darthnut/a7rv-firmware-analysis (brak licencji, aktywny)
- Analiza statyczna **ILCE-7RM5 (Gen5, BIONZ XR, AArch64)** — **inna generacja**, offsety nie przenoszą
  się. Ważna korekta nazewnictwa: tam `libsencore.so` = rdzeń **trybu serwisowego SENSER** (auth +
  dispatch), **nie** rdzeń sensora; brak treści o odczycie sensora/open-gate/rozdzielczościach.
- Reużywalne tylko koncepcyjnie: ABI OSAL/UIPC (ioctl `/dev/uipc`), arbitraż zasobów develop w av-cam,
  format kontenera FDAT (`89 55 46 55`).

## F. ma1co/Sony-PMCA-RE (MIT, stabilny) — warstwa dostępu
- Upstream, którego już używamy. Tryby: **updatershell** (kod w trybie aktualizacji) oraz
  **serviceshell/senser** (tryb serwisowy, najlepsza kompatybilność, wymaga libusb).
- ⚠ **Krytyczne dla A7R III (cytat z README):** firmware oparte na CXD90045/CXD90057 jest
  **kryptograficznie podpisane**; lista `updatershell/fdat/` kończy się na CXD90014 i **nie zawiera
  ILCE-7RM3**. Wniosek: ścieżka updater-shell jest dla A7R III zablokowana; realna droga to
  **tryb serwisowy (senser)** — ten sam, wokół którego D zbudował swój harness.

## Wnioski
1. **Fundament:** silnik Unicorn ARMv7 + hookowanie z **D** i **A** (oba MIT) — do komponentowego
   uruchamiania `libmpr.so`/`libsencore.so` i podglądania konfiguracji trybu/sensora.
2. **Modele peryferiów:** z **B** (ma1co/qemu, GPL-2.0, CXD9001x) jako referencja mapy pamięci.
3. **Rozpakowanie firmware:** wzorzec z **C**, ale re-implementować samodzielnie (brak licencji).
4. **Kontrakty rejestrów i Open Gate:** z **D** jako wzorzec do weryfikacji na naszych binariach.
5. **Dostęp do aparatu (gdy dojdzie do testów):** tryb serwisowy z **F**, nie updater (podpis).

**Nie budujemy emulatora od zera i nie kopiujemy adresów między modelami.** Następny krok to
dekompilacja naszych binariów (osobny dokument) i weryfikacja, które wzorce z D/A faktycznie pasują
do A7R III.
