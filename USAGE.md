# How to use — NAC Wave 4 mods

Two ways to use this collection: the **app** (easiest, Windows & macOS) or the
**command line** (every tool also works on its own). Both do exactly the same
thing — the app just runs the command-line tools for you.

> **Risks are yours.** This is unofficial software that changes system files on
> your car's head unit. Worst case is a non-booting ("bricked") NAC, a voided
> warranty, or emergency-call (eCall) trouble. Every tool backs up the original
> files on the unit first and has a one-click **Restore**, but you proceed at
> your own risk. Tested on one car (Peugeot 508, NAC Wave 4, 44.06.44.22).

---

## 1. Get root + SSH on the NAC (one-time, with the board)

These mods need root access over SSH, which you get with an
[open-my-nac](https://github.com/ludwig-v/open-my-nac) ESP32-S3 board.

1. With the car on, plug the board into the NAC's USB port.
2. On your phone or laptop, join the Wi-Fi network **`OPEN-MY-NAC`**.
3. Open **http://192.168.4.1** and press **INSTALL SSH**.
   - SSH is turned **off after every reboot** of the NAC, so you press INSTALL
     SSH again each time you want to connect. That is normal.
4. The board page shows the NAC's **IP address** (usually `192.168.4.2`; it can
   change between boots).
5. The first time, you set a **root password** on the NAC (open-my-nac asks for
   it). Remember it — you type it once more below.

Keep the board plugged in while you work. **Unplug it for daily driving** — left
in, it can make Android Auto reconnect slowly (that is the board, not these
mods).

---

## 2. Requirements on your computer

- **Python 3** — Windows: get it from <https://www.python.org/downloads/> and
  tick *“Add python.exe to PATH”*. macOS: it is usually already there; if not,
  `xcode-select --install` or the python.org installer. Linux: your package
  manager, plus `python3-tk` for the app.
- The **`ssh`** command — built into Windows 10/11, macOS and Linux. Nothing to
  install.
- No Python packages. The app uses Tkinter, which ships with Python.

---

## 3. The app (recommended)

Get the ready-made app from the **Releases** page (no Python needed — it bundles
everything and only uses your system's built-in `ssh`):

- **macOS:** download `NAC-Wave4-Mods-macOS.dmg`, open it, drag **NAC Wave 4
  Mods** into Applications. First launch: right-click it → **Open** → **Open**
  (it is not code-signed, so macOS warns once).
- **Windows:** download `NAC-Wave4-Mods.exe` and run it. SmartScreen may warn the
  first time: **More info → Run anyway** (not code-signed).

Prefer running from source? Install Python 3, download the repo (**Code →
Download ZIP**, unzip, keep all files together), then double-click
`Start on Windows.bat` / `Start on macOS.command`, or run
`python3 nac-mods-app.py`.

Then, in the app:
   1. Type the **NAC IP address** (default `192.168.4.2`).
   2. Press **Set up SSH key (once)**. A small terminal window opens — type the
      NAC **root password** there once. When it says *KEY INSTALLED* you can
      close it. From now on you never type the password again (the app installs
      a key and, so the plain command-line tools are key-based too, adds a short
      block to your `~/.ssh/config`).
   3. Press **Test connection**. It should turn green and show the firmware.
   4. For each mod: **Check** (read-only — are your files the expected 44.06
      build?), then **Install**, then say yes to the reboot if it asks. **Restore**
      undoes any mod.
   - **Check all** checks every mod at once; **Reboot NAC** restarts the unit.
   - Everything the tools print appears in the **Log** at the bottom.

**If a mod's Check says “Unknown firmware / do not install”**, your unit is not
the exact 44.06.44.22 build these were made for — do not install that mod, and
open an issue with the log text.

For true **full-screen Android Auto** install both **Android Auto fullscreen**
and **AA side panels + touch**.

---

## 4. The command line (alternative)

Every tool is a standalone Python script with the same four actions. Example for
one mod (replace the IP with yours):

```bash
python3 androidauto/patch.py --check   192.168.4.2   # read-only: is it stock?
python3 androidauto/patch.py --install 192.168.4.2   # back up + apply
python3 androidauto/patch.py --reboot  192.168.4.2   # restart the NAC
python3 androidauto/patch.py --restore 192.168.4.2   # put the originals back
```

The scripts and what they do:

| Folder | Script |
|---|---|
| `carplay/`     | `patch.py` |
| `androidauto/` | `patch.py` |
| `sidebar/`     | `sidebar-patch.py` |
| `autostart/`   | `01-autostart.py` |
| `speedtouch/`  | `speedtouch-patch.py` |
| `debloat/`     | `debloat-patch.py` |

`--check` changes nothing. `--install` asks to confirm (add `--yes` to skip).
On the command line SSH asks for the root password the first time and remembers
it for a few minutes; if you used the app's **Set up SSH key** you are never
asked.

---

## 5. Troubleshooting

- **Test connection says “unreachable”** — the board isn't in, you didn't press
  INSTALL SSH after the last boot, or the IP changed. Re-check step 1 and the IP.
- **“SSH not working yet” / asks for a password forever** — press **Set up SSH
  key** again. After a NAC reflash the host key can change; the app clears its
  saved host key on setup so this fixes itself.
- **A reboot “did nothing”** — some units ignore the soft reboot; hold the
  physical phone button for ~15 seconds to force a restart.
- **I want everything back to stock** — press **Restore** on each installed mod
  (or run `--restore`), then reboot. The tools keep the originals on the unit.

## 6. Building the app yourself (optional)

The `.dmg` and `.exe` on the Releases page are built automatically by GitHub
Actions (`.github/workflows/build.yml`) — push a tag like `v1.0` and both appear
as release downloads. To build locally instead:

- **macOS:** run `packaging/build-macos.command` on a Mac → `dist/NAC-Wave4-Mods-macOS.dmg`.
- **Windows:** run `packaging/build-windows.bat` on Windows → `dist/NAC-Wave4-Mods.exe`.

Both just need Python 3; the scripts install PyInstaller themselves. A macOS app
can only be built on a Mac and a Windows app only on Windows.

See [CREDITS.md](CREDITS.md) and [LICENSE](LICENSE) (GPL-2.0).
