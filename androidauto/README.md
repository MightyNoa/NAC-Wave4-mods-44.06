# Android Auto fullscreen — NAC Wave 4, firmware 44.06.44.22

Makes **Android Auto fill the whole 1920×720 screen** instead of the inset box
with wide side panels.

It patches, **in place on your unit** (pulling each file, applying a few bytes or
a short QML insert, verifying by SHA-256, keeping a backup):

| File | Effect |
|---|---|
| `usr/bin/conn_AndroidAutoProjection.out` | accept the 1080p frame and force the full-width geometry |
| `usr/lib/ovip/AAuto/libAAutoHMILib.so.1.0.0` | HMI sizing for 1920×720 |
| `…/AAuto/qml/AAutoHMILib/INTERNET_0033SkinLogic.qml` | draw the Android Auto picture at x=0, full width |
| `/home/root/cfg` | the NAC's own file-config (1080p frame, phone draws 1920×720 in it) — written, not patched |

These are [afu1986](https://github.com/afu1986/NAC-Carplay-AndroidAuto-fullscreen)'s
44.07 "projection" patches, ported to the 44.06.44.22 binaries (the 44.07 stock
libraries were used only as a reference to derive the 44.06 offsets).

## Usage

```bash
python3 patch.py --check   192.168.4.2    # 3 files "stock -> patchable", config absent
python3 patch.py --install 192.168.4.2
python3 patch.py --reboot  192.168.4.2    # or hold the physical phone button ~15 s
```
Then plug in the Android phone and open Android Auto. Restore with
`python3 patch.py --restore 192.168.4.2`.

## The side panels

This tool makes the **picture** full-width, but the NAC still draws its own status
bar and climate panel over the sides (and grabs touch there). To hide them while
Android Auto is on screen and let touches through, also install
[`../sidebar/`](../sidebar/). CarPlay is not affected by either tool.

See [../CREDITS.md](../CREDITS.md) and [../LICENSE](../LICENSE) (GPL-2.0).
