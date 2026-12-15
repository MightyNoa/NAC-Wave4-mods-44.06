# Android Auto side-panel fix — NAC Wave 4, firmware 44.06.44.22

The companion to [`../androidauto/`](../androidauto/). After the picture is
full-width, the NAC still draws its native **status bar (left)** and **climate
panel (right)** over Android Auto, and those strips swallow your touches. This
hides them **while Android Auto fills the screen** and lets touches through, so
Android Auto is truly edge-to-edge. The moment you leave Android Auto, the panels
come back. **CarPlay is not touched.**

## How it works

- A small QML block is inserted into the four NAC status-panel files
  (`…/HMIInternalApplication/qml/StatusBar/[LR]WHDScreenUILogicZ5*.qml`), read
  **from your unit** (the tool ships no stock QML). While a flag file says a
  projection fills the screen, the panel hides itself and calls
  `screenManager.allowClickThrough()`.
- A tiny **watcher service** (`projection-watch.sh`) sets that flag by reading the
  NAC's on-screen "zone table", so the panels only hide while Android Auto is
  actually shown.

The block, the watcher and the idea are
[Omelnyk55 / nac_unchained](https://github.com/Omelnyk55/nac_unchained)'s, adapted
to 44.06. The four panel files are backed up; the watcher installs to
`/home/root/nacu-sidebar/` and `/etc`.

## Usage

```bash
python3 sidebar-patch.py --check   192.168.4.2    # 4 panels "stock -> patchable"
python3 sidebar-patch.py --install 192.168.4.2
python3 sidebar-patch.py --reboot  192.168.4.2    # or hold the phone button ~15 s
```
Then open Android Auto: the side panels disappear and the edges respond to touch.
Restore with `python3 sidebar-patch.py --restore 192.168.4.2`.

If the panels do not hide, check the watcher on the NAC: `cat /tmp/nacu-projection`
(should be `1` while Android Auto fills the screen) and `tail /tmp/nacu-projection.log`.

See [../CREDITS.md](../CREDITS.md) and [../LICENSE](../LICENSE) (GPL-2.0).
