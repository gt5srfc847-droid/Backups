# =========================================================
# BACKUP SECURE PRO
# =========================================================
#
# FEATURES:
# ---------------------------------------------------------
# ✔ GUI Moderna Dark
# ✔ Drag & Drop
# ✔ Multi directorios
# ✔ ZIP + LZMA Ultra Compression
# ✔ Encriptación AES (Fernet)
# ✔ Password maestra
# ✔ SHA256 Integrity
# ✔ SQLite historial
# ✔ Logs automáticos
# ✔ Backup incremental
# ✔ Auto backup scheduler
# ✔ Restauración
# ✔ Barra de progreso
#
# INSTALAR:
# ---------------------------------------------------------
# pip install cryptography tkinterdnd2
#
# =========================================================

import os
import json
import time
import hashlib
import sqlite3
import zipfile
import threading

from datetime import datetime
from cryptography.fernet import Fernet

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from tkinterdnd2 import DND_FILES, TkinterDnD

# =========================================================
# CONFIG
# =========================================================

APP_NAME = "Backup Secure Pro"

BASE_DIR = os.getcwd()

BACKUP_DIR = os.path.join(BASE_DIR, "backups")
KEY_DIR = os.path.join(BASE_DIR, "keys")
LOG_DIR = os.path.join(BASE_DIR, "logs")
TEMP_DIR = os.path.join(BASE_DIR, "temp")

DB_PATH = os.path.join(BASE_DIR, "history.db")

MASTER_PASSWORD = "administrador"

AUTO_BACKUP_HOURS = 6

for path in [
    BACKUP_DIR,
    KEY_DIR,
    LOG_DIR,
    TEMP_DIR
]:
    os.makedirs(path, exist_ok=True)

# =========================================================
# DATABASE
# =========================================================

conn = sqlite3.connect(
    DB_PATH,
    check_same_thread=False
)

cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS backups (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    filename TEXT,
    sha256 TEXT,
    created_at TEXT
)
""")

conn.commit()

# =========================================================
# LOGS
# =========================================================

def write_log(text):

    now = datetime.now().strftime("%Y-%m-%d")

    logfile = os.path.join(
        LOG_DIR,
        f"{now}.log"
    )

    with open(logfile, "a", encoding="utf-8") as f:

        timestamp = datetime.now().strftime(
            "%H:%M:%S"
        )

        f.write(f"[{timestamp}] {text}\n")

# =========================================================
# SHA256
# =========================================================

def calculate_sha256(filepath):

    sha256 = hashlib.sha256()

    with open(filepath, "rb") as f:

        while True:

            chunk = f.read(4096)

            if not chunk:
                break

            sha256.update(chunk)

    return sha256.hexdigest()

# =========================================================
# CRYPTO
# =========================================================

def generate_key(name):

    key = Fernet.generate_key()

    path = os.path.join(
        KEY_DIR,
        f"{name}.key"
    )

    with open(path, "wb") as f:
        f.write(key)

    return key, path

def load_key(path):

    with open(path, "rb") as f:
        return f.read()

def encrypt_file(file, key, output):

    fernet = Fernet(key)

    with open(file, "rb") as f:
        data = f.read()

    encrypted = fernet.encrypt(data)

    with open(output, "wb") as f:
        f.write(encrypted)

def decrypt_file(file, key, output):

    fernet = Fernet(key)

    with open(file, "rb") as f:
        data = f.read()

    decrypted = fernet.decrypt(data)

    with open(output, "wb") as f:
        f.write(decrypted)

# =========================================================
# INCREMENTAL BACKUP
# =========================================================

CACHE_FILE = "backup_cache.json"

if not os.path.exists(CACHE_FILE):

    with open(CACHE_FILE, "w") as f:
        json.dump({}, f)

def load_cache():

    with open(CACHE_FILE, "r") as f:
        return json.load(f)

def save_cache(data):

    with open(CACHE_FILE, "w") as f:
        json.dump(data, f, indent=4)

# =========================================================
# ZIP
# =========================================================

def create_zip(name, folders, progress_callback=None):

    cache = load_cache()

    zip_path = os.path.join(
        TEMP_DIR,
        f"{name}.zip"
    )

    files_to_backup = []

    for folder in folders:

        for root, _, files in os.walk(folder):

            for file in files:

                fullpath = os.path.join(root, file)

                try:

                    modified = os.path.getmtime(fullpath)

                    old = cache.get(fullpath)

                    if old != modified:

                        files_to_backup.append(fullpath)
                        cache[fullpath] = modified

                except:
                    pass

    total = len(files_to_backup)
    current = 0

    with zipfile.ZipFile(
        zip_path,
        "w",
        compression=zipfile.ZIP_LZMA
    ) as zipf:

        for file in files_to_backup:

            try:

                arcname = os.path.relpath(
                    file,
                    os.path.dirname(file)
                )

                zipf.write(file, arcname)

            except Exception as e:
                write_log(str(e))

            current += 1

            if progress_callback:

                percent = int(
                    (current / total) * 100
                )

                progress_callback(percent)

    save_cache(cache)

    return zip_path

# =========================================================
# GUI
# =========================================================

class BackupGUI:

    def __init__(self, root):

        self.root = root

        self.root.title(APP_NAME)

        self.root.geometry("1000x650")

        self.root.configure(bg="#111827")

        self.directories = []

        self.create_ui()

        self.start_auto_backup()

    # =====================================================
    # UI
    # =====================================================

    def create_ui(self):

        title = tk.Label(
            self.root,
            text=APP_NAME,
            font=("Segoe UI", 24, "bold"),
            bg="#111827",
            fg="#00e5ff"
        )

        title.pack(pady=20)

        # ---------------------------------------------

        drop_label = tk.Label(
            self.root,
            text="Arrastra carpetas aquí",
            bg="#1f2937",
            fg="white",
            height=4,
            font=("Segoe UI", 12)
        )

        drop_label.pack(
            fill="x",
            padx=20
        )

        drop_label.drop_target_register(DND_FILES)

        drop_label.dnd_bind(
            "<<Drop>>",
            self.drop
        )

        # ---------------------------------------------

        frame = tk.Frame(
            self.root,
            bg="#111827"
        )

        frame.pack(
            fill="both",
            expand=True,
            padx=20,
            pady=20
        )

        self.listbox = tk.Listbox(
            frame,
            bg="#1f2937",
            fg="white",
            font=("Consolas", 10),
            selectbackground="#00e5ff"
        )

        self.listbox.pack(
            side="left",
            fill="both",
            expand=True
        )

        scrollbar = ttk.Scrollbar(
            frame,
            orient="vertical",
            command=self.listbox.yview
        )

        scrollbar.pack(side="right", fill="y")

        self.listbox.config(
            yscrollcommand=scrollbar.set
        )

        # ---------------------------------------------

        btn_frame = tk.Frame(
            self.root,
            bg="#111827"
        )

        btn_frame.pack(pady=10)

        buttons = [

            ("Agregar", self.add_folder),
            ("Eliminar", self.remove_folder),
            ("Crear Backup", self.create_backup),
            ("Restaurar", self.restore_backup),
            ("Ver Historial", self.show_history)

        ]

        col = 0

        for text, cmd in buttons:

            btn = tk.Button(
                btn_frame,
                text=text,
                command=cmd,
                bg="#2563eb",
                fg="white",
                font=("Segoe UI", 10, "bold"),
                width=18,
                height=2,
                relief="flat"
            )

            btn.grid(
                row=0,
                column=col,
                padx=10
            )

            col += 1

        # ---------------------------------------------

        self.progress = ttk.Progressbar(
            self.root,
            length=800
        )

        self.progress.pack(pady=20)

        self.status = tk.Label(
            self.root,
            text="Esperando acción...",
            bg="#111827",
            fg="#22c55e",
            font=("Consolas", 10)
        )

        self.status.pack()

    # =====================================================
    # DROP
    # =====================================================

    def drop(self, event):

        folders = self.root.tk.splitlist(
            event.data
        )

        for folder in folders:

            if folder not in self.directories:

                self.directories.append(folder)

                self.listbox.insert(
                    tk.END,
                    folder
                )

    # =====================================================
    # ADD
    # =====================================================

    def add_folder(self):

        folder = filedialog.askdirectory()

        if folder:

            self.directories.append(folder)

            self.listbox.insert(
                tk.END,
                folder
            )

    # =====================================================
    # REMOVE
    # =====================================================

    def remove_folder(self):

        selected = self.listbox.curselection()

        if selected:

            index = selected[0]

            self.listbox.delete(index)

            self.directories.pop(index)

    # =====================================================
    # PASSWORD
    # =====================================================

    def ask_password(self):

        popup = tk.Toplevel(self.root)

        popup.title("Password")

        popup.geometry("300x150")

        popup.configure(bg="#111827")

        tk.Label(
            popup,
            text="Password Maestra",
            bg="#111827",
            fg="white"
        ).pack(pady=10)

        entry = tk.Entry(
            popup,
            show="*"
        )

        entry.pack(pady=10)

        result = {"ok": False}

        def validate():

            if entry.get() == MASTER_PASSWORD:

                result["ok"] = True

                popup.destroy()

            else:

                messagebox.showerror(
                    "Error",
                    "Password incorrecta"
                )

        tk.Button(
            popup,
            text="Entrar",
            command=validate
        ).pack(pady=10)

        popup.grab_set()

        self.root.wait_window(popup)

        return result["ok"]

    # =====================================================
    # BACKUP
    # =====================================================

    def create_backup(self):

        if not self.ask_password():
            return

        if not self.directories:

            messagebox.showerror(
                "Error",
                "Agrega carpetas"
            )

            return

        threading.Thread(
            target=self._backup_process
        ).start()

    def _backup_process(self):

        try:

            self.status.config(
                text="Creando backup..."
            )

            self.progress["value"] = 0

            date = datetime.now().strftime(
                "%Y-%m-%d_%H-%M-%S"
            )

            name = f"backup_{date}"

            zip_path = create_zip(
                name,
                self.directories,
                self.update_progress
            )

            key, key_path = generate_key(name)

            encrypted_path = os.path.join(
                BACKUP_DIR,
                f"{name}.encrypted"
            )

            encrypt_file(
                zip_path,
                key,
                encrypted_path
            )

            sha256 = calculate_sha256(
                encrypted_path
            )

            with sqlite3.connect(
                DB_PATH,
                check_same_thread=False
            ) as conn:
            
                cursor = conn.cursor()
            
                cursor.execute("""
                INSERT INTO backups
                (filename, sha256, created_at)
                VALUES (?, ?, ?)
                """, (
                
                    encrypted_path,
                    sha256,
                    str(datetime.now())
            
                ))
            
                conn.commit()
            
            write_log(
                f"Backup creado: {encrypted_path}"
            )

            os.remove(zip_path)

            self.progress["value"] = 100

            self.status.config(
                text="Backup completado"
            )

            messagebox.showinfo(
                "OK",
                f"""
