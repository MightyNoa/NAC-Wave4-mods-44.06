# Credits

This collection is a **port**, not original research. It would not exist without:

### ludwig-v — root access & firmware tooling
- [open-my-nac](https://github.com/ludwig-v/open-my-nac) (GPL-2.0) — the ESP32-S3
  USB exploit that gives root + SSH on the NAC. Every tool here assumes you rooted
  your unit with it first.
- [psa-nac-firmware-reverse-engineering](https://github.com/ludwig-v/psa-nac-firmware-reverse-engineering)
  — SWL decryption and the firmware keys, used only to extract the stock 44.07
  files as a *reference* for porting. No Stellantis firmware is shipped here.

### afu1986 / Justin Tsai — the fullscreen CarPlay & Android Auto tool
[NAC-Carplay-AndroidAuto-fullscreen](https://github.com/afu1986/NAC-Carplay-AndroidAuto-fullscreen)
(GPL-2.0) — the original SSH installer that stretches CarPlay and Android Auto to
the full NAC Wave 4 panel on firmware 44.07, with backup/restore and SHA-256
guarding. The CarPlay and Android-Auto patches here are its 44.07 patches ported
to 44.06.

### smeukinou — the documented 44.07 byte patches
[AugmentedNacWave4](https://github.com/smeukinou/AugmentedNacWave4) — the
`extended_carplay` module documents the exact functions and byte patches for
44.07, including the status-bar / side-touch fix the CarPlay patch here uses.

### Omelnyk55 — the NAC UNCHAINED mod suite
[nac_unchained](https://github.com/Omelnyk55/nac_unchained) (GPL-2.0) — the side
panel block + watcher used by `sidebar/`, and the Android-Auto auto-start used by
`autostart/`, are its work, adapted to 44.06.

---

The byte offsets, SHA-256 hashes and QML insertion points for firmware
**44.06.44.22** were found by matching the published 44.07 patches against the
44.06 build and verifying each site. The patches are used as reverse-engineered
interoperability information. If you are an author above and want anything handled
differently, please open an issue.
