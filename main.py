import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import psutil
import subprocess
import threading
import json
import os
import time
import logging
import shutil
from datetime import datetime

# --- 1. SETUP LOGGING ---
LOG_FILE = os.path.expanduser("~/.usb2immich.log")
logging.basicConfig(
    filename=LOG_FILE,
    level=logging.DEBUG,
    format='%(asctime)s [%(levelname)s] %(message)s',
    filemode='a'
)

# --- 2. ASSETS & PATHS ---
# We keep the icon path but we will display it as a standard image to avoid crashes
ICON_PATH = "/opt/usb2immich/resources/icon.png"
CONFIG_FILE = os.path.expanduser("~/.usb2immich_config.json")
DEFAULT_EXTS = {
    ".jpg": True, ".jpeg": True, ".png": True, ".mp4": True, 
    ".mov": True, ".heic": True, ".raw": False, ".arw": False, 
    ".lrv": False, ".tmp": False
}

def find_immich_bin():
    sys_path = shutil.which("immich")
    if sys_path: return sys_path
    extra_paths = [
        "/usr/local/bin/immich", "/usr/bin/immich",
        os.path.expanduser("~/.npm-global/bin/immich"),
        os.path.expanduser("~/.local/bin/immich")
    ]
    for path in extra_paths:
        if os.path.exists(path): return path
    return "immich"

IMMICH_EXECUTABLE = find_immich_bin()

# --- 3. DATA & HARDWARE LOGIC ---

class ConfigManager:
    def __init__(self):
        self.data = self.load()

    def load(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, 'r') as f:
                    data = json.load(f)
                    if "global_extensions" not in data:
                        data["global_extensions"] = DEFAULT_EXTS.copy()
                    return data
            except: pass
        return {"url": "", "key": "", "profiles": {}, "global_extensions": DEFAULT_EXTS.copy()}

    def save(self):
        with open(CONFIG_FILE, 'w') as f:
            json.dump(self.data, f, indent=4)

def get_file_hash(filepath):
    try:
        stats = os.stat(filepath)
        return f"{os.path.basename(filepath)}_{stats.st_size}_{stats.st_mtime}"
    except: return None

def get_removable_drives():
    drives = []
    for p in psutil.disk_partitions():
        if any(path in p.mountpoint for path in ['/media', '/mnt', '/run/media']):
            try:
                uuid = subprocess.check_output(["lsblk", "-n", "-o", "UUID", p.device], text=True).strip()
                if uuid: drives.append({"mount": p.mountpoint, "uuid": uuid})
            except: pass
    return drives

# --- 4. MAIN APPLICATION ---

class InitWizard(tk.Toplevel):
    def __init__(self, parent, config_mgr, on_complete):
        super().__init__(parent)
        self.title("USB2Immich - Setup")
        self.geometry("450x450")
        self.config_mgr = config_mgr
        self.on_complete = on_complete
        self.configure(bg='#121212')
        
        tk.Label(self, text="Immich Connection", font=("Arial", 16, "bold"), fg="white", bg="#121212").pack(pady=20)
        
        tk.Label(self, text="Server URL:", fg="#bbb", bg="#121212").pack(pady=5)
        self.url_ent = tk.Entry(self, bg="#1e1e1e", fg="white", insertbackground="white", borderwidth=0)
        self.url_ent.pack(fill="x", padx=50, ipady=8)
        self.url_ent.insert(0, self.config_mgr.data.get("url") or "http://")

        tk.Label(self, text="Default API Key:", fg="#bbb", bg="#121212").pack(pady=15)
        self.key_ent = tk.Entry(self, bg="#1e1e1e", fg="white", insertbackground="white", borderwidth=0, show="*")
        self.key_ent.pack(fill="x", padx=50, ipady=8)
        if self.config_mgr.data.get("key"): self.key_ent.insert(0, self.config_mgr.data["key"])

        tk.Button(self, text="Connect", command=self.test_connect, bg="#3d5afe", fg="white", font=("Arial", 10, "bold"), borderwidth=0, padx=20, pady=10).pack(pady=30)

    def test_connect(self):
        url, key = self.url_ent.get().strip(), self.key_ent.get().strip()
        try:
            subprocess.run([IMMICH_EXECUTABLE, "login", url, key], check=True, capture_output=True, text=True)
            self.config_mgr.data.update({"url": url, "key": key})
            self.config_mgr.save()
            self.destroy()
            self.on_complete()
        except:
            messagebox.showerror("Error", "Login Failed. Check URL/Key and Node.js.")

class MainApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("USB2Immich")
        self.geometry("900x750")
        self.configure(bg='#121212')
        
        self.cfg = ConfigManager()
        self.current_upload_uuid = None
        self.active_drives = []

        if not self.cfg.data["url"] or not self.cfg.data["key"]:
            self.withdraw()
            InitWizard(self, self.cfg, self.show_main)
        else:
            self.show_main()

    def show_main(self):
        self.deiconify()
        self.setup_styles()
        self.build_ui()
        threading.Thread(target=self.monitor_loop, daemon=True).start()

    def setup_styles(self):
        style = ttk.Style()
        style.theme_use('clam')
        # Tabs and General Styles
        style.configure("TNotebook", background="#121212", borderwidth=0)
        style.configure("TNotebook.Tab", background="#1e1e1e", foreground="#888", padding=[15, 8], font=("Arial", 10))
        style.map("TNotebook.Tab", background=[("selected", "#3d5afe")], foreground=[("selected", "white")])
        
        # Rounded Treeview/Table Look
        style.configure("Treeview", background="#1e1e1e", foreground="white", fieldbackground="#1e1e1e", borderwidth=0, rowheight=30)
        style.map("Treeview", background=[('selected', '#3d5afe')])
        
        # Rounded-effect Progress Bar
        style.configure("TProgressbar", thickness=10, troughcolor='#121212', background='#3d5afe')

    def build_ui(self):
        # --- HEADER ---
        header = tk.Frame(self, bg="#121212")
        header.pack(fill="x", padx=30, pady=25)

        title_grp = tk.Frame(header, bg="#121212")
        title_grp.pack(side="left")
        tk.Label(title_grp, text="USB2Immich", font=("Arial", 24, "bold"), fg="white", bg="#121212").pack(anchor="w")
        tk.Label(title_grp, text="Jerusalem Edition | Raphi Erez", font=("Arial", 10), fg="#3d5afe", bg="#121212").pack(anchor="w")

        # --- TABS ---
        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill="both", expand=True, padx=30, pady=10)

        # Dashboard
        dash = tk.Frame(self.tabs, bg="#1e1e1e")
        self.tabs.add(dash, text=" Dashboard ")
        
        self.status_var = tk.StringVar(value="Ready to Sync")
        tk.Label(dash, textvariable=self.status_var, font=("Arial", 12, "bold"), fg="white", bg="#1e1e1e").pack(pady=20)

        self.progress = ttk.Progressbar(dash, mode='determinate', length=600)
        self.progress.pack(fill="x", padx=100)
        
        self.pct_label = tk.Label(dash, text="0%", fg="#888", bg="#1e1e1e")
        self.pct_label.pack()

        self.log_box = scrolledtext.ScrolledText(dash, height=15, bg="#121212", fg="#00ff00", font=("Monospace", 9), borderwidth=0)
        self.log_box.pack(fill="both", expand=True, padx=40, pady=20)

        # Manage Cards
        manage = tk.Frame(self.tabs, bg="#1e1e1e")
        self.tabs.add(manage, text=" Manage Cards ")
        self.tree = ttk.Treeview(manage, columns=("uuid", "name", "album", "user"), show="headings")
        for col, head in [("uuid","UUID"), ("name","Name"), ("album","Album"), ("user","User")]:
            self.tree.heading(col, text=head)
        self.tree.pack(fill="both", expand=True, padx=20, pady=20)
        
        btn_f = tk.Frame(manage, bg="#1e1e1e")
        btn_f.pack(fill="x", padx=20, pady=10)
        tk.Button(btn_f, text="Edit Selected", command=self.edit_selected, bg="#3d5afe", fg="white", borderwidth=0).pack(side="left", padx=5)
        tk.Button(btn_f, text="Delete", command=self.delete_profile, bg="#cf6679", fg="white", borderwidth=0).pack(side="left")

        # Global Settings
        glob = tk.Frame(self.tabs, bg="#1e1e1e")
        self.tabs.add(glob, text=" Global Settings ")
        filter_box = tk.LabelFrame(glob, text=" Global Format Defaults ", bg="#1e1e1e", fg="white", padx=20, pady=20)
        filter_box.pack(fill="x", padx=40, pady=30)
        
        self.global_vars = {}
        for i, ext in enumerate(DEFAULT_EXTS.keys()):
            var = tk.BooleanVar(value=self.cfg.data["global_extensions"].get(ext, False))
            self.global_vars[ext] = var
            cb = tk.Checkbutton(filter_box, text=ext.upper(), variable=var, bg="#1e1e1e", fg="white", selectcolor="#121212", command=self.save_global)
            cb.grid(row=i//5, column=i%5, sticky="w", padx=10, pady=5)

        # Footer
        footer = tk.Frame(self, bg="#121212")
        footer.pack(side="bottom", fill="x", padx=30, pady=10)
        tk.Label(footer, text="Developed in Jerusalem", fg="#444", bg="#121212", font=("Arial", 8)).pack(side="left")
        tk.Button(footer, text="ⓘ", width=3, bg="#1e1e1e", fg="white", borderwidth=0, command=self.show_about).pack(side="right")
        self.load_profiles()

    def show_about(self):
        messagebox.showinfo("About", "USB2Immich\nDeveloper: Raphi Erez\nJerusalem, Israel.")

    def save_global(self):
        self.cfg.data["global_extensions"] = {ext: v.get() for ext, v in self.global_vars.items()}
        self.cfg.save()

    def load_profiles(self):
        for i in self.tree.get_children(): self.tree.delete(i)
        for u, d in self.cfg.data["profiles"].items():
            mode = "Custom Key" if d.get("user_key") else "Global"
            self.tree.insert("", "end", values=(u, d['name'], d.get('album', 'N/A'), mode))

    def edit_selected(self):
        sel = self.tree.selection()
        if not sel: return
        uuid = self.tree.item(sel[0])['values'][0]
        self.ask_setup({"uuid": uuid}, existing_data=self.cfg.data["profiles"][uuid])

    def delete_profile(self):
        sel = self.tree.selection()
        if not sel: return
        uuid = self.tree.item(sel[0])['values'][0]
        if messagebox.askyesno("Confirm", "Delete profile?"):
            del self.cfg.data["profiles"][uuid]; self.cfg.save(); self.load_profiles()

    def monitor_loop(self):
        while True:
            drives = get_removable_drives()
            for d in drives:
                if d['uuid'] not in [x['uuid'] for x in self.active_drives]:
                    self.handle_drive(d)
            self.active_drives = drives
            time.sleep(2)

    def handle_drive(self, drive):
        profile = self.cfg.data["profiles"].get(drive['uuid'])
        if profile: threading.Thread(target=self.run_sync, args=(drive, profile), daemon=True).start()
        else: self.after(0, lambda: self.ask_setup(drive))

    def ask_setup(self, drive, existing_data=None):
        dialog = tk.Toplevel(self)
        dialog.title("Configure Card")
        dialog.geometry("600x650")
        dialog.configure(bg="#121212")
        
        tk.Label(dialog, text="Profile Name:", fg="#bbb", bg="#121212").pack(pady=(20,0))
        name_e = tk.Entry(dialog, bg="#1e1e1e", fg="white", borderwidth=0); name_e.pack(fill="x", padx=60, ipady=5)
        name_e.insert(0, existing_data['name'] if existing_data else "Camera Card")

        tk.Label(dialog, text="Album (Optional):", fg="#bbb", bg="#121212").pack(pady=(10,0))
        alb_e = tk.Entry(dialog, bg="#1e1e1e", fg="white", borderwidth=0); alb_e.pack(fill="x", padx=60, ipady=5)
        if existing_data: alb_e.insert(0, existing_data.get('album', ''))

        tk.Label(dialog, text="User API Key (Optional):", fg="#bbb", bg="#121212").pack(pady=(10,0))
        key_e = tk.Entry(dialog, bg="#1e1e1e", fg="white", borderwidth=0, show="*"); key_e.pack(fill="x", padx=60, ipady=5)
        if existing_data: key_e.insert(0, existing_data.get('user_key', ''))

        f_box = tk.LabelFrame(dialog, text=" Extensions ", bg="#121212", fg="white", padx=20, pady=10)
        f_box.pack(fill="x", padx=60, pady=20)
        card_vars = {}
        src = existing_data.get("extensions", self.cfg.data["global_extensions"]) if existing_data else self.cfg.data["global_extensions"]
        for i, ext in enumerate(DEFAULT_EXTS.keys()):
            v = tk.BooleanVar(value=src.get(ext, False))
            card_vars[ext] = v
            tk.Checkbutton(f_box, text=ext.upper(), variable=v, bg="#121212", fg="white", selectcolor="#1e1e1e").grid(row=i//4, column=i%4, sticky="w")

        def save():
            self.cfg.data["profiles"][drive['uuid']] = {
                "name": name_e.get(), "album": alb_e.get(), "user_key": key_e.get().strip(),
                "extensions": {e: v.get() for e, v in card_vars.items()}
            }
            self.cfg.save(); self.load_profiles(); dialog.destroy()
            if not existing_data: self.handle_drive(drive)
        
        tk.Button(dialog, text="Save Settings", command=save, bg="#3d5afe", fg="white", borderwidth=0, padx=20, pady=10).pack(pady=20)

    def run_sync(self, drive, profile):
        if self.current_upload_uuid: return
        self.current_upload_uuid = drive['uuid']
        self.status_var.set(f"Syncing: {profile['name']}")
        
        api_key = profile.get("user_key") or self.cfg.data["key"]
        h_path = os.path.join(drive['mount'], ".immich_history.json")
        hist = set()
        if os.path.exists(h_path):
            try:
                with open(h_path, 'r') as f: hist = set(json.load(f))
            except: pass

        allowed = profile.get("extensions", self.cfg.data["global_extensions"])
        exts = tuple([e for e, v in allowed.items() if v])
        
        queue = []
        for r, _, fs in os.walk(drive['mount']):
            for f in fs:
                if f.lower().endswith(exts):
                    p = os.path.join(r, f)
                    if get_file_hash(p) not in hist: queue.append(p)

        if not queue:
            self.gui_log(f"{profile['name']}: Up to date."); self.current_upload_uuid = None; return

        for i, fpath in enumerate(queue):
            env = os.environ.copy()
            env["IMMICH_INSTANCE_URL"] = self.cfg.data["url"]
            env["IMMICH_API_KEY"] = api_key
            cmd = [IMMICH_EXECUTABLE, "upload", fpath]
            if profile.get("album"): cmd.extend(["--album-name", profile["album"]])
            try:
                proc = subprocess.run(cmd, capture_output=True, text=True, env=env)
                out = (proc.stdout + proc.stderr).lower()
                if proc.returncode == 0 or "duplicate" in out:
                    hist.add(get_file_hash(fpath))
                    with open(h_path, 'w') as f: json.dump(list(hist), f)
                    self.gui_log(f"Synced: {os.path.basename(fpath)}")
                self.after(0, self.update_progress, int(((i+1)/len(queue))*100))
            except Exception as e: self.gui_log(f"Error: {e}")

        self.gui_log("Sync Complete."); self.current_upload_uuid = None; self.status_var.set("Ready")

    def gui_log(self, m):
        self.log_box.config(state='normal'); self.log_box.insert(tk.END, f"{m}\n")
        self.log_box.see(tk.END); self.log_box.config(state='disabled')

    def update_progress(self, v):
        self.progress['value'] = v; self.pct_label.config(text=f"{v}%")

if __name__ == "__main__":
    app = MainApp(); app.mainloop()
