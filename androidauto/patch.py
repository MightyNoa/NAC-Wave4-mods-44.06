#!/usr/bin/env python3
# NAC-AndroidAuto-Fullscreen-44.06 - fullscreen Android Auto on a PSA/Stellantis
# NAC Wave 4, firmware 44.06.44.22 (NAC-r0). Port of afu1986's 44.07 "projection"
# patch (GPL-2.0), verified against the real 44.07 stock libraries. Ships NO
# Stellantis firmware. Risks (warranty, eCall, a non-booting NAC) are yours.
# Requires root+SSH. Busy files are replaced via rename; the QML lives on a
# read-only mmc partition (/mnt/mmc_ovip) that is remounted rw just for the write.
#
# Usage: python3 patch.py --check|--install|--restore|--reboot <ip>

import argparse, hashlib, json, os, subprocess, sys, tempfile

DATA = json.loads(r"""{
 "conn": {
  "dev": "/usr/bin/conn_AndroidAutoProjection.out",
  "stock": "925f8b7031868ecd40f979155e7dbb2dd687e8e9831f48cc8546e5045f9fc073",
  "patched": "b272b19813ffd48ade86bca3c4ba45f770b5ad1961d1b02f8aa0ce66258bd1fe",
  "edits": [
   [
    454536,
    "2600",
    "3c02"
   ],
   [
    454724,
    "0d0200ca",
    "00f020e3"
   ],
   [
    456832,
    "132d8de20b00a0e108c082e20320a0e30ca04ce20a10a0e17194feeb000050e3e8fdffdaf8119fe50a00a0e101108fe08394feebec319fe50a00a0e1",
    "03005ae300005703b400560348029d0500005003e3fdff1a1e0da0e3841300e3a4038de5a8138de5ac738de5b0638de5b4038de5b8138de5c6fdffea"
   ]
  ]
 },
 "lib": {
  "dev": "/usr/lib/ovip/AAuto/libAAutoHMILib.so.1.0.0",
  "stock": "9202daf5854c19a1da6fbfe579bc82111c3aefc0273979b0cf6d9a48d1d8ff9d",
  "patched": "9a540cb242bfa4665b032248bcda39d6b5cae8992e70d80b3f632746330ee357",
  "edits": [
   [
    247320,
    "050c",
    "1e0d"
   ],
   [
    256972,
    "1a52ffeb44c89fe50310a0e30060a0e10c008fe07051ffeb0610a0e170208de20430a0e370008de5050d8de27252ffebb8008de20c1088e274108de59a53ffeb086094e50030a0e334209de521ee8de22c31cde50310a0e10cc016e5080082e20c7094e50c208ee028318de52d31cde530318de534318de538318de53c318de5b8008de584008de284608de58c7102e588308de50c3016e5030080e0cd50ffeb",
    "240099e5000050e31800001a280099e5000050e31500001a2c0099e51e0d50e31200001a300099e52d0e50e30f00001a340099e5000050e30c00001a3c0099e51e0d50e30900001a400099e5381400e3010050e10500001a3c009de55a0f50e30200001ab400a0e3000060e2380089e5730100ea00f020e300f020e300f020e300f020e300f020e300f020e300f020e300f020e300f020e300f020e300f020e3"
   ],
   [
    354876,
    "7ef2feeb0310a0e30080a0e109008fe0d5f1feeb0810a0e10430a0e30a20a0e120a08de534008de50b00a0e1d6f2feeb38008de270f0feeb78a08de244008de21c008de51d9e8de20a00a0e1faf3feeba0c69fe5a0269fe50030a0e30310a0e10c4096e7ec30cde5e8308de5088084e2ed30cde578808de5f0308de5f4308de5",
    "000095e5050d50e30e00001a040095e5000050e30b00001a080095e53f1600e3010050e10700001a0c0095e5cf1200e3010050e10300001a0000a0e3000085e57f0700e3080085e5dc0000ea00f020e300f020e300f020e300f020e300f020e300f020e300f020e300f020e300f020e300f020e300f020e300f020e300f020e3"
   ]
  ]
 },
 "qml": {
  "dev": "/media/datastore/ui/HMIApplications/AAuto/qml/AAutoHMILib/INTERNET_0033SkinLogic.qml",
  "stock": "5eeabbf143009cebeec61a583678219310b887cc2062509d6ecf5b482f184537",
  "patched": "c12b2629b19e9f50df04c3f19612fb86da61cf4d971b282775349d506e0f5584",
  "insert_off": 909,
  "insert_text": "\n    // Offline research candidate for the exact WHD layout only.\n    readonly property bool nacLabWHD: ScreenInfo.displayCategory === ScreenInfo.WHD\n                                      && ScreenInfo.width === 1920 && ScreenInfo.height === 720\n    x: nacLabWHD ? 0 : (ScreenInfo.displayCategory === ScreenInfo.WHD ? 320 : 0)\n    width: nacLabWHD ? ScreenInfo.width\n                    : (ScreenInfo.displayCategory === ScreenInfo.WHD ? ScreenInfo.width - 640 : ScreenInfo.width)\n"
 },
 "config": {
  "dev": "/home/root/cfg",
  "content": "readFromFile=true\nscreenWidth=1920\nscreenHeight=1080\nwidthMargin=0\nheigthMargin=360\nvideoDPI=240\nvideoResolution=1080p\n"
 }
}""")
BACKUP_DIR = "/Data/mnt-wt/aa-fullscreen-backup"
EXPECT_VERSION = "44.06.44.22"
MODE    = {"conn":"0555","lib":"0555","qml":"0644","config":"0644"}
REMOUNT = {"qml":"/mnt/mmc_ovip"}   # files whose own mount must be remounted rw