Backup creado

Archivo:
{encrypted_path}

SHA256:
{sha256}

Key:
{key_path}
                """
            )

        except Exception as e:

            write_log(str(e))

            messagebox.showerror(
                "Error",
                str(e)
            )

    # =====================================================
    # RESTORE
    # =====================================================

    def restore_backup(self):

        if not self.ask_password():
            return

        try:

            encrypted = filedialog.askopenfilename(
                filetypes=[
                    ("Encrypted", "*.encrypted")
                ]
            )

            if not encrypted:
                return

            keyfile = filedialog.askopenfilename(
                filetypes=[
                    ("Key", "*.key")
                ]
            )

            if not keyfile:
                return

            output = filedialog.askdirectory()

            if not output:
                return

            self.status.config(
                text="Restaurando..."
            )

            key = load_key(keyfile)

            zip_temp = os.path.join(
                TEMP_DIR,
                "restore.zip"
            )

            decrypt_file(
                encrypted,
                key,
                zip_temp
            )

            with zipfile.ZipFile(
                zip_temp,
                "r"
            ) as zipf:

                zipf.extractall(output)

            os.remove(zip_temp)

            self.status.config(
                text="Restaurado"
            )

            write_log(
                f"Restaurado: {encrypted}"
            )

            messagebox.showinfo(
                "OK",
                "Backup restaurado"
            )

        except Exception as e:

            write_log(str(e))

            messagebox.showerror(
                "Error",
                str(e)
            )

    # =====================================================
    # HISTORY
    # =====================================================

    def show_history(self):

        history = tk.Toplevel(self.root)

        history.title("Historial")

        history.geometry("900x400")

        tree = ttk.Treeview(
            history,
            columns=(
                "Archivo",
                "SHA256",
                "Fecha"
            ),
            show="headings"
        )

        tree.heading("Archivo", text="Archivo")
        tree.heading("SHA256", text="SHA256")
        tree.heading("Fecha", text="Fecha")

        tree.pack(
            fill="both",
            expand=True
        )

        cursor.execute("""
        SELECT filename, sha256, created_at
        FROM backups
        ORDER BY id DESC
        """)

        rows = cursor.fetchall()

        for row in rows:
            tree.insert("", tk.END, values=row)

    # =====================================================
    # PROGRESS
    # =====================================================

    def update_progress(self, value):

        self.progress["value"] = value

        self.root.update_idletasks()

    # =====================================================
    # AUTO BACKUP
    # =====================================================

    def start_auto_backup(self):

        def loop():

            while True:

                time.sleep(
                    AUTO_BACKUP_HOURS * 3600
                )

                if self.directories:

                    try:
                        self._backup_process()

                    except:
                        pass

        threading.Thread(
            target=loop,
            daemon=True
        ).start()

# =========================================================
# MAIN
# =========================================================

if __name__ == "__main__":

    root = TkinterDnD.Tk()

    app = BackupGUI(root)

    root.mainloop()