# REA w badaniach A7R III

REA analizuje kopie plików aparatu. Nie jest gotowym patchem open gate i nie musi łączyć się z aparatem. Model docelowy: ILCE-7RM3; numer firmware z menu nadal wymaga ustalenia.

## Pierwszy wykonany odczyt

REA 6.10.1, przez CLI i Node 22.23.4, wykonało `inspect-native-exports` na wyodrębnionym `libmpr.so`:

- SHA-256: `cc79c1cffb01b73fc206f2f4da7f6ae6ec5dfe322844fed6d67664fbe6195a12`.
- ELF, ARM, 32-bit, little endian; 12 527 948 B.
- Przejrzano 3597 wpisów tablicy symboli dynamicznych; **3010 eksportów**, 0 zgłoszonych problemów parsera.
- Evidence: `ev_d70c1f25ee980c39aa33a17fce02085cadb57619b7c6591a0ee439f6741e07e4`.
- Pełne Evidence zachowano lokalnie jako `rea-libmpr-exports.evidence.json`, podsumowanie jako `rea-libmpr-exports.summary.json` w katalogu analizy zrzutu.

Przykładowy symbol: `_ZN5MprIf18AddMarkForMovieRecEmN3MPR8MarkTypeENS0_11TriggerTypeE`, wartość ELF `0x8836f1`. To zapis z tablicy symboli, nie zweryfikowany adres RAM do patchowania. Nazwy wskazują kandydatów do analizy; nie dowodzą ich rzeczywistego działania. Odczyt nie wykonuje kodu, nie dowodzi osiągalności funkcji i nie obejmuje symboli lokalnych, ukrytych ani importów.

## Kolejność pracy

1. **Inwentarz bez dekompilatora.** Odczytać eksporty i zależności ELF dla wybranych bibliotek. Zachować SHA-256, Evidence i zakres analizy. Ten etap działa już przez CLI.
2. **Silnik analizy.** Skonfigurować obsługiwany Ghidra lub inny zgodny dekompilator. W ostatniej diagnostyce nie było dostępnego silnika. Sama poprawna rejestracja MCP nie zapewnia dekompilacji.
3. **Nagrywanie.** Otworzyć `libmpr.so`, prześledzić wybrane funkcje, odwołania i parametry konfiguracji obrazu. Zidentyfikować rzeczywiste użycie szerokości/wysokości i profili kodeka.
4. **Sensor i przetwarzanie.** Dla `av-cam.bin` najpierw ustalić format i mapę ładowania. Powiązać tryby sensora z timingiem, buforami i skalerami. Nie kopiować adresów z A7 III ani A7S III.
5. **Osobne pytanie o 10-bit.** Ustalić obsługiwane formaty wejścia i wyjścia enkodera. Głębia RAW sensora nie dowodzi głębi zakodowanego wideo.
6. **Dokumentacja.** Zapisywać w repozytorium ustalenia, dowody, skrypty i niewiadome. Pełny zrzut i prywatne dane pozostają lokalnie. Testy aparatu wymagają oddzielnego, odwracalnego planu dla dokładnej wersji firmware.

## Uruchomienie w bieżącym środowisku

Integracja Codex wskazuje bezpośrednio zgodny Node i REA; po restarcie klienta powinny pojawić się narzędzia MCP. W sesji, w której wykonano powyższy odczyt, nie były jeszcze dostępne, więc użyto CLI. Nie jest konieczne ponowne uruchamianie `setup` przed każdą analizą.

Poniższa funkcja działa w bieżącej powłoce i korzysta z lokalnej instalacji przygotowanej do tego projektu:

```sh
rea() {
  "$HOME/.local/share/ekipa-rea-runtime/node_modules/node/bin/node" \
    "$HOME/.local/share/ekipa-rea-runtime/node_modules/rea-agents/scripts/rea.mjs" "$@"
}
```

Przykład odtwarzający odczyt (podstawić własne absolutne ścieżki; Evidence nie nadpisuje istniejącego pliku):

```sh
rea inspect-native-exports /ABSOLUTNA/SCIEZKA/libmpr.so \
  --detail summary \
  --evidence_output /ABSOLUTNA/SCIEZKA/nowe-evidence.json --json
```

Przykładowe zadanie dla Codex po podłączeniu silnika:

> Użyj REA do analizy kopii libmpr.so z naszego zrzutu A7R III. Znajdź funkcje ustawiające rozmiar nagrywanego obrazu i profil enkodera. Zachowaj Evidence oraz SHA-256, odróżnij fakty od hipotez i zapisz raport w research/a7r3. Pracuj offline, bez patchowania lub łączenia z aparatem.

Instrukcje użyte przy analizie: lokalna umiejętność REA `reverse-engineer-anything`, wersja 63; kontrakt operacji sprawdzony przez `inspect-native-exports --help` w REA 6.10.1.