class SSH:
    def __init__(self, host):
        self.host=host; self._d=tempfile.mkdtemp(prefix="nacaa-"); self.sock=os.path.join(self._d,"ctl")
    def _base(self):
        return ["ssh","-o","ControlMaster=auto","-o",f"ControlPath={self.sock}","-o","ControlPersist=120",
                "-o","StrictHostKeyChecking=accept-new",self.host]
    def run(self, cmd, **kw): return subprocess.run(self._base()+[cmd], **kw)
    def out(self, cmd):
        r=self.run(cmd, capture_output=True, text=True); return r.stdout.strip()
    def sha(self, path):
        o=self.out(f"sha256sum '{path}' 2>/dev/null || true").split(); return o[0] if o else None
    def exists(self, path): return self.out(f"[ -e '{path}' ] && echo y || echo n")=="y"
    def pull(self, path, dest):
        with open(dest,"wb") as f: subprocess.run(self._base()+[f"cat '{path}'"], stdout=f, check=True)
    def _put(self, src, path):
        with open(src,"rb") as f: subprocess.run(self._base()+[f"cat > '{path}'"], stdin=f, check=True)
    def put_replace(self, src, path, mode, remount=None):
        # temp next to target (same fs) -> chmod -> atomic rename over target.
        # Works on a busy executable. If 'remount', its mount is rw for the write.
        tmp=path+".nacu-new"
        if remount: self.run(f"mount -o remount,rw '{remount}'", capture_output=True)
        try:
            self._put(src, tmp)
            r=self.run(f"chmod {mode} '{tmp}' && mv -f '{tmp}' '{path}'", capture_output=True, text=True)
            if r.returncode!=0:
                self.run(f"rm -f '{tmp}'", capture_output=True)
                raise RuntimeError(r.stderr.strip() or "replace failed")
        finally:
            if remount: self.run(f"mount -o remount,ro '{remount}' 2>/dev/null", capture_output=True)
    def restore_from(self, bpath, path, remount=None):
        if remount: self.run(f"mount -o remount,rw '{remount}'", capture_output=True)
        try:
            self.run(f"cp -a '{bpath}' '{path}.nacu-new' && mv -f '{path}.nacu-new' '{path}'", capture_output=True)
        finally:
            if remount: self.run(f"mount -o remount,ro '{remount}' 2>/dev/null", capture_output=True)
    def close(self):
        try: subprocess.run(self._base()+["-O","exit"], capture_output=True)
        except Exception: pass

