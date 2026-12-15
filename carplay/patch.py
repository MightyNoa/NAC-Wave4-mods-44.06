#!/usr/bin/env python3
# NAC-CarPlay-Fullscreen-44.06 — fullscreen Apple CarPlay on a PSA/Stellantis
# NAC Wave 4 running firmware 44.06.44.22 (NAC-r0).
#
# Copyright (C) 2026  the NAC-CarPlay-Fullscreen-44.06 contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU General Public License version 2 as published by
# the Free Software Foundation. See the LICENSE file.
#
# This program is distributed in the hope that it will be useful, but WITHOUT
# ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or
# FITNESS FOR A PARTICULAR PURPOSE.
#
# It ships NO Stellantis firmware. It patches a handful of bytes in libraries
# that already live on YOUR head unit, after you have root (see the README).
# Risks (warranty, eCall, a bricked NAC) are yours. Use at your own risk.

"""Fullscreen CarPlay patcher for NAC Wave 4, firmware 44.06.44.22.

Usage:
  python3 patch.py --check   <ip>     # read-only: are the libraries patchable?
  python3 patch.py --install <ip>     # back up + apply the patch
  python3 patch.py --restore <ip>     # put the original libraries back
  python3 patch.py --reboot  <ip>     # force a NAC reboot (sync; reboot -f)

The tool talks to the head unit over SSH (root). It opens ONE multiplexed SSH
connection, so you type your root password only once per run. It pulls each
target library to a temp dir, verifies the known-good SHA-256, patches the
exact bytes locally, verifies the result, backs up the original ON the device,
then writes the patched copy back and verifies it again. Nothing is changed if
any hash is unexpected.
"""

import argparse
import hashlib
import os
import subprocess
import sys
import tempfile

# --- the patch table ---------------------------------------------------------
# Per library: device path, stock SHA-256 (44.06.44.22_r0), patched SHA-256,
# and the byte patches (name, file offset, before-hex, after-hex).
# Offsets/values ported from smeukinou/AugmentedNacWave4 (44.07) and verified
# against the 44.06 binaries by matching the exact byte windows and the ELF
# symbol at each site. See README "How it works".
PATCHES = [
    (
        "/usr/share/ovip/CarPlayHMILib/libCarPlayHMILib.so.1.0.0",
        "d42206d268a5830023f14f9dc6a5445984767a574d37e1b3bc75b257f1f6924d",
        "96feb65ecdb3555715a829e0d158631583f3b10624fc68268351dc34324b9377",
        [
            ("A  isOffsetNeeded   (drop 40px side margins)", 0x32170,
             "0170a093", "0070a093"),
            ("B  getVisibleArea   (force 1920x720 area)", 0x3F52C,
             "0120a01308109ce50220a0030500a0e1cce18de58158ffeb",
             "cce18de50000a0e30010a0e37f2700e3cf3200e30f0085e8"),
            ("C  getScreenSize    (force 1920x720 size)", 0x43868,
             "f04f2de981df4de2ec6b9fe5137e8de2e83b9fe560808de2",
             "0010a0e30020a0e37f3700e3cfc200e30e1080e81eff2fe1"),
        ],
    ),
    (
        "/usr/lib/ovip/Conn/libCarPlayAL.so.1.0.0",
        "e436e7bce9973174b7040797957a845e30e312ae774404bb9ed87ea76e2d4b1a",
        "28fdbe64fef6bca0afda7c69b343da48290b9839b6011b897b87c1ade1499ce9",
        [
            ('D  setScreenType 12.3"  (183 -> 288 mm)', 0x958A8,
             "b780a0e3", "128ea0e3"),
            ('E  setScreenType 10.25" (153 -> 243 mm)', 0x96540,
             "9980a0e3", "f380a0e3"),
        ],
    ),
    (
        "/usr/lib/ovip/HMIInternal/HMIInternalApplication/libHMIInternalApplication.so.1.0.0",
        "5c6657d3ccad1ee0a0239b1a1952ebe86c24fa1507b5da8f4fe7bfe1c6be1c9d",
        "6470f091d1a3f307a81e6dcab3c42d53ebfe68749a612d98a2559ff2bd6495d9",
        [
            ("F  isStatusLineAllowed (hide status bar + free side touch)", 0x1DE2C,
             "000052e3000098e524008de50600001a244095e5060054e37100000a070054e3040054137040d5050000000a0140a0e3",
             "244095e5000098e524008de5070054e3040054137040d5050400000a060054e374409505010054030040a0030140a013"),
        ],
    ),
]

