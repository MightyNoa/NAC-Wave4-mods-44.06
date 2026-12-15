# NAC Fullscreen & mods — firmware 44.06.44.22

A small collection of mods for the PSA/Stellantis **NAC Wave 4** head unit
(Peugeot / Citroën / DS / Opel) running firmware **44.06.44.22 (NAC-r0)** — the
version you are stuck on when the official updater refuses 44.07 ("version not
compatible with the hardware").

Existing community tools target firmware **44.07.33.32**
([afu1986](https://github.com/afu1986/NAC-Carplay-AndroidAuto-fullscreen),
[smeukinou](https://github.com/smeukinou/AugmentedNacWave4),
[Omelnyk55](https://github.com/Omelnyk55/nac_unchained)). On 44.06 their binary
patches do not apply, because the libraries are a different build. This
collection carries the same fixes **ported to 44.06.44.22 and verified on a real
car** (a Peugeot 508, NAC Wave 4, 44.06.44.22_r0).

## ⚠️ Read this first

Unofficial, community-made software that modifies system files on your car's
infotainment unit.

- **Risks are yours:** warranty, emergency call (eCall), or a non-booting
  ("bricked") NAC. Only CarPlay/Android-Auto userspace files are touched — never
  the bootloader or kernel — but you proceed at your own risk.
- Tested on **one** car. Your mileage may vary.
- It ships **no Stellantis firmware and no stock files**. Each tool reads the
  files that are already on *your* unit, patches them in place, backs up the
  originals first, and verifies every step by SHA-256.
- A one-command **`--restore`** is included in every tool.

## Easiest: the app

Don't like the command line? There's a small desktop **app** that does everything
below with buttons: it tests the connection to your NAC, sets up a one-time SSH
key (so you never retype the root password), and gives every mod a **Check /
Install / Restore** button with a live log.

**Download the ready-made app** from the [Releases](../../releases) page:

- **macOS:** `NAC-Wave4-Mods-macOS.dmg` — open it and drag the app to
  Applications. First launch: right-click the app → **Open** → **Open** (it is
  not code-signed).
- **Windows:** `NAC-Wave4-Mods.exe` — just run it. SmartScreen may warn the first
  time: **More info → Run anyway** (it is not code-signed).

These bundle everything — **no Python needed**. (They only use your system's
built-in `ssh`, which Windows 10/11 and macOS already have.)

**Prefer to run from source?** With Python 3 installed, double-click
`Start on Windows.bat` / `Start on macOS.command`, or run `python3
nac-mods-app.py`. Tkinter ships with Python; no packages to install.

Full step-by-step, including getting root on the NAC, is in **[USAGE.md](USAGE.md)**.

## What you need

1. **Root + SSH on the NAC**, via
   [open-my-nac](https://github.com/ludwig-v/open-my-nac) (an ESP32-S3 board in
   the USB port). Set a root password and keep the board plugged in so SSH stays
   reachable.
2. The NAC's **IP address** on the open-my-nac network (usually `192.168.4.2`).
3. A computer with **Python 3** and the **`ssh`** command. No Python packages.

## Mods

| Folder | What it does | Based on |
|---|---|---|
| [`carplay/`](carplay/) | Apple **CarPlay** across the whole 1920×720 screen | afu1986 · smeukinou |
| [`androidauto/`](androidauto/) | **Android Auto** across the whole 1920×720 screen | afu1986 |
| [`sidebar/`](sidebar/) | Hide the native NAC side panels **while Android Auto fills the screen**, and let touches through to it (the last step for true AA fullscreen) | Omelnyk55 / nac_unchained |
| [`autostart/`](autostart/) | **Android Auto starts by itself** when the phone is plugged in, like CarPlay | Omelnyk55 / nac_unchained |
| [`speedtouch/`](speedtouch/) | **60 fps** — render at the panel's full refresh instead of half, so the UI and Android Auto feel smooth | Omelnyk55 / nac_unchained |
| [`debloat/`](debloat/) | Turn off the internal **diagnostic / telemetry services** (no file patched, no reboot) | Omelnyk55 / nac_unchained |

Each folder has its own README. For **full-screen Android Auto** you want both
`androidauto/` (the picture) and `sidebar/` (the side panels + touch).

## Usage (every tool is the same shape)

```bash
python3 <tool>.py --check   192.168.4.2   # read-only: are your files the expected stock?
python3 <tool>.py --install 192.168.4.2   # back up + apply
python3 <tool>.py --restore 192.168.4.2   # put the originals back
python3 <tool>.py --reboot  192.168.4.2   # (or hold the physical phone button ~15 s)
```

`--check` changes nothing. If it reports an `UNKNOWN hash`, your files are not
the 44.06.44.22 build these patches were made for — **do not install** and please
open an issue with your `--check` output.

## Credits & license

Standing entirely on the shoulders of others — see [CREDITS.md](CREDITS.md).
Licensed under the **GNU General Public License v2.0** — see [LICENSE](LICENSE).
