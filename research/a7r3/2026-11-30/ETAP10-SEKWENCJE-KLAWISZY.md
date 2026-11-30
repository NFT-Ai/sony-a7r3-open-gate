# ETAP 10 — Ukryte sekwencje klawiszy: czy da się wejść w tryb serwisowy z przycisków?

**Data:** 2026-11-30 · **Pliki:** av-cam.bin (główny firmware), libmpr.so ·
**Aparat:** ILCE-7RM3, fw 3.10 — **nietknięty, firmware niemodyfikowany, pliki read-only.**
Metoda: analiza stringów (statyczna). Aparatu nie dotykamy.

## Pytanie
Czy istnieje **fizyczna kombinacja klawiszy** (lub sekwencja przy starcie), która wprowadza
aparat w tryb serwisowy / diagnostyczny / fabryczny — i czy taki tryb odblokowuje coś
istotnego (np. Open Gate / dodatkowe tryby wideo)?

## Co znaleziono

### 1. Tryb diagnostyczny istnieje — ale to protokół komend, nie klawisze
Rdzeń diagnostyki to **`CdCtrlIf::ExecCmd`** w głównym firmware:
```
[CDIAG][CTRLCORE]ExecCmd !! [0x%04X] mode[0x%02X] func[0x%02X]
[CDIAG][CTRLIF]EXEC CMD cmd[0x%02x] mode[%d] func[%d] prm[%d]
[CDIAG][CTRLCORE]No Support EXEC MODE!!
CDIAGER CdCtrlIf::ExecCmd(CdCtrlIf::MSG_SENS_COMMAND*)
CDIAGER CdCtrlIf::ExecSensCmd(__uint32_t, const OsalRequestPacket*, __uint32_t)
```
Wejście to **pakiet komendy** `(cmd, mode, func, prm)` przychodzący jako `MSG_SENS_COMMAND` /
`OsalRequestPacket` — czyli kanał komunikacyjny **Service Tool / jig (po USB)**, a nie
naciśnięcie przycisków. Dodatkowo dispatcher **whitelistuje tryby**: nieznany `mode`/`func`
jest odrzucany (`No Support EXEC MODE!!`, `execMode = %x`, `execFunc = %x`).

`SetDiagMode` (`CdCtrlCore::SetDiagMode`) jest ustawiany **wewnątrz** tej ścieżki komend,
nie z warstwy UI klawiszy.

### 2. Warstwa klawiszy nie ma przejścia do trybu serwisowego
Podsystem wejścia operuje na `key_code` (touch-panel + przyciski: `s1_key_on`,
`enter_key_on`, `s_key_ael`, `s_key_afon`, `s_key_bd_s1/s2` …). Przeszukanie **nie** znalazło:
- żadnej stałej `KEY_*` powiązanej z DIAG/SERVICE/FACTORY/TEST/HIDDEN/SECRET/DEBUG,
- żadnej logiki „trzymaj przycisk przy starcie / power-on / reset",
- żadnych tokenów `ServiceMode/FactoryMode/AdjustMode` wybieranych klawiszem,
- żadnego licznika/automatu „sekwencja przycisków → flaga".

(Jedyne trafienia `KEY_*` to bufory obrazu — `KEY_ALPHA_LPF_IMAGE`, `KEY_SSP_IMAGE` — czyli
klatki kluczowe, nie klawisze wejścia.)

### 3. Konsola TestMode (libmpr) to też komenda, nie klawisze
`TestMode <ON/OFF>`, `Inh/Remain <TestMode ...>` (ETAP 9) są wywoływane przez
**konsolę/komendę serwisową** (`MprIfMcmd`), nie przez przyciski aparatu.

## Wnioski ETAP 10
1. **Nie istnieje sekwencja klawiszy wprowadzająca w tryb serwisowy.** Diagnostyka jest
   osiągalna wyłącznie przez **protokół komend** (`ExecCmd cmd/mode/func/prm` nad
   `MSG_SENS_COMMAND`) — narzędziem serwisowym po łączu (USB/jig), z whitelistą trybów.
2. Nawet gdyby wejść tą drogą, **nie prowadzi to do Open Gate**: tor aspektu nagrywania jest
   już (ETAP 9) twardo whitelistowany maską `0x2b = {0,1,3,5}` — bez 3:2, a każda wartość i
   tak przechodzi przez ten sam choke point `GetPictureAspectForCodecDrv` (ETAP 5).
3. Diagnostyka służy produkcji/serwisowi (kalibracja sensora, JPEG diag, pamięć) — to osobna
   powierzchnia, nie backdoor do trybów wideo.

## Granice (czego ETAP 10 nie rozstrzyga)
- Pełna przestrzeń opcode (`cmd/mode/func`) dispatchera `ExecCmd` — nie enumerowana
  bajt-po-bajcie; ustalono tylko kształt wejścia (protokół, nie klawisze) i fakt whitelisty.
- Warstwa transportu Service Tool (sam protokół USB/jig) — poza zakresem analizy pliku.
- Fizyczny jig/złącze serwisowe sprzętu — poza zakresem (aparatu nie dotykamy).

## Dowody (reprodukowalne)
```
B=av-cam.bin
strings -n5 $B | grep -iE 'CDIAG.*ExecCmd|SetDiagMode|MSG_SENS_COMMAND'   # protokół komend
strings -n4 $B | grep -iE 'KEY_[A-Z0-9_]*(DIAG|SERV|FACT|TEST|HIDDEN|DEBUG)' # -> pusto
strings -n6 $B | grep -iE '(press|hold).*(boot|power|startup)'              # -> pusto
```
av-cam.bin SHA-256: 35e3ff3f…dd800 · libmpr.so SHA-256: cc79c1c…6195a12
