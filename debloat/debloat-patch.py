#!/usr/bin/env python3
# NAC Debloat (thermometers off) - firmware 44.06.44.22.
#
# Stops the NAC's internal diagnostic/telemetry "thermometer" services. These
# background monitors (process/memory top, MQTT-health probe, free-RAM and
# free-disk statistics) report usage data and add load; they are not needed to
# drive, use CarPlay/Android Auto, radio or navigation. Turning them off frees a
# little CPU/RAM and stops the reporting.
#
# It patches NO binaries and ships NO Stellantis files. For each service it
# writes a tiny systemd drop-in (<unit>.service.d/nacu07-off.conf) that makes
# systemd skip the unit, then stops it. Fully reversible with --restore (removes
# the drop-ins; a reboot also brings everything back). This is a standalone port
# of Omelnyk55/nac_unchained feature 07 (Debloating), default profile, to 44.06.
#
# Usage: python3 debloat-patch.py --check|--install|--restore|--reboot <ip>
import argparse, os, subprocess, sys, tempfile

# The default-safe thermometer set (nac_unchained 07, default profile). These are
# diagnostics only; the heavier CEA/DLT log-level knobs are intentionally NOT here.
UNITS = [
    "top.service",                        # process top sampler
    "topmem.service",                     # memory top sampler
    "conn-mqtt-healthy-monitor.service",  # MQTT connectivity health probe
    "ovip-sys-gmem-info.service",         # graphics-memory statistics
    "ovip-sys-diskfree-statistic.service",# free-disk statistics
]
DROPIN = "nacu07-off.conf"
# ConditionNull=false -> systemd evaluates the unit's start condition as unmet and
# skips it ("condition failed", not "unit failed"); a clean, boot-persistent off.
CONF = ("# NAC Debloat (nac_unchained 07) - skip this diagnostic service.\n"
        "# Remove this file (or the whole .d dir) to restore stock behaviour.\n"
        "[Unit]\nConditionNull=false\n").encode()

def dropin_dir(unit): return f"/etc/systemd/system/{unit}.d"
def dropin_path(unit): return f"{dropin_dir(unit)}/{DROPIN}"

class SSH:
    def __init__(self, host):
        self.host=host; self._d=tempfile.mkdtemp(prefix="nacdb-"); self.sock=os.path.join(self._d,"ctl")
    def _base(self):
        return ["ssh","-o","ControlMaster=auto","-o",f"ControlPath={self.sock}","-o","ControlPersist=120",
                "-o","StrictHostKeyChecking=accept-new",self.host]
    def run(self, cmd, **kw): return subprocess.run(self._base()+[cmd], **kw)
    def out(self, cmd):
        r=self.run(cmd, capture_output=True, text=True); return r.stdout.strip()
    def known(self, unit):
        # Unit is known to systemd if list-unit-files or cat finds it.
        return self.out(f"systemctl cat '{unit}' >/dev/null 2>&1 && echo y || echo n")=="y"
    def has_dropin(self, unit):
        return self.out(f"[ -e '{dropin_path(unit)}' ] && echo y || echo n")=="y"
    def active(self, unit):
        return self.out(f"systemctl is-active '{unit}' 2>/dev/null")
    def put_dropin(self, unit):
        d=dropin_dir(unit); p=dropin_path(unit); tmp=p+".nacu-new"
        self.run(f"mkdir -p '{d}'", capture_output=True)
        r=subprocess.run(self._base()+[f"cat > '{tmp}'"], input=CONF)
        if r.returncode!=0: raise RuntimeError("write failed")
        r=self.run(f"chmod 0644 '{tmp}' && mv -f '{tmp}' '{p}'", capture_output=True, text=True)
        if r.returncode!=0:
            self.run(f"rm -f '{tmp}'", capture_output=True); raise RuntimeError(r.stderr.strip() or "replace failed")
    def close(self):
        try: subprocess.run(self._base()+["-O","exit"], capture_output=True)
        except Exception: pass

def cmd_check(ssh):
    any_known=False
    for u in UNITS:
        if not ssh.known(u):
            print(f"  [absent on this NAC]   {u}"); continue
        any_known=True
        state="off (nacu07)" if ssh.has_dropin(u) else "running stock"
        print(f"  [{state:>14}] {u}  (now: {ssh.active(u)})")
    if not any_known:
        print("\nNone of the expected services exist here - this may not be 44.06. Do NOT --install.")
        return False
    print("\nRun --install to turn the diagnostic services off (reversible).")
    return True

def cmd_install(ssh, yes):
    units=[u for u in UNITS if ssh.known(u)]
    if not units:
        print("ABORT: none of the expected services exist on this NAC. Nothing changed."); return False
    if not yes:
        print("\nThis turns OFF these NAC diagnostic services (reversible, no binaries touched):")
        for u in units: print(f"  - {u}")
        if input("Type 'yes' to continue: ").strip().lower() not in ("yes","ja"):
            print("Cancelled."); return False
    ssh.run("mount -o remount,rw / 2>/dev/null", capture_output=True)
    for u in units:
        try: ssh.put_dropin(u)
        except Exception as e: print(f"  FAIL {u}: {e}"); return False
    ssh.run("systemctl daemon-reload", capture_output=True)
    for u in units:
        ssh.run(f"systemctl stop '{u}' 2>/dev/null", capture_output=True)
    ok=all(ssh.has_dropin(u) for u in units)
    for u in units: print(f"  {'OK' if ssh.has_dropin(u) else 'WARN'}: {u} -> off")
    print("\nDone." + ("" if ok else " (some drop-ins missing - check above)"))
    print("No reboot needed; a reboot keeps them off too.")
    return ok

def cmd_restore(ssh):
    ssh.run("mount -o remount,rw / 2>/dev/null", capture_output=True)
    touched=False
    for u in UNITS:
        if ssh.has_dropin(u):
            ssh.run(f"rm -f '{dropin_path(u)}'", capture_output=True)
            ssh.run(f"rmdir '{dropin_dir(u)}' 2>/dev/null", capture_output=True)  # only if now empty
            touched=True
            print(f"  restored {u}")
    if not touched:
        print("  no nacu07 drop-ins found - nothing to restore"); return True
    ssh.run("systemctl daemon-reload", capture_output=True)
    for u in UNITS:
        if ssh.known(u): ssh.run(f"systemctl start '{u}' 2>/dev/null", capture_output=True)
    print("\nDiagnostic services restored (a reboot also fully resets systemd state).")
    return True

def cmd_reboot(ssh):
    print("Rebooting the NAC (the connection will drop; that is normal)...")
    ssh.run("sync; reboot -f >/dev/null 2>&1 &", capture_output=True)

def main():
    ap=argparse.ArgumentParser(description="Debloat (diagnostic services off) for NAC Wave 4, firmware 44.06.44.22.")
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
