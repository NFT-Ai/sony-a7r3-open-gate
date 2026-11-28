# Sony A7R III (ILCE-7RM3) — Firmware Research

## Research goals

- Full-sensor 3:2 Open Gate video recording
- 10-bit video recording
- Sensor readout and timing analysis
- Imaging pipeline and video encoder analysis

## Hardware

Camera: Sony A7R III (ILCE-7RM3)

Architecture: ARMv7 / Sony CXD900X0

Operating system: Linux 3.0.27_nl-rt106+

## Firmware acquisition

Method: Sony-PMCA-RE service shell

Source device: /dev/nflasha

Image size: 1,954,545,664 bytes

SHA-256:
6b1e4ffad41c500c677d96b895769bd2179bd86f727cf73cbb1e90dc22d609dc

The image has the expected size, but full integrity
and partition layout have not yet been verified.

The proprietary firmware image is not distributed.

## Safety

Camera operations are strictly read-only.

No firmware flashing, camera memory patching,
or modification of camera settings is performed.

All reverse engineering is conducted offline.
