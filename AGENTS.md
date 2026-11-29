# AGENTS.md — Codex working instructions

## Project identity
EKIPA.TV is an underground/demoscene-styled community fork focused on Sony camera firmware reverse engineering and possible open-gate video. **No EKIPA.TV camera firmware hack or successful open-gate result has been verified.** Do not claim otherwise. Existing experimental kits and logs may be inherited from upstream; preserve attribution.

## Two separate workstreams
1. **Camera firmware research (this repository)**: inspect existing code and provenance before changing anything. Establish model/firmware compatibility and reproducible tests. Keep camera experiments reversible, explicitly gated, and documented. Do not rewrite inherited results as ours.
2. **EKIPA.TV IRC client (currently deployed separately, not necessarily in this repository)**: web interface at https://ekipa.tv/irc/; PHP single-file frontend on dhosting; Ergo 2.19.1 server on AWS EC2; WebSocket through CloudFront. Never assume the deployed web client source is present in this fork. Request/import the actual `index.php` before editing or deploying.

## IRC client specification
- Retro 1990s terminal / demoscene / CRT feel; green phosphor, ASCII art, blinking block cursor, fast typewriter effect, **no surrounding frames/borders, including input**.
- Language switch PL/EN.
- Nickname-only entry, join `#lobby` by default.
- Channels: `#lobby`, `#ekipa`, `#a7r3-opengate`, `#firmware`. Allow users to create/join arbitrary channels using `/join #name` according to server policy.
- Tab completion: complete channel names after `/join` and nickname mentions, cycle multiple candidates with successive Tab presses. Populate candidates from actual server LIST/NAMES where possible, not only a static array.
- Real channel history: server-side Ergo SQLite persistence enabled; configured 30-day retention and up to 50 messages autoreplayed on join. Verify replay and avoid duplicate display; distinguish server time from local receipt time.
- Basic IRC commands `/list`, `/join`, `/nick`, `/who`, `/help`, `/quit`.
- `EKIPA-BOT` with welcome messages and AI answers is a **future feature, not deployed**.
- WebSocket endpoint: `wss://d3sj5r382sl1yo.cloudfront.net/irc/ws`; subprotocol `text.ircv3.net`. Send **one IRC command per WebSocket text frame, no CRLF**; server replies one line per frame. Check IRCv3 CAP negotiation.
- Escape user-generated content, prevent XSS, preserve PHP syntax and browser JS syntax.

## Deployment facts (do not commit secrets)
- Production PHP path on dhosting: `~/ekipa.tv-cho4/public_html/irc/index.php`.
- SSH alias used by operator: `dafilm-dhosting`.
- Ergo systemd unit: `ekipa-irc.service`.
- Do not deploy automatically or overwrite production without explicit approval and backup.
- No credentials, API keys, private IPs or secrets in commits.

## GitHub README
Keep README visually **demoscene / underground**: ASCII-art headings inside fenced code blocks, neon-color badges, real camera-hacking mission and IRC invitation. Do not insert hosting architecture explanations in public-facing README. Do not list inherited test runs (e.g. test 12–15) as achievements of this fork. Keep technical documentation in separate files where useful.

## Working method
1. Inspect repository structure and upstream origin first.
2. State what is confirmed vs inferred.
3. Make small commits; run relevant checks.
4. Report files changed, tests executed and what remains unverified.
5. Prefer actual code over speculative explanations.

## SONY VIRTUAL CAMERA LAB

See `virtual-camera-lab/README.md` and `virtual-camera-lab/lab.py`. Phase 0 has read-only dump/ELF inventory and unit tests. Do not claim full emulation or validated camera experiments. Continue in stages, test before commits, never upload the 1.95 GB proprietary flash dump. The local dump is expected at `/Users/mario/Sony-PMCA-RE/nflasha`, but this path has not been verified from Codex's environment.
