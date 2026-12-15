# Android Auto AutoStart — NAC Wave 4, firmware 44.06.44.22

**Android Auto starts by itself** when you plug the phone in — the way CarPlay
already does. On a stock NAC a phone plugged in while the unit is running never
gets Android Auto on its own; you have to pick it from the menu.

## How it works

It patches nothing. It adds a **udev rule** that, on every USB plug-in of an
Android phone, starts a small service that asks the **stock AAP service** over the
system D-Bus to start Android Auto
(`com.contiautomotive.AAPService.CEDevice.connect`). Apple devices are left to
CarPlay's own path.

This is [Omelnyk55 / nac_unchained](https://github.com/Omelnyk55/nac_unchained)'s
feature 01, as a standalone installer. The files it adds are all its own (no
Stellantis files).

## Usage

```bash
python3 01-autostart.py --check   192.168.4.2
python3 01-autostart.py --install 192.168.4.2
```
**No reboot needed.** Unplug and re-plug the Android phone — Android Auto should
start by itself.

See what it detects: `ssh root@192.168.4.2 'sh /opt/nac-unchained/features/01-aa-autostart/aa-connect.sh --scan'`
(log: `/tmp/nacu-aa-connect.log`). Remove with `python3 01-autostart.py --restore 192.168.4.2`.

See [../CREDITS.md](../CREDITS.md) and [../LICENSE](../LICENSE) (GPL-2.0).
