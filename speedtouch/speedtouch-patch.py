#!/usr/bin/env python3
# NAC Speed (60 fps) - firmware 44.06.44.22.
#
# Makes the NAC render smoothly at the panel's full refresh instead of half:
#   1) Android Auto 60 fps  - one byte in libAndroidAutoAppLogic.so (the frame
#      divider: mov r1,#1 -> mov r1,#2), so the AA projection is no longer capped.
#   2) Full system framerate - the stock throttle script
#      /usr/bin/ovip-sys-framerate-reduction.sh sets newFramerate="2" (every 2nd
#      refresh); we set "1" (every refresh), so the whole UI runs at full rate.
#
# It ships NO Stellantis files: it reads both files FROM your unit, changes the
# one byte / the one line, writes them back (on-device backups), and verifies by
# SHA-256 (the .so) / by content (the script). The .so is a loaded library, so it
# is replaced via rename (no "Text file busy"); changes show after a reboot.
# Fully reversible with --restore. This is a standalone port of Omelnyk55/
# nac_unchained feature 05 (the two framerate parts) to 44.06. The optional
# "instant touch" relay from that feature is NOT included here (it ships a
# prebuilt binary that must be vetted separately).
#
# Usage: python3 speedtouch-patch.py --check|--install|--restore|--reboot <ip>
import argparse, hashlib, os, subprocess, sys, tempfile

# --- AA 60fps: single-byte patch in the Android Auto app-logic library ---------
AAL = {
    "dev":     "/usr/lib/ovip/Android/libAndroidAutoAppLogic.so",
    "stock":   "b19f49e2b51245ab45604a8394f5919d1381365a3db2e40ab5d5a80009354839",
    "patched": "ed58a591a78942693fe874f5d6222c1bce25da6f554dd31c4666ba857c4ed745",
    "off":     890816,   # 0xd97c0 - immediate low byte of "mov r1,#1" at the frame divider
    "before":  0x01,
    "after":   0x02,
}
# --- Full system framerate: one-line edit of the throttle script ---------------
FR = {
    "dev":   "/usr/bin/ovip-sys-framerate-reduction.sh",
    "stock": '  newFramerate="2"',
    "ours":  '  newFramerate="1"  # NACU 05-speed-touch: every refresh, 49 Hz (stock "2")',
}
BACKUP_DIR = "/Data/mnt-wt/speedtouch-backup"

class SSH:
    def __init__(self, host):
        self.host=host; self._d=tempfile.mkdtemp(prefix="nacst-"); self.sock=os.path.join(self._d,"ctl")
    def _base(self):
        return ["ssh","-o","ControlMaster=auto","-o",f"ControlPath={self.sock}","-o","ControlPersist=120",
                "-o","StrictHostKeyChecking=accept-new",self.host]
    def run(self, cmd, **kw): return subprocess.run(self._base()+[cmd], **kw)
    def out(self, cmd):
        r=self.run(cmd, capture_output=True, text=True); return r.stdout.strip()
    def sha(self, path):
        o=self.out(f"sha256sum '{path}' 2>/dev/null || true").split(); return o[0] if o else None
    def read_bytes(self, path):
        r=subprocess.run(self._base()+[f"cat '{path}'"], capture_output=True); return r.stdout
    def exists(self, path):
        return self.out(f"[ -e '{path}' ] && echo y || echo n")=="y"
    def put_replace(self, content_bytes, path, mode):
        tmp=path+".nacu-new"
        subprocess.run(self._base()+[f"cat > '{tmp}'"], input=content_bytes, check=True)
        r=self.run(f"chmod {mode} '{tmp}' && mv -f '{tmp}' '{path}'", capture_output=True, text=True)
        if r.returncode!=0:
            self.run(f"rm -f '{tmp}'", capture_output=True); raise RuntimeError(r.stderr.strip() or "replace failed")
    def close(self):
        try: subprocess.run(self._base()+["-O","exit"], capture_output=True)
        except Exception: pass

def base(p): return p.rsplit("/",1)[-1]

def patch_aal(raw):
    b=bytearray(raw)
    if AAL["off"]>=len(b) or b[AAL["off"]]!=AAL["before"]: return None
    b[AAL["off"]]=AAL["after"]; return bytes(b)

