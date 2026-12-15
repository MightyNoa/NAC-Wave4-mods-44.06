# Credits

This project is a **port**, not original research. It would not exist without:

### open-my-nac — root access
<https://github.com/ludwig-v/open-my-nac> (GPL-2.0)
The ESP32-S3 USB exploit that gives root + SSH on the NAC. Every step here
assumes you rooted your unit with it first.

### afu1986 / Justin Tsai — the original fullscreen tool
<https://github.com/afu1986/NAC-Carplay-AndroidAuto-fullscreen> (GPL-2.0)
The first SSH installer that stretched CarPlay (and Android Auto) to the full
NAC Wave 4 panel, with backup/restore and hash checks, for firmware 44.07.33.32.
The structure of this tool (check / install / restore, per-file SHA-256
guarding, in-place patching that ships no firmware) follows Justin's approach.

### smeukinou — the documented 44.07 byte patches
<https://github.com/smeukinou/AugmentedNacWave4>
The `extended_carplay` module and its `ARCHITECTURE.md` document the exact
functions and byte patches for 44.07 — `isOffsetNeeded`, `getVisibleArea`,
`getScreenSize`, `setScreenType`, and crucially `isStatusLineAllowed` (the
status-bar / side-touch fix, patch F). This repo ports those same patches to the
44.06.44.22 binaries. At the time of writing that repository carried no license
file; its authors are credited here and the byte values are used as
reverse-engineered interoperability information. If you are its author and want
this handled differently, please open an issue.

---

## What this repo adds

- The patch **offsets and SHA-256 hashes for firmware 44.06.44.22 (NAC-r0)**,
  found by matching the 44.07 byte windows against the 44.06 libraries and
  confirming the ELF symbol at each site.
- A small standard-library Python CLI that applies them over a single SSH
  connection with before/after verification and an on-device backup.

Tested on one vehicle (Peugeot 508, NAC Wave 4, 44.06.44.22_r0). Reports of
other cars/firmwares are welcome via issues.
