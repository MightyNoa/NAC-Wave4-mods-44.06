# Debloat (diagnostic services off) — NAC Wave 4, firmware 44.06.44.22

Turns off the NAC's internal **diagnostic / telemetry "thermometer" services** —
background monitors that sample process/memory top, probe MQTT health, and report
free-RAM and free-disk statistics. They are not needed to drive, or to use
CarPlay/Android Auto, radio or navigation; turning them off frees a little
CPU/RAM and stops the reporting.

## How it works

It patches **nothing** and ships **no Stellantis files**. For each service it
writes a tiny systemd drop-in `…/<unit>.service.d/nacu07-off.conf` containing
`[Unit]` / `ConditionNull=false`, which makes systemd **skip** the unit (shown as
"condition failed", not "unit failed"), then stops the running instance. This
survives a reboot. It is a standalone port of
[Omelnyk55 / nac_unchained](https://github.com/Omelnyk55/nac_unchained) feature
**07 (Debloating)**, default profile, to 44.06. The heavier CEA/DLT log-level
knobs from that feature are intentionally left out.

Services turned off: `top`, `topmem`, `conn-mqtt-healthy-monitor`,
`ovip-sys-gmem-info`, `ovip-sys-diskfree-statistic`. Any that don't exist on
your unit are skipped.

## Usage

```bash
python3 debloat-patch.py --check   192.168.4.2
python3 debloat-patch.py --install 192.168.4.2
```

**No reboot needed.** `--check` lists each service and whether it's stock or off.
Remove with `python3 debloat-patch.py --restore 192.168.4.2` (deletes the
drop-ins; a reboot also fully resets systemd).

See [../CREDITS.md](../CREDITS.md) and [../LICENSE](../LICENSE) (GPL-2.0).