def sha_file(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for c in iter(lambda:f.read(65536), b""): h.update(c)
    return h.hexdigest()

def apply_bin(data, edits):
    b=bytearray(data)
    for off,bhex,ahex in edits:
        bb=bytes.fromhex(bhex); aa=bytes.fromhex(ahex)
        if bytes(b[off:off+len(bb)])!=bb: raise ValueError(f"before-bytes mismatch @ {off}")
        b[off:off+len(aa)]=aa
    return bytes(b)
def apply_qml(data, off, text): return data[:off]+text.encode("utf-8")+data[off:]
def base(p): return p.rsplit("/",1)[-1]

def warn_version(ssh):
    v=ssh.out("cat /etc/os-release 2>/dev/null | tr -d '\"'")
    print(f"  Firmware {EXPECT_VERSION} - OK." if EXPECT_VERSION in v
          else f"! Firmware does not look like {EXPECT_VERSION}. STOP unless you know what you are doing.")

def cmd_check(ssh):
    warn_version(ssh); ok=True
    for k in ("conn","lib","qml"):
        t=DATA[k]; h=ssh.sha(t["dev"])
        if h is None: print(f"  [MISSING]          {base(t['dev'])}"); ok=False
        elif h==t["stock"]: print(f"  [stock -> patchable] {base(t['dev'])}")
        elif h==t["patched"]: print(f"  [already patched]    {base(t['dev'])}")
        else: print(f"  [UNKNOWN hash]       {base(t['dev'])}  ({h})"); ok=False
    print(f"  [config present: {ssh.exists(DATA['config']['dev'])}]  {DATA['config']['dev']}")
    print("\n" + ("Looks good - run --install." if ok else "One or more files are not expected 44.06 stock. Do NOT --install."))
    return ok

def cmd_install(ssh, tmp, yes):
    warn_version(ssh); state={}
    for k in ("conn","lib","qml"):
        t=DATA[k]; h=ssh.sha(t["dev"])
        if h==t["stock"]: state[k]="stock"
        elif h==t["patched"]: state[k]="patched"
        else: print(f"ABORT: {base(t['dev'])} unexpected hash ({h}). Nothing changed."); return False
    if all(state[k]=="patched" for k in state) and ssh.exists(DATA["config"]["dev"]):
        print("Everything already patched and config present. Nothing to do."); return True
    if not yes:
        print("\nThis modifies system files on your car's head unit (Android Auto).")
        print(f"Originals are backed up to {BACKUP_DIR}. Risks are yours.")
        if input("Type 'yes' to continue: ").strip().lower() not in ("yes","ja"):
            print("Cancelled."); return False
    ssh.run(f"mount -o remount,rw / 2>/dev/null; mkdir -p {BACKUP_DIR}", capture_output=True)
    for k in ("conn","lib","qml"):
        t=DATA[k]
        if state[k]=="patched": print(f"  skip (already patched): {base(t['dev'])}"); continue
        local=os.path.join(tmp, base(t["dev"])); ssh.pull(t["dev"], local)
        if sha_file(local)!=t["stock"]: print(f"ABORT: pulled {base(t['dev'])} != stock hash."); return False
        raw=open(local,"rb").read()
        out=apply_qml(raw,t["insert_off"],t["insert_text"]) if k=="qml" else apply_bin(raw,t["edits"])
        pl=local+".patched"; open(pl,"wb").write(out)
        if sha_file(pl)!=t["patched"]: print(f"ABORT: patched {base(t['dev'])} != expected hash."); return False
        bpath=f"{BACKUP_DIR}/{base(t['dev'])}.orig"
        mnt=REMOUNT.get(k)
        if mnt: ssh.run(f"mount -o remount,rw '{mnt}'", capture_output=True)
        ssh.run(f"[ -e '{bpath}' ] || cp -a '{t['dev']}' '{bpath}'", capture_output=True)
        if mnt: ssh.run(f"mount -o remount,ro '{mnt}' 2>/dev/null", capture_output=True)
        try: ssh.put_replace(pl, t["dev"], MODE[k], remount=mnt)
        except Exception as e: print(f"ABORT: could not replace {base(t['dev'])}: {e}"); return False
        if ssh.sha(t["dev"])!=t["patched"]: print(f"ABORT: {base(t['dev'])} did not verify after writing."); return False
        print(f"  OK: {base(t['dev'])}")
    c=DATA["config"]
    if ssh.exists(c["dev"]):
        ssh.run(f"[ -e '{BACKUP_DIR}/cfg.orig' ] || cp -a '{c['dev']}' '{BACKUP_DIR}/cfg.orig'", capture_output=True)
    cf=os.path.join(tmp,"cfg"); open(cf,"w").write(c["content"]); ssh.put_replace(cf, c["dev"], MODE["config"])
    print(f"  OK: {c['dev']} (config written)")
    print("\nDone. Reboot the NAC (--reboot, or hold the phone button ~15 s), then plug in the phone and open Android Auto.")
    return True

def cmd_restore(ssh):
    ssh.run("mount -o remount,rw / 2>/dev/null", capture_output=True)
    for k in ("conn","lib","qml"):
        t=DATA[k]; bpath=f"{BACKUP_DIR}/{base(t['dev'])}.orig"
        if ssh.out(f"[ -e '{bpath}' ] && echo y || echo n")!="y":
            print(f"  no backup for {base(t['dev'])} - leaving as is"); continue
        ssh.restore_from(bpath, t["dev"], remount=REMOUNT.get(k))
        print(f"  restored {base(t['dev'])} -> {'OK' if ssh.sha(t['dev'])==t['stock'] else 'WARN hash'}")
    c=DATA["config"]
    if ssh.out(f"[ -e '{BACKUP_DIR}/cfg.orig' ] && echo y || echo n")=="y":
        ssh.restore_from(f"{BACKUP_DIR}/cfg.orig", c["dev"]); print("  restored cfg")
    else:
        ssh.run(f"rm -f '{c['dev']}'", capture_output=True); print(f"  removed {c['dev']} (absent on stock)")
    print("\nReboot the NAC (--reboot, or hold the phone button ~15 s).")
    return True

def cmd_reboot(ssh):
    print("Rebooting the NAC (the connection will drop; that is normal)...")
    ssh.run("sync; reboot -f >/dev/null 2>&1 &", capture_output=True)

def main():
    ap=argparse.ArgumentParser(description="Fullscreen Android Auto for NAC Wave 4, firmware 44.06.44.22.")
    g=ap.add_mutually_exclusive_group(required=True)
    for n in ("check","install","restore","reboot"): g.add_argument(f"--{n}", metavar="IP")
    ap.add_argument("--user", default="root"); ap.add_argument("--yes", action="store_true")
    a=ap.parse_args(); ip=a.check or a.install or a.restore or a.reboot
    ssh=SSH(f"{a.user}@{ip}")
    try:
        if a.check: ok=cmd_check(ssh)
        elif a.install:
            with tempfile.TemporaryDirectory(prefix="nacaa-") as tmp: ok=cmd_install(ssh,tmp,a.yes)
        elif a.restore: ok=cmd_restore(ssh)
        else: cmd_reboot(ssh); ok=True
    finally: ssh.close()
    sys.exit(0 if ok else 1)

if __name__=="__main__": main()
