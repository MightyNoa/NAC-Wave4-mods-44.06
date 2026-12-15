# Speed (60 fps) — NAC Wave 4, firmware 44.06.44.22

Makes the NAC render at the panel's **full refresh** instead of half, so the UI
and Android Auto feel smooth (60 fps) rather than stepped. Two changes:

1. **Android Auto 60 fps** — one byte in `libAndroidAutoAppLogic.so` (the frame
   divider `mov r1,#1` → `mov r1,#2`), so the AA projection is no longer capped
   to half rate.
2. **Full system framerate** — the stock throttle script
   `/usr/bin/ovip-sys-framerate-reduction.sh` sets `newFramerate="2"` (render
   every 2nd refresh); this sets `"1"` (every refresh) for the whole UI.

## How it works

It ships **no Stellantis files**. It reads both files **from your unit**, changes
the single byte / single line, writes them back (on-device backups in
`/Data/mnt-wt/speedtouch-backup`), and verifies — SHA-256 for the `.so`, content
for the script. The `.so` is a loaded library, so it is replaced via rename (no
"Text file busy"); changes show after a reboot. Fully reversible with
`--restore`.

Standalone port of [Omelnyk55 / nac_unchained](https://github.com/Omelnyk55/nac_unchained)
feature **05 (Speed & Touch)** — the two framerate parts — to 44.06. The 44.06
byte offset was re-derived for this firmware (the 44.07 library differs in size);
see the note below. The optional **"instant touch"** relay from feature 05 is
**not** included here: it ships a prebuilt ARM binary that needs separate vetting
before it goes near the car.

## Byte-patch detail (AA 60 fps, 44.06)

- File: `/usr/lib/ovip/Android/libAndroidAutoAppLogic.so` (1 609 752 bytes)
- Stock SHA-256: `b19f49e2…354839`
- Offset **`0xd97c0`**: `01` → `02` (the immediate of `mov r1,#1`, the AA frame
  divider). Located by the unique instruction window `2c 00 94 e5 01 10 a0 e3`
  (`ldr r0,[r4,#0x2c]; mov r1,#1`) followed by a `bl` — a single match in the
  file, byte-identical structure to the 44.07 patch site.
- Patched SHA-256: `ed58a591…4ed745` (verified: exactly one byte differs).

## Usage

```bash
python3 speedtouch-patch.py --check   192.168.4.2
python3 speedtouch-patch.py --install 192.168.4.2
python3 speedtouch-patch.py --reboot  192.168.4.2
```

`--check` shows both files' state. Revert with
`python3 speedtouch-patch.py --restore 192.168.4.2`.

See [../CREDITS.md](../CREDITS.md) and [../LICENSE](../LICENSE) (GPL-2.0).
