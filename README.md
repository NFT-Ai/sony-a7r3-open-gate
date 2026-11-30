(c) Mariusz Mario Zdanowski

[![UNDERGROUND](https://img.shields.io/badge/UNDERGROUND-ONLINE-00ff66?style=for-the-badge&labelColor=050505)](https://ekipa.tv/irc/)
![CAMERA HACKING](https://img.shields.io/badge/CAMERA-HACKING-ff00c8?style=for-the-badge&labelColor=050505)
![REVERSE ENGINEERING](https://img.shields.io/badge/REVERSE-ENGINEERING-00d9ff?style=for-the-badge&labelColor=050505)
![STATUS](https://img.shields.io/badge/STATUS-EXPLORATION-ffcc00?style=for-the-badge&labelColor=050505)

```text
 /$$$$$$$$ /$$   /$$ /$$$$$$ /$$$$$$$   /$$$$$$        /$$$$$$$$ /$$    /$$
| $$_____/| $$  /$$/|_  $$_/| $$__  $$ /$$__  $$      |__  $$__/| $$   | $$
| $$      | $$ /$$/   | $$  | $$  \ $$| $$  \ $$         | $$   | $$   | $$
| $$$$$   | $$$$$/    | $$  | $$$$$$$/| $$$$$$$$         | $$   |  $$ / $$/
| $$__/   | $$  $$    | $$  | $$____/ | $$__  $$         | $$    \  $$ $$/ 
| $$      | $$\  $$   | $$  | $$      | $$  | $$         | $$     \  $$$/  
| $$$$$$$$| $$ \  $$ /$$$$$$| $$      | $$  | $$         | $$      \  $/   
|________/|__/  \__/|______/|__/      |__/  |__/         |__/       \_/    

               [ 1 9 9 4  —  2 0 2 6 ]
          UNDERGROUND // IRC // CAMERA HACKING
```

> **WE DON'T WAIT FOR FEATURES. WE FIND THEM.**
>
> An underground community exploring Sony camera firmware, hidden capabilities, reverse engineering and open-gate video.

### Sony A7R III — Firmware Research Progress

![Sony A7R III firmware reverse-engineering research infographic](imagea.png)

*Research summary through PR #6. The Unicorn harness executes selected original firmware functions; it is not a full camera emulator. Open Gate recording on A7R III has not been demonstrated.*

```text
╔════════════════════════════════════════════════════════════╗
║  00 // STATUS                                             ║
╚════════════════════════════════════════════════════════════╝
[PROJECT] COMMUNITY FORK
[PHASE]   EXPLORATION / RESEARCH
[RESULT]  NO VERIFIED CAMERA HACK OR OPEN-GATE UNLOCK YET
[IRC]     https://ekipa.tv/irc/
```

**This is a fork and an early-stage community project.** We have **not** achieved a working firmware modification, open-gate unlock or validated camera-side result in this fork. Any experiments or test reports found in inherited files belong to the source material and **must not be presented as results of EKIPA.TV**.

```text
╔════════════════════════════════════════════════════════════╗
║  01 // ENTER THE UNDERGROUND                              ║
╚════════════════════════════════════════════════════════════╝
```

### [>>> CONNECT TO EKIPA.TV IRC <<<](https://ekipa.tv/irc/)

Real IRC, old-school terminal atmosphere. Choose a nickname and enter **#lobby** — no registration required for ordinary chat.

```text
[NET]     EKIPA
[ENTRY]   #lobby
[ACCESS]  NICK ONLY
[TOPIC]   CAMERA HACKING / SONY / FIRMWARE / OPEN GATE

*** /list                 list channels
*** /join #ekipa          general chat
*** /join #a7r3-opengate  Sony camera hacking
*** /join #firmware       reverse engineering
*** /join #yourchannel    join / create a channel
```

| CHANNEL | FREQUENCY |
| :--- | :--- |
| `#lobby` | ENTRY // waiting room |
| `#ekipa` | UNDERGROUND // general |
| `#a7r3-opengate` | SONY // open-gate ideas |
| `#firmware` | REVERSE ENGINEERING // binaries |

IRC history is configured on the server; availability depends on the channel and retention period. An AI bot is **planned**, not deployed.

```text
╔════════════════════════════════════════════════════════════╗
║  02 // MISSION                                            ║
╚════════════════════════════════════════════════════════════╝
```

We want to investigate what Sony cameras can actually do beyond their stock firmware limitations:

- Understand firmware structure, camera boot flow and service interfaces.
- Explore sensor readout, image processing, recording modes and video timing.
- Investigate whether additional image area / **open-gate** recording could be enabled.
- Build reproducible tools, notes and experiments, with evidence for every claim.
- Share discoveries and failed attempts openly in the community.

**These are research goals, not completed achievements.** No specific camera modification is claimed to work.

[A7R III // offline system inventory — 2026-11-29](research/a7r3/2026-11-29/REPORT.md): verified dump copy and extracted files; open gate and 10-bit remain unverified.

```text
╔════════════════════════════════════════════════════════════╗
║  03 // ROADMAP                                            ║
╚════════════════════════════════════════════════════════════╝
[ ] Identify source project, supported camera models and firmware
[ ] Audit inherited code and documentation
[ ] Establish reproducible analysis environment
[ ] Map candidate firmware subsystems
[ ] Design safe, reversible experiments
[ ] Test on actual hardware and capture logs
[ ] Publish verified results — including failures
[ ] Explore open-gate feasibility
```

```text
╔════════════════════════════════════════════════════════════╗
║  04 // SOURCE & ATTRIBUTION                               ║
╚════════════════════════════════════════════════════════════╝
```

This repository is a **fork**, not a claim of authorship of the upstream research. Existing code, test kits, logs and technical documents may originate from upstream contributors. Their historical results are **not our own tests**. Consult individual files and Git history for provenance, authorship, licensing and technical detail.

```text
╔════════════════════════════════════════════════════════════╗
║  05 // JOIN THE SIGNAL                                    ║
╚════════════════════════════════════════════════════════════╝
```

```text
*** EKIPA.TV // UNDERGROUND CAMERA HACKING
*** NO FAKE BREAKTHROUGHS
*** NO UNVERIFIED CLAIMS
*** RESEARCH FIRST // PROOF ALWAYS
*** SEE YOU ON IRC
```

**[CONNECT → EKIPA.TV / IRC](https://ekipa.tv/irc/)**

```text
╔════════════════════════════════════════════════════════════╗
║  06 // SONY VIRTUAL CAMERA LAB                             ║
╚════════════════════════════════════════════════════════════╝
```

**[OFFLINE FLASH & ELF INSPECTION LAB](virtual-camera-lab/README.md)** — Phase 0 tooling added. Read-only analysis; full camera emulation and Open Gate remain unverified.

```text
╔════════════════════════════════════════════════════════════╗
║  07 // OPEN GATE — DATA-FLOW PRESENTATION                 ║
╚════════════════════════════════════════════════════════════╝
[DECK]    SENSOR → NODES → ENCODER, BYTE-LEVEL TRACE
[SCOPE]   ILCE-7RM3 // FIRMWARE 3.10 // UNMODIFIED
[VERDICT] OPEN GATE VIDEO NOT FEASIBLE ON STOCK FW 3.10
[METHOD]  STATIC RE + UNICORN // CAMERA UNTOUCHED // FILES READ-ONLY
```

Byte-level trace of the A7R III imaging pipeline — from the full 3:2 sensor
readout, through every processing node, to the video encoder — answering one
question: can the camera record **3:2 full-sensor video**? Slide by slide below.
Negative result: a documented architectural block, **not** a claimed unlock.

**01 — Open Gate on the Sony A7R III** · the question and the method
![Open Gate on the Sony A7R III — cover](docs/deck/01-cover.png)

**02 — What "Open Gate" would mean on this body** · 3:2 stills vs 16:9 video
![What Open Gate would mean on this body](docs/deck/02-question.png)

**03 — Method** · two independent lines of evidence (static RE + Unicorn)
![Method — two independent lines of evidence](docs/deck/03-method.png)

**04 — Data-flow map** · where 3:2 survives, and where it dies
![Data-flow map — sensor to encoder](docs/deck/04-flowmap.png)

**05 — Node 1 · Sensor & geometry tables** · the 3:2 full frame really exists
![Node 1 — sensor and geometry tables](docs/deck/05-node-sensor.png)

**06 — Node 2 · The path split** · stills and video speak different aspect languages
![Node 2 — stills vs video aspect](docs/deck/06-node-split.png)

**07 — Node 3 · Video resolution table** · no 3:2 hides on the resolution axis
![Node 3 — video resolution table](docs/deck/07-node-resolution.png)

**08 — Node 4 · The choke point** · one function decides the codec aspect, and it can't say 3:2
![Node 4 — the codec choke point](docs/deck/08-node-choke.png)

**09 — Node 5 · Encoder entries** · EncOpen / EncStart only marshal, they decide nothing
![Node 5 — encoder entries](docs/deck/09-node-encoder.png)

**10 — The block points** · four independent layers each stop 3:2 video
![Four independent block layers](docs/deck/10-blocks.png)

**11 — Verdict** · Open Gate video is not feasible on fw 3.10 — unmodified
![Verdict — Open Gate video not feasible on unmodified fw 3.10](docs/deck/11-verdict.png)

**12 — Evidence & reproducibility** · every claim reproducible from one checkout
![Evidence and reproducibility](docs/deck/12-evidence.png)

*Deck sources: `research/a7r3/2026-11-30/` (ETAP 1–10). Addresses, SHA-256 hashes
and reproducible commands are in those reports. Camera never modified.*