BACKUP_DIR = "/Data/mnt-wt/nac-fullscreen-backup"
EXPECT_VERSION = "44.06.44.22"


# --- ssh plumbing (one multiplexed connection) -------------------------------
class SSH:
    def __init__(self, host):
        self.host = host
        self._sockdir = tempfile.mkdtemp(prefix="nacfs-")
        self.sock = os.path.join(self._sockdir, "ctl")

    def _base(self):
        return [
            "ssh",
            "-o", "ControlMaster=auto",
            "-o", f"ControlPath={self.sock}",
            "-o", "ControlPersist=120",
            "-o", "StrictHostKeyChecking=accept-new",
            self.host,
        ]

    def run(self, cmd, **kw):
        return subprocess.run(self._base() + [cmd], **kw)

    def out(self, cmd):
        r = self.run(cmd, capture_output=True, text=True)
        return r.stdout.strip()

    def sha(self, path):
        o = self.out(f"sha256sum '{path}' 2>/dev/null || true").split()
        return o[0] if o else None

    def pull(self, path, dest):
        with open(dest, "wb") as f:
            subprocess.run(self._base() + [f"cat '{path}'"], stdout=f, check=True)

    def push(self, src, path):
        with open(src, "rb") as f:
            subprocess.run(self._base() + [f"cat > '{path}'"], stdin=f, check=True)

    def close(self):
        try:
            subprocess.run(self._base() + ["-O", "exit"],
                           capture_output=True)
        except Exception:
            pass
        try:
            os.remove(self.sock)
        except OSError:
            pass
        try:
            os.rmdir(self._sockdir)
        except OSError:
            pass


def sha_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def apply_patches(data, patchlist):
    b = bytearray(data)
    for name, off, bef, aft in patchlist:
        bb = bytes.fromhex(bef)
        aa = bytes.fromhex(aft)
        if bytes(b[off:off + len(bb)]) != bb:
            raise ValueError(f"before-bytes do not match at {name} (0x{off:x})")
        b[off:off + len(aa)] = aa
    return bytes(b)


def base(path):
    return path.rsplit("/", 1)[-1]


# --- commands ----------------------------------------------------------------
def warn_version(ssh):
    v = ssh.out("cat /etc/os-release 2>/dev/null | sed -n 's/^VERSION_ID=//p' | tr -d '\"'")
    if not v:
        print("! Could not read the firmware version; continuing.")
    elif EXPECT_VERSION not in v:
        print(f"! This NAC reports firmware {v}, not {EXPECT_VERSION}.")
        print("  The byte offsets are only validated for 44.06.44.22. STOP unless you know what you are doing.")
    else:
        print(f"  Firmware {v} — OK.")


def cmd_check(ssh):
    warn_version(ssh)
    all_stock = True
    for path, stock, patched, _ in PATCHES:
        h = ssh.sha(path)
        if h is None:
            print(f"  [MISSING] {path}")
            all_stock = False
        elif h == stock:
            print(f"  [stock -> patchable] {base(path)}")
        elif h == patched:
            print(f"  [already patched]     {base(path)}")
        else:
            print(f"  [UNKNOWN hash]        {base(path)}  ({h})")
            all_stock = False
    print()
    if all_stock:
        print("Looks good. Run with --install to apply (a backup is made first).")
    else:
        print("One or more libraries are not the expected 44.06.44.22 stock files.")
        print("Do NOT --install. Open an issue with your --check output and firmware version.")
    return all_stock