# ---- AA 60fps ---------------------------------------------------------------
def aal_state(ssh):
    h=ssh.sha(AAL["dev"])
    if h is None: return "missing", h
    if h==AAL["stock"]: return "stock", h
    if h==AAL["patched"]: return "patched", h
    return "unknown", h

def aal_check(ssh):
    s,h=aal_state(ssh)
    msg={"missing":"  [MISSING] AA 60fps lib",
         "stock":"  [stock -> patchable] AA 60fps lib",
         "patched":"  [already 60fps]      AA 60fps lib",
         "unknown":f"  [UNKNOWN hash] AA 60fps lib ({h})"}[s]
    print(msg); return s

def aal_install(ssh):
    s,h=aal_state(ssh)
    if s=="patched": print("  AA 60fps: already patched"); return True
    if s!="stock": print(f"  AA 60fps: ABORT, unexpected hash ({h}) - skipped"); return False
    raw=ssh.read_bytes(AAL["dev"])
    if hashlib.sha256(raw).hexdigest()!=AAL["stock"]: print("  AA 60fps: ABORT, pulled lib != stock"); return False
    out=patch_aal(raw)
    if out is None or hashlib.sha256(out).hexdigest()!=AAL["patched"]:
        print("  AA 60fps: ABORT, patched lib != expected hash"); return False
    bpath=f"{BACKUP_DIR}/{base(AAL['dev'])}.orig"
    ssh.run(f"[ -e '{bpath}' ] || cp -a '{AAL['dev']}' '{bpath}'", capture_output=True)
    try: ssh.put_replace(out, AAL["dev"], "0555")
    except Exception as e: print(f"  AA 60fps: ABORT, write failed: {e}"); return False
    if ssh.sha(AAL["dev"])!=AAL["patched"]: print("  AA 60fps: ABORT, did not verify after write"); return False
    print("  OK: AA 60fps lib patched"); return True

def aal_restore(ssh):
    bpath=f"{BACKUP_DIR}/{base(AAL['dev'])}.orig"
    if ssh.exists(bpath):
        ssh.run(f"cp -a '{bpath}' '{AAL['dev']}.nacu-new' && mv -f '{AAL['dev']}.nacu-new' '{AAL['dev']}'", capture_output=True)
        print(f"  AA 60fps: restored -> {'OK' if ssh.sha(AAL['dev'])==AAL['stock'] else 'WARN hash'}"); return True
    # no backup: reverse the byte directly if currently patched
    s,_=aal_state(ssh)
    if s=="patched":
        raw=ssh.read_bytes(AAL["dev"]); b=bytearray(raw)
        if b[AAL["off"]]==AAL["after"]:
            b[AAL["off"]]=AAL["before"]
            if hashlib.sha256(bytes(b)).hexdigest()==AAL["stock"]:
                try: ssh.put_replace(bytes(b), AAL["dev"], "0555"); print("  AA 60fps: reverted byte -> OK"); return True
                except Exception as e: print(f"  AA 60fps: revert write failed: {e}"); return False
        print("  AA 60fps: WARN, could not reverse byte"); return False
    print("  AA 60fps: nothing to restore"); return True

# ---- Full framerate (text line) ---------------------------------------------
def fr_state(ssh):
    if not ssh.exists(FR["dev"]): return "missing"
    txt=ssh.read_bytes(FR["dev"]).decode("utf-8","replace")
    if FR["ours"] in txt: return "patched"
    if FR["stock"] in txt: return "stock"
    return "unknown"

def fr_check(ssh):
    s=fr_state(ssh)
    msg={"missing":"  [MISSING] framerate script",
         "stock":"  [stock -> patchable] framerate script",
         "patched":"  [already full rate]  framerate script",
         "unknown":"  [UNKNOWN content] framerate script"}[s]
    print(msg); return s

