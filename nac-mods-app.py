#!/usr/bin/env python3
# NAC Wave 4 mods — desktop app (Windows / macOS / Linux).
# A small Tkinter front-end for the command-line tools in this repo. It tests the
# connection to your NAC, sets up a one-time SSH key so you never type the root
# password again, and gives every mod a Check / Install / Restore button with a
# live log. It does NOT replace the tools: it just runs them (python3 <tool>.py
# --check/--install/--restore/--reboot <ip>) so their behaviour and safety
# (on-device backup, SHA-256 verify, --restore) are exactly the same.
#
# Needs only Python 3 (Tkinter ships with it) and the `ssh` command (built into
# Windows 10+, macOS and Linux). No packages to install.
#
# Run it:  python3 nac-mods-app.py      (or double-click a launcher, see README)
import os, sys, socket, subprocess, threading, queue, shutil, tempfile, platform
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog

FROZEN   = getattr(sys, "frozen", False)   # True inside a PyInstaller .app/.exe
APP_DIR  = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
HOME     = os.path.expanduser("~")
SSH_DIR  = os.path.join(HOME, ".ssh")
KEY      = os.path.join(SSH_DIR, "nac_mods_ed25519")
KNOWN    = os.path.join(SSH_DIR, "nac_mods_known_hosts")
CFG      = os.path.join(SSH_DIR, "config")
CFG_BEGIN, CFG_END = "# >>> nac-mods >>>", "# <<< nac-mods <<<"
IS_WIN   = platform.system() == "Windows"
IS_MAC   = platform.system() == "Darwin"

# folder, script, short name, one-line description, reboot-needed-after-install?
MODS = [
    ("carplay",    "carplay/patch.py",             "CarPlay fullscreen",      "Apple CarPlay across the whole screen",                      True),
    ("androidauto","androidauto/patch.py",         "Android Auto fullscreen", "Android Auto across the whole screen",                       True),
    ("sidebar",    "sidebar/sidebar-patch.py",     "AA side panels + touch",  "Hide the native side panels while AA fills the screen",      True),
    ("autostart",  "autostart/01-autostart.py",    "Android Auto autostart",  "AA starts by itself when you plug the phone in",             False),
    ("speedtouch", "speedtouch/speedtouch-patch.py","60 fps",                 "Render at the panel's full refresh for a smooth UI",         True),
    ("debloat",    "debloat/debloat-patch.py",     "Debloat",                 "Turn off internal diagnostic / telemetry services",          False),
]

# ---- ssh plumbing ---------------------------------------------------------
def ssh_base(ip):
    return ["ssh", "-i", KEY, "-o", "IdentitiesOnly=yes", "-o", "BatchMode=yes",
            "-o", "ConnectTimeout=6", "-o", "StrictHostKeyChecking=accept-new",
            "-o", f"UserKnownHostsFile={KNOWN}", f"root@{ip}"]

def tcp_open(ip, port=22, timeout=4):
    try:
        with socket.create_connection((ip, port), timeout=timeout):
            return True
    except OSError:
        return False

def have_key():
    return os.path.exists(KEY) and os.path.exists(KEY + ".pub")