def cmd_install(ssh, tmp, assume_yes):
    warn_version(ssh)
    # classify
    state = []
    for path, stock, patched, patchlist in PATCHES:
        h = ssh.sha(path)
        if h == stock:
            state.append("stock")
        elif h == patched:
            state.append("patched")
        else:
            print(f"ABORT: {base(path)} has an unexpected hash ({h}). Nothing changed.")
            return False
    if all(s == "patched" for s in state):
        print("All libraries are already patched. Nothing to do.")
        return True

    if not assume_yes:
        print()
        print("This will modify system libraries on your car's head unit.")
        print("Risks (warranty, eCall, a bricked NAC) are yours. Originals are backed up to")
        print(f"  {BACKUP_DIR}")
        if input("Type 'yes' to continue: ").strip().lower() not in ("yes", "ja"):
            print("Cancelled.")
            return False

    ssh.run("mount -o remount,rw / 2>/dev/null; mkdir -p " + BACKUP_DIR,
            capture_output=True)

    for (path, stock, patched, patchlist), st in zip(PATCHES, state):
        if st == "patched":
            print(f"  skip (already patched): {base(path)}")
            continue
        local = os.path.join(tmp, base(path))
        ssh.pull(path, local)
        if sha_file(local) != stock:
            print(f"ABORT: pulled {base(path)} did not match the stock hash.")
            return False
        out = apply_patches(open(local, "rb").read(), patchlist)
        pl = local + ".patched"
        open(pl, "wb").write(out)
        if sha_file(pl) != patched:
            print(f"ABORT: patched {base(path)} did not match the expected hash.")
            return False
        # back up the on-device original (never overwrite an existing backup)
        bpath = f"{BACKUP_DIR}/{base(path)}.orig"
        ssh.run(f"[ -e '{bpath}' ] || cp -a '{path}' '{bpath}'", capture_output=True)
        ssh.push(pl, path)
        if ssh.sha(path) != patched:
            print(f"ABORT: {base(path)} on the device did not verify after writing.")
            return False
        for name, off, _, _ in patchlist:
            print(f"    patched {name}")
        print(f"  OK: {base(path)}")

    print()
    print("Done. Reboot the NAC to load the patched libraries:")
    print("  hold the physical PHONE button ~15 s until the screen goes black,")
    print("  or run:  python3 patch.py --reboot <ip>")
    return True


def cmd_restore(ssh):
    changed = False
    ssh.run("mount -o remount,rw / 2>/dev/null", capture_output=True)
    for path, stock, patched, _ in PATCHES:
        bpath = f"{BACKUP_DIR}/{base(path)}.orig"
        has = ssh.out(f"[ -e '{bpath}' ] && echo yes || echo no")
        if has != "yes":
            print(f"  no backup for {base(path)} — leaving as is")
            continue
        ssh.run(f"cat '{bpath}' > '{path}'", capture_output=True)
        h = ssh.sha(path)
        ok = "OK" if h == stock else f"WARNING hash {h}"
        print(f"  restored {base(path)} -> {ok}")
        changed = True
    if changed:
        print("\nReboot the NAC (hold the phone button ~15 s, or --reboot).")
    return True


def cmd_reboot(ssh):
    print("Rebooting the NAC (the connection will drop; that is normal)...")
    ssh.run("sync; reboot -f >/dev/null 2>&1 &", capture_output=True)


def main():
    ap = argparse.ArgumentParser(description="Fullscreen CarPlay for NAC Wave 4, firmware 44.06.44.22.")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--check", metavar="IP", help="read-only check")
    g.add_argument("--install", metavar="IP", help="back up and apply the patch")
    g.add_argument("--restore", metavar="IP", help="restore the original libraries")
    g.add_argument("--reboot", metavar="IP", help="force a NAC reboot")
    ap.add_argument("--user", default="root", help="SSH user (default: root)")
    ap.add_argument("--yes", action="store_true", help="skip the confirmation prompt on --install")
    args = ap.parse_args()

    ip = args.check or args.install or args.restore or args.reboot
    ssh = SSH(f"{args.user}@{ip}")
    try:
        if args.check:
            ok = cmd_check(ssh)
        elif args.install:
            with tempfile.TemporaryDirectory(prefix="nacfs-") as tmp:
                ok = cmd_install(ssh, tmp, args.yes)
        elif args.restore:
            ok = cmd_restore(ssh)
        else:
            cmd_reboot(ssh)
            ok = True
    finally:
        ssh.close()
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