def fr_install(ssh):
    s=fr_state(ssh)
    if s=="patched": print("  full rate: already patched"); return True
    if s!="stock": print(f"  full rate: ABORT, script not as expected ({s}) - skipped"); return False
    txt=ssh.read_bytes(FR["dev"]).decode("utf-8","replace")
    if txt.count(FR["stock"])!=1: print("  full rate: ABORT, stock line not unique"); return False
    new=txt.replace(FR["stock"], FR["ours"], 1).encode()
    bpath=f"{BACKUP_DIR}/{base(FR['dev'])}.orig"
    ssh.run(f"[ -e '{bpath}' ] || cp -a '{FR['dev']}' '{bpath}'", capture_output=True)
    try: ssh.put_replace(new, FR["dev"], "0755")
    except Exception as e: print(f"  full rate: ABORT, write failed: {e}"); return False
    if fr_state(ssh)!="patched": print("  full rate: ABORT, did not verify after write"); return False
    print("  OK: full framerate set"); return True

def fr_restore(ssh):
    bpath=f"{BACKUP_DIR}/{base(FR['dev'])}.orig"
    if ssh.exists(bpath):
        ssh.run(f"cp -a '{bpath}' '{FR['dev']}.nacu-new' && mv -f '{FR['dev']}.nacu-new' '{FR['dev']}'", capture_output=True)
        print(f"  full rate: restored -> {'OK' if fr_state(ssh)=='stock' else 'WARN'}"); return True
    if fr_state(ssh)=="patched":
        txt=ssh.read_bytes(FR["dev"]).decode("utf-8","replace").replace(FR["ours"], FR["stock"], 1).encode()
        try: ssh.put_replace(txt, FR["dev"], "0755"); print("  full rate: reverted line -> OK"); return True
        except Exception as e: print(f"  full rate: revert write failed: {e}"); return False
    print("  full rate: nothing to restore"); return True

# ---- commands ---------------------------------------------------------------
def cmd_check(ssh):
    a=aal_check(ssh); f=fr_check(ssh)
    bad = a=="unknown" or f=="unknown"
    if bad: print("\nOne or more files are not the expected 44.06.44.22 version. Do NOT --install.")
    else:   print("\nRun --install to enable 60 fps (reversible).")
    return not bad

def cmd_install(ssh, yes):
    if not yes:
        print("\nThis enables full-rate (60 fps) rendering on the NAC:")
        print("  - one byte in the Android Auto app-logic library")
        print("  - one line in the system framerate script")
        print(f"On-device backups go in {BACKUP_DIR}. Reversible with --restore. CarPlay/AA data untouched.")
        if input("Type 'yes' to continue: ").strip().lower() not in ("yes","ja"):
            print("Cancelled."); return False
    ssh.run(f"mount -o remount,rw / 2>/dev/null; mkdir -p {BACKUP_DIR}", capture_output=True)
    ok1=aal_install(ssh); ok2=fr_install(ssh)
    print("\nDone." if (ok1 and ok2) else "\nFinished with warnings (see above).")
    print("Reboot the NAC (hold the phone button ~15 s) for the new framerate.")
    return ok1 and ok2

def cmd_restore(ssh):
    ssh.run("mount -o remount,rw / 2>/dev/null", capture_output=True)
    ok1=aal_restore(ssh); ok2=fr_restore(ssh)
    print("\nReboot the NAC (hold the phone button ~15 s).")
    return ok1 and ok2

def cmd_reboot(ssh):
    print("Rebooting the NAC (the connection will drop; that is normal)...")
    ssh.run("sync; reboot -f >/dev/null 2>&1 &", capture_output=True)

def main():
    ap=argparse.ArgumentParser(description="60 fps (speed) for NAC Wave 4, firmware 44.06.44.22.")
    g=ap.add_mutually_exclusive_group(required=True)
    for n in ("check","install","restore","reboot"): g.add_argument(f"--{n}", metavar="IP")
    ap.add_argument("--user", default="root"); ap.add_argument("--yes", action="store_true")
    a=ap.parse_args(); ip=a.check or a.install or a.restore or a.reboot
    ssh=SSH(f"{a.user}@{ip}")
    try:
        if a.check: ok=cmd_check(ssh)
        elif a.install: ok=cmd_install(ssh,a.yes)
        elif a.restore: ok=cmd_restore(ssh)
        else: cmd_reboot(ssh); ok=True
    finally: ssh.close()
    sys.exit(0 if ok else 1)
if __name__=="__main__": main()
