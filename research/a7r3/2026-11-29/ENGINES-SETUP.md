# Konfiguracja silników analizy REA (2026-11-29)

Aby odblokować dekompilację (wcześniej żaden silnik nie był dostępny), w tej sesji
zainstalowano i wpięto do REA następujące narzędzia. Instalacje są lokalne na Macu; do repo
nie trafiają żadne binaria narzędzi.

## Zainstalowane (Homebrew, arm64)

| Narzędzie | Wersja | Ścieżka |
|---|---|---|
| Ghidra | **12.2** (spełnia wymóg REA ≥12.2) | `/opt/homebrew/Cellar/ghidra/12.2/libexec` |
| Rizin | 0.9.1 | `/opt/homebrew/bin/rizin` |
| OpenJDK (zależność Ghidry) | 25.0.5 (arm64) | `/opt/homebrew/opt/openjdk@25/libexec/openjdk.jdk/Contents/Home` |

- `brew install rizin ghidra` (Ghidra pociągnęła `openjdk@25`).
- `temurin@21` **nie** zainstalowano: instalator `.pkg` wymaga hasła sudo w terminalu; niepotrzebny,
  bo Ghidra działa z JDK 25.
- W `…/ghidra/12.2/libexec/support/launch.properties` ustawiono
  `JAVA_HOME_OVERRIDE` na powyższy JDK (kopia zapasowa `launch.properties.bak`).
- Test headless na `im.elf`: `Import succeeded` — silnik działa.

## Wpięcie do REA (klient Claude Code)

REA jest zarejestrowane w `~/.claude.json` → `mcpServers.rea`. Dodano blok `env`
(kopia zapasowa w `~/.claude/backups/`):

```json
"env": {
  "GHIDRA_INSTALL_DIR": "/opt/homebrew/Cellar/ghidra/12.2/libexec",
  "REA_RIZIN_COMMAND": "/opt/homebrew/bin/rizin",
  "JAVA_HOME": "/opt/homebrew/opt/openjdk@25/libexec/openjdk.jdk/Contents/Home",
  "PATH": "/opt/homebrew/bin:/opt/homebrew/opt/openjdk@25/bin:/usr/bin:/bin:/usr/sbin:/sbin"
}
```

**Wymagany restart:** działający proces serwera MCP REA nie przeczyta nowego `env` do czasu
restartu aplikacji (serwera MCP). Dopiero po restarcie narzędzia REA (`open_binary`,
`procedure_pseudo_code` itd.) użyją Ghidry/Rizina. W tej sesji dekompilację prowadzono
**bezpośrednio** przez zainstalowane Ghidrę i Rizin (CLI), co już działa.

## Weryfikacja po restarcie (do wykonania)

```sh
# w nowej sesji z REA: open_binary na libsencore.so -> binary_overview nie powinno już
# zwracać provider_unavailable; procedure_pseudo_code dla SetSenserModeNormal da pseudo-C.
```
