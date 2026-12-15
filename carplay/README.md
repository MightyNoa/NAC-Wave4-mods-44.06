# NAC CarPlay Fullscreen — firmware 44.06.44.22

Make Apple **CarPlay fill the whole screen** on a PSA/Stellantis **NAC Wave 4**
head unit (Peugeot / Citroën / DS / Opel) running firmware **44.06.44.22
(NAC-r0)** — the version you are stuck on if the official updater refuses
44.07 ("version not compatible with the hardware").

It stretches CarPlay from the inset 1200×720 box to the full **1920×720**
panel, fixes the aspect ratio so pixels are square, and removes the native
status overlay that otherwise sits on top of CarPlay and swallows taps near the
edges.

> **Existing tools target firmware 44.07.33.32**
> ([afu1986](https://github.com/afu1986/NAC-Carplay-AndroidAuto-fullscreen),
> [smeukinou](https://github.com/smeukinou/AugmentedNacWave4)). On 44.06 their
> binary patches do not apply, because the libraries are a different build.
> This repo carries the same fix **ported to the 44.06.44.22 binaries** and
> verified on a real car.

---

## ⚠️ Read this first

This is unofficial, community-made software. It modifies system libraries on
your car's infotainment unit.

- **Risks are yours:** warranty, emergency call (eCall), or a non-booting
  ("bricked") NAC. Only the CarPlay userspace libraries are touched — never the
  bootloader or kernel — but you proceed at your own risk.
- It has been tested on **one** car (a Peugeot 508, NAC Wave 4,
  44.06.44.22_r0). Your mileage may vary.
- It ships **no Stellantis firmware**. It patches files that are already on
  *your* unit, in place, and backs up the originals first.
- A one-command **restore** is included, and the original libraries are kept on
  the device.

If any of that is not acceptable to you, don't use it.

---

## What you need

1. **Root + SSH on the NAC.** Get it with
   [open-my-nac](https://github.com/ludwig-v/open-my-nac) — an ESP32-S3 board in
   the USB port exploits an old USB-serial driver and gives you a root shell and
   SSH. Follow that project's README to flash the board and root the unit, then
   set a root password (`passwd`). Keep the board plugged in so SSH stays
   reachable.
2. The NAC's **IP address** on the open-my-nac network (usually
   `192.168.4.2`).
3. A computer with **Python 3** and the **`ssh`** command (macOS and Linux have
   both out of the box; on Windows use the built-in OpenSSH client or WSL).

No Python packages to install — the tool is standard library only.

---

## Usage

```bash
# 1) Read-only: are your libraries the expected 44.06.44.22 stock files?
python3 patch.py --check 192.168.4.2

# 2) Back up the originals and apply the fullscreen patch
python3 patch.py --install 192.168.4.2

# 3) Reboot the NAC (or hold the physical phone button ~15 s)
python3 patch.py --reboot 192.168.4.2
```

You are asked for the NAC root password **once** per run (the tool reuses a
single SSH connection). After the reboot, plug in your iPhone and open CarPlay:
it should fill the screen, with correct proportions and the side areas
responding to touch.

**Something wrong? Put it back:**

```bash
python3 patch.py --restore 192.168.4.2
python3 patch.py --reboot  192.168.4.2
```

`--check` changes nothing and refuses nothing — run it as often as you like. If
it reports an `UNKNOWN hash`, your libraries are not the 44.06.44.22 stock
build; **do not install** and please open an issue with your `--check` output
and firmware version so the hashes can be extended.

---

## How it works

Three libraries are patched, a few bytes each. Offsets are file offsets in the
44.06.44.22 binaries; the before-byte windows are verified before anything is
written, and both the patched file and the on-device result are checked by
SHA-256.

| # | Library | Function | Effect |
|---|---------|----------|--------|
| A | `libCarPlayHMILib.so` | `isOffsetNeeded` | drop the 40 px left/right margins |
| B | `libCarPlayHMILib.so` | `getVisibleArea` | force the visible area to 1920×720 |
| C | `libCarPlayHMILib.so` | `getScreenSize` | force the reported screen size to 1920×720 |
| D | `libCarPlayAL.so` | `setScreenType` (12.3″) | report 288 mm width so the iPhone draws square pixels |
| E | `libCarPlayAL.so` | `setScreenType` (10.25″) | report 243 mm width (same, for the 10.25″ panel) |
| F | `libHMIInternalApplication.so` | `isStatusLineAllowed` | hide the native status overlay and stop it intercepting touch on the sides |

Patches A–E come straight from the published 44.07 work (see Credits); the key
insight for 44.06 is that these functions are **byte-identical** between
44.06.44.22 and 44.07.33.32, so the patches port almost 1:1. Only the file
offsets of the `libCarPlayAL` and `libHMIInternalApplication` patch sites
shifted slightly, which this repo pins for 44.06. Patch F is what fixes *both*
the leftover temperature/clock overlay **and** the dead side-touch zones.

The bootloader and kernel are **never** touched.

---

## Credits

Standing entirely on the shoulders of others — see [../CREDITS.md](../CREDITS.md):

- **[ludwig-v/open-my-nac](https://github.com/ludwig-v/open-my-nac)** — the root
  exploit that makes any of this possible.
- **[afu1986 (Justin Tsai)](https://github.com/afu1986/NAC-Carplay-AndroidAuto-fullscreen)**
  — the original NAC fullscreen CarPlay/Android Auto tool for 44.07.
- **[smeukinou/AugmentedNacWave4](https://github.com/smeukinou/AugmentedNacWave4)**
  — the documented 44.07 byte patches and the status-bar fix (patch F) this port
  is built from.

## License

GNU General Public License v2.0 — see [../LICENSE](../LICENSE).