def ensure_key():
    os.makedirs(SSH_DIR, exist_ok=True)
    try: os.chmod(SSH_DIR, 0o700)
    except OSError: pass
    if not have_key():
        subprocess.run(["ssh-keygen", "-t", "ed25519", "-N", "", "-f", KEY, "-C", "nac-mods"],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def write_ssh_config():
    """Make the plain command-line tools key-based too, by adding a Host block
    for the open-my-nac range to ~/.ssh/config (idempotent, between markers)."""
    os.makedirs(SSH_DIR, exist_ok=True)
    block = (f"{CFG_BEGIN}\n"
             f"Host 192.168.4.*\n"
             f"    User root\n"
             f"    IdentityFile {KEY}\n"
             f"    IdentitiesOnly yes\n"
             f"    StrictHostKeyChecking accept-new\n"
             f"    UserKnownHostsFile {KNOWN}\n"
             f"{CFG_END}\n")
    old = ""
    if os.path.exists(CFG):
        with open(CFG) as f: old = f.read()
    if CFG_BEGIN in old and CFG_END in old:
        pre = old.split(CFG_BEGIN)[0]
        post = old.split(CFG_END, 1)[1]
        new = pre.rstrip("\n") + ("\n\n" if pre.strip() else "") + block + post.lstrip("\n")
    else:
        new = (old.rstrip("\n") + "\n\n" if old.strip() else "") + block
    with open(CFG, "w") as f: f.write(new)
    try: os.chmod(CFG, 0o600)
    except OSError: pass

def key_install_command(ip):
    with open(KEY + ".pub") as f: pub = f.read().strip()
    # One line the user runs in a real terminal, typing the root password once.
    return (f'ssh -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile="{KNOWN}" root@{ip} '
            f'"umask 077; mkdir -p /home/root/.ssh; '
            f'echo \'{pub}\' >> /home/root/.ssh/authorized_keys; '
            f'sort -u /home/root/.ssh/authorized_keys -o /home/root/.ssh/authorized_keys; '
            f'echo; echo === KEY INSTALLED - you can close this window ==="')

def open_in_terminal(cmd):
    """Open a real terminal window running cmd, so ssh can prompt for the
    password once. Returns True if a terminal was launched."""
    try:
        if IS_WIN:
            full = cmd + ' & echo. & pause'
            subprocess.Popen(["cmd", "/c", "start", "NAC key setup", "cmd", "/k", full])
            return True
        if IS_MAC:
            script = 'tell application "Terminal"\nactivate\ndo script "%s"\nend tell' % cmd.replace('\\','\\\\').replace('"','\\"')
            subprocess.Popen(["osascript", "-e", script]); return True
        for term in ("x-terminal-emulator", "gnome-terminal", "konsole", "xterm"):
            if shutil.which(term):
                if term == "gnome-terminal":
                    subprocess.Popen([term, "--", "bash", "-c", cmd + "; echo; read -p 'Enter to close...'"])
                else:
                    subprocess.Popen([term, "-e", f"bash -c \"{cmd}; echo; read -p 'Enter to close...'\""])
                return True
    except Exception:
        return False
    return False

def classify(text, rc):
    t = text.lower()
    if rc != 0 or "abort" in t or "error" in t:
        if "unknown hash" in t: return ("warn", "Unknown firmware — do NOT install")
        return ("err", "Error — see log")
    if "unknown hash" in t or "missing" in t:   return ("warn", "Unknown / do not install")
    if "already" in t or "already recoloured" in t: return ("ok", "Installed")
    if "installed" in t and "not installed" not in t: return ("ok", "Installed")
    if ("off" in t or "patched" in t) and "stock" not in t: return ("ok", "Installed")
    if "stock" in t:  return ("ready", "Not installed (ready)")
    return ("none", "Checked — see log")

# ---- the app --------------------------------------------------------------
class App:
    def __init__(self, root):
        self.root = root
        self.q = queue.Queue()
        self.busy = False
        root.title("NAC Wave 4 mods")
        root.minsize(760, 640)
        self._style()
        self._build()
        self.root.after(80, self._drain)

    def _style(self):
        self.COL = {"bg":"#14181f","panel":"#1c222c","fg":"#e8edf4","muted":"#9aa6b6",
                    "accent":"#e03a3a","ok":"#38b26a","warn":"#e0932f","err":"#e0484b",
                    "ready":"#3aa8e6","line":"#2a323f"}
        self.root.configure(bg=self.COL["bg"])
        s = ttk.Style(self.root)
        try: s.theme_use("clam")
        except tk.TclError: pass
        s.configure(".", background=self.COL["bg"], foreground=self.COL["fg"], font=("Helvetica", 11))
        s.configure("TFrame", background=self.COL["bg"])
        s.configure("Panel.TFrame", background=self.COL["panel"])
        s.configure("TLabel", background=self.COL["bg"], foreground=self.COL["fg"])
        s.configure("Muted.TLabel", background=self.COL["panel"], foreground=self.COL["muted"])
        s.configure("PanelFg.TLabel", background=self.COL["panel"], foreground=self.COL["fg"])
        s.configure("Title.TLabel", background=self.COL["bg"], foreground=self.COL["fg"], font=("Helvetica", 18, "bold"))
        s.configure("TButton", padding=6)
        s.configure("TEntry", fieldbackground="#0f1319", foreground=self.COL["fg"])

    def _build(self):
        pad = {"padx":14, "pady":8}
        top = ttk.Frame(self.root); top.pack(fill="x", **pad)
        ttk.Label(top, text="NAC Wave 4 mods", style="Title.TLabel").pack(side="left")
        ttk.Label(top, text="firmware 44.06.44.22", style="TLabel", foreground=self.COL["muted"]).pack(side="left", padx=10)

        # connection panel
        con = ttk.Frame(self.root, style="Panel.TFrame"); con.pack(fill="x", padx=14, pady=4)
        inner = ttk.Frame(con, style="Panel.TFrame"); inner.pack(fill="x", padx=12, pady=10)
        ttk.Label(inner, text="NAC IP address", style="Muted.TLabel").grid(row=0, column=0, sticky="w")
        self.ip = tk.StringVar(value="192.168.4.2")
        e = tk.Entry(inner, textvariable=self.ip, width=16, bg="#0f1319", fg=self.COL["fg"],
                     insertbackground=self.COL["fg"], relief="flat")
        e.grid(row=1, column=0, sticky="w", ipady=4, pady=(2,0))
        self.btn_test = ttk.Button(inner, text="Test connection", command=self.on_test)
        self.btn_test.grid(row=1, column=1, padx=10)
        self.btn_key = ttk.Button(inner, text="Set up SSH key (once)", command=self.on_setup_key)
        self.btn_key.grid(row=1, column=2)
        self.dot = tk.Canvas(inner, width=14, height=14, bg=self.COL["panel"], highlightthickness=0)
        self.dot.grid(row=1, column=3, padx=(14,4)); self._set_dot("none")
        self.con_lbl = ttk.Label(inner, text="not connected", style="PanelFg.TLabel")
        self.con_lbl.grid(row=1, column=4, sticky="w")
        inner.columnconfigure(4, weight=1)

        # before-you-start help
        help_txt = ("Before you start:  plug the open-my-nac board into the NAC's USB port, join its "
                    "Wi-Fi (OPEN-MY-NAC), open http://192.168.4.1 and press INSTALL SSH. SSH is off after "
                    "every boot, so press INSTALL SSH each time. Then find the NAC IP (usually 192.168.4.2) "
                    "and press Test connection. First time: press Set up SSH key once so you never type the "
                    "root password again.")
        hb = ttk.Frame(self.root, style="Panel.TFrame"); hb.pack(fill="x", padx=14, pady=4)
        hl = tk.Message(hb, text=help_txt, width=700, bg=self.COL["panel"], fg=self.COL["muted"], font=("Helvetica", 10))
        hl.pack(fill="x", padx=12, pady=8)

        # mods
        head = ttk.Frame(self.root); head.pack(fill="x", padx=14, pady=(10,2))
        ttk.Label(head, text="Mods", style="TLabel", font=("Helvetica", 13, "bold")).pack(side="left")
        self.btn_checkall = ttk.Button(head, text="Check all", command=self.on_check_all); self.btn_checkall.pack(side="right")
        self.btn_reboot = ttk.Button(head, text="Reboot NAC", command=self.on_reboot); self.btn_reboot.pack(side="right", padx=6)

        self.rows = {}
        grid = ttk.Frame(self.root, style="Panel.TFrame"); grid.pack(fill="x", padx=14)
        for i,(folder, script, name, desc, needs_reboot) in enumerate(MODS):
            r = ttk.Frame(grid, style="Panel.TFrame"); r.pack(fill="x", padx=12, pady=6)
            txt = ttk.Frame(r, style="Panel.TFrame"); txt.pack(side="left", fill="x", expand=True)
            ttk.Label(txt, text=name, style="PanelFg.TLabel", font=("Helvetica", 12, "bold")).pack(anchor="w")
            ttk.Label(txt, text=desc, style="Muted.TLabel", font=("Helvetica", 10)).pack(anchor="w")
            status = ttk.Label(txt, text="—", style="Muted.TLabel", font=("Helvetica", 10, "italic")); status.pack(anchor="w", pady=(2,0))
            btns = ttk.Frame(r, style="Panel.TFrame"); btns.pack(side="right")
            b_chk = ttk.Button(btns, text="Check",   width=8, command=lambda f=folder: self.run_tool(f, "--check"))
            b_ins = ttk.Button(btns, text="Install", width=8, command=lambda f=folder: self.on_install(f))
            b_res = ttk.Button(btns, text="Restore", width=8, command=lambda f=folder: self.on_restore(f))
            b_chk.grid(row=0, column=0, padx=2); b_ins.grid(row=0, column=1, padx=2); b_res.grid(row=0, column=2, padx=2)
            self.rows[folder] = {"status":status, "buttons":[b_chk,b_ins,b_res], "reboot":needs_reboot,
                                 "script":script, "name":name}
            if i < len(MODS)-1:
                tk.Frame(grid, bg=self.COL["line"], height=1).pack(fill="x", padx=12)

        # log
        lf = ttk.Frame(self.root); lf.pack(fill="both", expand=True, padx=14, pady=10)
        ttk.Label(lf, text="Log", style="TLabel", font=("Helvetica", 11, "bold")).pack(anchor="w")
        self.log = tk.Text(lf, height=10, bg="#0b0e13", fg="#cdd6e2", relief="flat",
                           insertbackground=self.COL["fg"], font=("Menlo", 10) if IS_MAC else ("Consolas",10) if IS_WIN else ("monospace",10))
        self.log.pack(fill="both", expand=True, side="left")
        sb = ttk.Scrollbar(lf, command=self.log.yview); sb.pack(side="right", fill="y")
        self.log.config(yscrollcommand=sb.set, state="disabled")
        for tag,c in (("ok",self.COL["ok"]),("warn",self.COL["warn"]),("err",self.COL["err"]),("info",self.COL["ready"])):
            self.log.tag_config(tag, foreground=c)

    # ---- helpers ----
    def _set_dot(self, kind):
        self.dot.delete("all")
        self.dot.create_oval(2,2,12,12, fill=self.COL.get(kind, self.COL["muted"]), outline="")

    def logln(self, text, tag=None):
        self.log.config(state="normal")
        self.log.insert("end", text + "\n", tag or ())
        self.log.see("end"); self.log.config(state="disabled")

    def set_busy(self, busy):
        self.busy = busy
        state = "disabled" if busy else "normal"
        for w in (self.btn_test, self.btn_key, self.btn_checkall, self.btn_reboot):
            w.config(state=state)
        for info in self.rows.values():
            for b in info["buttons"]: b.config(state=state)

    def get_ip(self):
        ip = self.ip.get().strip()
        if not ip:
            messagebox.showwarning("NAC mods", "Fill in the NAC IP address first."); return None
        return ip

    # ---- actions ----
    def on_setup_key(self):
        ip = self.get_ip()
        if not ip: return
        try:
            ensure_key(); write_ssh_config()
            try:
                if os.path.exists(KNOWN): os.remove(KNOWN)  # avoid "host key changed" after a reflash
            except OSError: pass
        except Exception as ex:
            messagebox.showerror("NAC mods", f"Could not prepare the SSH key:\n{ex}"); return
        cmd = key_install_command(ip)
        self.logln("Opening a terminal to install the SSH key — type the NAC root password once.", "info")
        if not open_in_terminal(cmd):
            self.root.clipboard_clear(); self.root.clipboard_append(cmd)
            messagebox.showinfo("NAC mods",
                "Could not open a terminal automatically.\n\nThe exact command has been copied to your "
                "clipboard. Open a terminal, paste it, press Enter and type the NAC root password once. "
                "Then come back and press Test connection.")
        else:
            messagebox.showinfo("NAC mods",
                "A terminal window opened. Type the NAC root password there once; when it says "
                "'KEY INSTALLED' you can close it and press Test connection here.")

    def on_test(self):
        ip = self.get_ip()
        if not ip: return
        self.set_busy(True); self._set_dot("warn"); self.con_lbl.config(text="testing…")
        threading.Thread(target=self._test_worker, args=(ip,), daemon=True).start()

    def _test_worker(self, ip):
        if not tcp_open(ip):
            self.q.put(("con","err","unreachable — is the ESP board in and SSH installed?"));
            self.q.put(("done",None,None)); return
        if not have_key():
            self.q.put(("con","warn","reachable, but no SSH key yet — press Set up SSH key"));
            self.q.put(("done",None,None)); return
        try:
            r = subprocess.run(ssh_base(ip) + ["grep -i version= /etc/os-release 2>/dev/null; echo ---; uname -srm"],
                               capture_output=True, text=True, timeout=20)
        except Exception as ex:
            self.q.put(("con","err",f"ssh failed: {ex}")); self.q.put(("done",None,None)); return
        if r.returncode != 0:
            msg = (r.stderr or "").strip().splitlines()
            tail = msg[-1] if msg else "authentication failed"
            self.q.put(("con","warn", f"reachable, SSH not working yet ({tail}). Try Set up SSH key."));
            self.q.put(("log", r.stderr, "err")); self.q.put(("done",None,None)); return
        info = (r.stdout or "").replace("---","·").replace("\n"," ").strip()
        self.q.put(("con","ok", f"connected · {info}"))
        self.q.put(("log", f"[test] {ip}: {info}", "ok"))
        self.q.put(("done",None,None))

    def on_check_all(self):
        for folder,*_ in MODS:
            self.run_tool(folder, "--check", chain=True)

    def on_install(self, folder):
        info = self.rows[folder]
        if not messagebox.askyesno("Install", f"Install “{info['name']}” on the NAC?\n\n"
                                   "Your original files are backed up on the unit first, and you can undo it "
                                   "any time with Restore."):
            return
        self.run_tool(folder, "--install", extra=["--yes"], reboot_hint=info["reboot"])

    def on_restore(self, folder):
        info = self.rows[folder]
        if not messagebox.askyesno("Restore", f"Put the original files back for “{info['name']}”?"):
            return
        self.run_tool(folder, "--restore", reboot_hint=info["reboot"])

    def on_reboot(self):
        ip = self.get_ip()
        if not ip: return
        if not messagebox.askyesno("Reboot", "Reboot the NAC now?\n(The connection will drop; that is normal.)"):
            return
        folder = MODS[0][0]
        self.run_tool(folder, "--reboot")

    def run_tool(self, folder, flag, extra=None, reboot_hint=False, chain=False):
        ip = self.get_ip()
        if not ip: return
        if self.busy and not chain: return
        info = self.rows[folder]
        script = os.path.join(APP_DIR, info["script"])
        if not os.path.exists(script):
            self.logln(f"[{folder}] tool not found: {script}", "err"); return
        # When bundled (PyInstaller) there is no python on the user's machine, so
        # re-invoke this same frozen binary to run the tool script (see _maybe_run_tool).
        if FROZEN:
            cmd = [sys.executable, "--run-tool", script, flag, ip] + (extra or [])
        else:
            cmd = [sys.executable, script, flag, ip] + (extra or [])
        self.set_busy(True)
        info["status"].config(text="working…", foreground=self.COL["warn"])
        threading.Thread(target=self._tool_worker, args=(folder, flag, cmd, reboot_hint), daemon=True).start()

    def _tool_worker(self, folder, flag, cmd, reboot_hint):
        self.q.put(("log", f"$ {' '.join(os.path.basename(c) if i<2 else c for i,c in enumerate(cmd))}", "info"))
        buf = []
        try:
            env = dict(os.environ, PYTHONUNBUFFERED="1")
            p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 stdin=subprocess.DEVNULL, text=True, bufsize=1, env=env)
            for line in p.stdout:
                line = line.rstrip("\n"); buf.append(line); self.q.put(("log", line, None))
            rc = p.wait()
        except Exception as ex:
            self.q.put(("log", f"[run error] {ex}", "err")); self.q.put(("status",folder,("err","Error — see log")))
            self.q.put(("done",None,None)); return
        out = "\n".join(buf)
        if flag == "--check":
            self.q.put(("status", folder, classify(out, rc)))
        elif flag == "--install":
            if rc == 0:
                self.q.put(("status", folder, ("ok","Installed")))
                self.q.put(("reboot_offer", folder, reboot_hint))
            else:
                self.q.put(("status", folder, ("err","Install failed — see log")))
        elif flag == "--restore":
            self.q.put(("status", folder, ("ready","Restored" if rc==0 else "Restore failed")))
        self.q.put(("done", None, None))

    def _drain(self):
        try:
            while True:
                kind, a, b = self.q.get_nowait()
                if kind == "log":
                    self.logln(a, b)
                elif kind == "con":
                    self._set_dot(a); self.con_lbl.config(text=b)
                elif kind == "status":
                    tagcol, text = b
                    self.rows[a]["status"].config(text=text, foreground=self.COL.get(tagcol, self.COL["muted"]))
                elif kind == "reboot_offer":
                    if b:
                        if messagebox.askyesno("Reboot", f"“{self.rows[a]['name']}” is installed.\n"
                                               "It needs a reboot to take effect. Reboot the NAC now?"):
                            self.run_tool(a, "--reboot")
                elif kind == "done":
                    self.set_busy(False)
        except queue.Empty:
            pass
        self.root.after(80, self._drain)

def _maybe_run_tool():
    """In a bundled build the app re-invokes itself as `<app> --run-tool <script>
    <args...>` to run one of the tool scripts with the embedded Python. Returns
    True if it handled such a call (the caller must then stop)."""
    if len(sys.argv) >= 3 and sys.argv[1] == "--run-tool":
        script = sys.argv[2]
        sys.argv = [script] + sys.argv[3:]
        import runpy
        runpy.run_path(script, run_name="__main__")  # the script's own sys.exit sets the code
        return True
    return False

def main():
    root = tk.Tk()
    App(root)
    root.mainloop()

if __name__ == "__main__":
    if _maybe_run_tool():
        sys.exit(0)
    main()
