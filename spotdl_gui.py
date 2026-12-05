#!/usr/bin/env python3
"""Music Downloader sederhana (Tkinter + spotDL).

- Tempel link lagu/album/playlist/artis Spotify, atau ketik "Artis - Judul".
- Pilih format, kualitas (bitrate), sumber audio, dan folder simpan.
- Progress keseluruhan, log, dan tombol Stop.

Pasang dulu:  pip install -U spotdl
"""

import importlib.util
import os
import queue
import re
import shutil
import signal
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

APP_DIR = Path(__file__).resolve().parent
FORMATS = ("mp3", "m4a", "flac", "ogg", "opus", "wav")
BITRATES = ("auto", "128k", "192k", "256k", "320k", "disable")
PROVIDERS = {"YouTube Music": "youtube-music", "YouTube": "youtube",
             "SoundCloud": "soundcloud", "Bandcamp": "bandcamp"}
OVERWRITE = {"Lewati yang sudah ada": "skip", "Timpa file lama": "force",
             "Perbarui metadata saja": "metadata"}

ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
BOX = re.compile(r"[─-╿▀-▟]")  # garis kotak pada traceback "rich"
PREFIX = re.compile(r"^[\d:.,\- ]*(?:\[?(?:INFO|WARNING|ERROR|DEBUG|CRITICAL)\]?)?\s*[-:|]?\s*")
COMPLETE = re.compile(r"(\d+)\s*/\s*(\d+)\s+complete")
STATUS = re.compile(r"^(?P<name>.+?):\s*(?P<msg>Searching for song|Getting audio meta|Getting lyrics|"
                    r"Downloading|Converting|Embedding metadata|Done|Error)\s*$")
STATUS_ID = {
    "Searching for song": "mencari lagu",
    "Getting audio meta": "mengambil info audio",
    "Getting lyrics": "mengambil lirik",
    "Downloading": "mengunduh",
    "Converting": "mengonversi",
    "Embedding metadata": "menyematkan metadata",
    "Done": "selesai",
    "Error": "gagal",
}


# ---------------------------------------------------------------------------
# Logika
# ---------------------------------------------------------------------------
class Cancelled(Exception):
    pass


def spotdl_installed():
    return importlib.util.find_spec("spotdl") is not None


def find_program(name):
    return shutil.which(name, path=str(APP_DIR)) or shutil.which(name)


def python_command():
    python = Path(sys.executable)
    if python.name.lower() == "pythonw.exe":
        python = python.with_name("python.exe")
    return [str(python)]


def clean_queries(text):
    """Satu baris = satu permintaan. Baris kosong dan duplikat dibuang."""
    seen, result = set(), []
    for line in text.splitlines():
        line = line.strip()
        if line and line not in seen:
            seen.add(line)
            result.append(line)
    return result


def output_template(folder, by_artist_album):
    name = "{artist}/{album}/{title}.{output-ext}" if by_artist_album else "{artists} - {title}.{output-ext}"
    return (Path(folder) / name).as_posix()


def build_args(queries, settings):
    """Susun argumen perintah spotDL dari pengaturan di layar."""
    args = ["-m", "spotdl", "download", *queries, "--simple-tui",
            "--format", settings["format"], "--bitrate", settings["bitrate"],
            "--audio", settings["provider"], "--overwrite", settings["overwrite"],
            "--output", output_template(settings["folder"], settings["by_artist_album"])]
    ffmpeg = find_program("ffmpeg")
    if ffmpeg:
        args += ["--ffmpeg", ffmpeg]
    if settings.get("client_id") and settings.get("client_secret"):
        args += ["--client-id", settings["client_id"], "--client-secret", settings["client_secret"]]
    return args


def parse_line(raw):
    """Ubah satu baris keluaran spotDL menjadi (jenis, data) atau None jika diabaikan."""
    line = ANSI.sub("", raw).rstrip()
    if not line.strip() or BOX.search(line):
        return None
    body = PREFIX.sub("", line).strip()
    match = COMPLETE.search(body)
    if match:
        return "overall", (int(match.group(1)), int(match.group(2)))
    match = STATUS.match(body)
    if match:
        return "song", (match.group("name").strip(), match.group("msg"))
    return "log", body or line.strip()


class Runner:
    def __init__(self, cancel):
        self.cancel = cancel
        self.process = None
        self.lock = threading.Lock()

    def start(self, args):
        env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8", NO_COLOR="1",
                   COLUMNS="300", TERM="dumb")
        env["PATH"] = os.pathsep.join([str(APP_DIR), env.get("PATH", "")])
        extra = {}
        if os.name == "nt":
            extra["creationflags"] = subprocess.CREATE_NO_WINDOW
        else:
            extra["start_new_session"] = True
        with self.lock:
            if self.cancel.is_set():
                raise Cancelled()
            self.process = subprocess.Popen(
                python_command() + args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                env=env, **extra)
        return self.process

    def kill(self):
        """Hentikan spotDL beserta proses turunannya (ffmpeg, dll)."""
        with self.lock:
            process = self.process
            if process is None or process.poll() is not None:
                return
            try:
                if os.name == "nt":
                    subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)],
                                   capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
                else:
                    os.killpg(process.pid, signal.SIGTERM)
            except OSError:
                process.kill()

    def run(self, args, on_event):
        """Jalankan spotDL dan kirim tiap baris yang sudah diurai. Mengembalikan kode keluar."""
        process = self.start(args)
        for raw in process.stdout:
            event = parse_line(raw)
            if event:
                on_event(*event)
        process.wait()
        if self.cancel.is_set():
            raise Cancelled()
        return process.returncode


def last_error(lines):
    """Ambil baris galat paling informatif dari log."""
    for line in reversed(lines):
        if re.search(r"(Error|Exception|Forbidden|rate.?limit|Failed|No results)", line, re.I):
            return line
    return lines[-1] if lines else None


# ---------------------------------------------------------------------------
# Tampilan
# ---------------------------------------------------------------------------
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Music Downloader (spotDL)")
        self.geometry("820x640")
        self.minsize(700, 560)

        self.events = queue.Queue()
        self.cancel = threading.Event()
        self.runner = None
        self.busy = False

        music = Path.home() / "Music"
        folder = music if music.is_dir() else Path.home() / "Downloads"
        if not folder.is_dir():
            folder = Path.home()

        self.format_var = tk.StringVar(value="mp3")
        self.bitrate_var = tk.StringVar(value="auto")
        self.provider_var = tk.StringVar(value="YouTube Music")
        self.overwrite_var = tk.StringVar(value="Lewati yang sudah ada")
        self.folder_var = tk.StringVar(value=str(folder))
        self.tree_var = tk.BooleanVar(value=False)
        self.id_var = tk.StringVar()
        self.secret_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Siap.")

        self.build_ui()
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.after(100, self.poll_events)
        self.check_requirements()

    def build_ui(self):
        root = ttk.Frame(self, padding=12)
        root.pack(fill="both", expand=True)
        root.columnconfigure(1, weight=1)
        root.rowconfigure(1, weight=2)
        root.rowconfigure(9, weight=3)

        ttk.Label(root, text="Link Spotify atau judul lagu (satu per baris):").grid(
            row=0, column=0, columnspan=3, sticky="w")
        box = ttk.Frame(root)
        box.grid(row=1, column=0, columnspan=3, sticky="nsew", pady=(4, 8))
        box.columnconfigure(0, weight=1)
        box.rowconfigure(0, weight=1)
        self.query_box = tk.Text(box, height=5, wrap="none", undo=True)
        scroll = ttk.Scrollbar(box, orient="vertical", command=self.query_box.yview)
        self.query_box.configure(yscrollcommand=scroll.set)
        self.query_box.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        self.query_box.focus()

        ttk.Label(root, text="Contoh: https://open.spotify.com/track/...   atau   Coldplay - Yellow",
                  foreground="gray").grid(row=2, column=0, columnspan=3, sticky="w", pady=(0, 8))

        options = ttk.Frame(root)
        options.grid(row=3, column=0, columnspan=3, sticky="ew")
        for column, (label, var, values, width) in enumerate((
                ("Format:", self.format_var, FORMATS, 7),
                ("Kualitas:", self.bitrate_var, BITRATES, 8),
                ("Sumber audio:", self.provider_var, list(PROVIDERS), 14))):
            ttk.Label(options, text=label).grid(row=0, column=column * 2, sticky="w")
            ttk.Combobox(options, textvariable=var, values=values, state="readonly",
                         width=width).grid(row=0, column=column * 2 + 1, sticky="w", padx=(6, 16))
        ttk.Label(options, text="Jika file ada:").grid(row=1, column=0, sticky="w", pady=(8, 0))
        ttk.Combobox(options, textvariable=self.overwrite_var, values=list(OVERWRITE), state="readonly",
                     width=22).grid(row=1, column=1, columnspan=3, sticky="w", padx=(6, 16), pady=(8, 0))
        ttk.Checkbutton(options, text="Susun ke folder Artis/Album", variable=self.tree_var).grid(
            row=1, column=4, columnspan=2, sticky="w", pady=(8, 0))

        folder_row = ttk.Frame(root)
        folder_row.grid(row=4, column=0, columnspan=3, sticky="ew", pady=8)
        ttk.Label(folder_row, text="Simpan ke:").pack(side="left")
        ttk.Entry(folder_row, textvariable=self.folder_var).pack(side="left", fill="x", expand=True, padx=8)
        ttk.Button(folder_row, text="Pilih...", command=self.choose_folder).pack(side="left")

        advanced = ttk.LabelFrame(root, text="Opsional: akun pengembang Spotify (jika sering gagal/kena batas)",
                                  padding=6)
        advanced.grid(row=5, column=0, columnspan=3, sticky="ew")
        advanced.columnconfigure(1, weight=1)
        advanced.columnconfigure(3, weight=1)
        ttk.Label(advanced, text="Client ID:").grid(row=0, column=0, sticky="w")
        ttk.Entry(advanced, textvariable=self.id_var).grid(row=0, column=1, sticky="ew", padx=(6, 12))
        ttk.Label(advanced, text="Client Secret:").grid(row=0, column=2, sticky="w")
        ttk.Entry(advanced, textvariable=self.secret_var, show="*").grid(row=0, column=3, sticky="ew", padx=6)

        buttons = ttk.Frame(root)
        buttons.grid(row=6, column=0, columnspan=3, sticky="ew", pady=8)
        self.start_button = ttk.Button(buttons, text="Download", command=self.start_download)
        self.stop_button = ttk.Button(buttons, text="Stop", command=self.stop, state="disabled")
        self.clear_button = ttk.Button(buttons, text="Bersihkan Daftar", command=self.clear_queries)
        self.start_button.pack(side="left", padx=(0, 8))
        self.stop_button.pack(side="left")
        self.clear_button.pack(side="right")

        progress = ttk.Frame(root)
        progress.grid(row=7, column=0, columnspan=3, sticky="ew")
        self.progress = ttk.Progressbar(progress, maximum=100)
        self.progress.pack(fill="x")
        ttk.Label(progress, textvariable=self.status_var).pack(anchor="w", pady=(4, 6))

        ttk.Label(root, text="Log:").grid(row=8, column=0, sticky="w")
        log_frame = ttk.Frame(root)
        log_frame.grid(row=9, column=0, columnspan=3, sticky="nsew")
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        self.log_box = tk.Text(log_frame, height=7, wrap="word", state="disabled")
        log_scroll = ttk.Scrollbar(log_frame, orient="vertical", command=self.log_box.yview)
        self.log_box.configure(yscrollcommand=log_scroll.set)
        self.log_box.grid(row=0, column=0, sticky="nsew")
        log_scroll.grid(row=0, column=1, sticky="ns")

    # ----- komunikasi thread -> GUI (Tkinter hanya boleh diubah dari thread utama)
    def emit(self, kind, *data):
        self.events.put((kind, data))

    def log(self, message):
        self.emit("log", message)

    def poll_events(self):
        try:
            for _ in range(300):
                kind, data = self.events.get_nowait()
                if kind == "log":
                    self.log_box.configure(state="normal")
                    self.log_box.insert("end", data[0] + "\n")
                    self.log_box.see("end")
                    self.log_box.configure(state="disabled")
                elif kind == "overall":
                    done, total = data
                    self.progress.stop()
                    self.progress.configure(mode="determinate", maximum=max(total, 1), value=done)
                    self.status_var.set(f"{done}/{total} lagu selesai")
                elif kind == "song":
                    name, message = data
                    self.status_var.set(f"{name}: {STATUS_ID.get(message, message)}")
                elif kind == "done":
                    determinate = str(self.progress.cget("mode")) == "determinate"
                    value = float(self.progress["value"])
                    self.progress.stop()  # stop() mengembalikan bar ke 0
                    self.progress.configure(mode="determinate", value=value if determinate else 0)
                    self.set_busy(False)
                    self.status_var.set(data[0])
        except queue.Empty:
            pass
        self.after(100, self.poll_events)

    # ----- aksi
    def check_requirements(self):
        if not spotdl_installed():
            self.log("spotDL belum terpasang. Jalankan:  pip install -U spotdl")
        if not find_program("ffmpeg"):
            self.log("FFmpeg belum ditemukan. Wajib untuk konversi audio. "
                     "Pasang FFmpeg, atau jalankan:  spotdl --download-ffmpeg")
        if not (find_program("deno") or find_program("node")):
            self.log("Deno/Node.js belum ditemukan. Tanpa itu pencarian di YouTube bisa gagal. "
                     "Disarankan memasang Deno, atau jalankan:  spotdl --download-deno")

    def set_busy(self, busy):
        self.busy = busy
        self.start_button.configure(state="disabled" if busy else "normal")
        self.clear_button.configure(state="disabled" if busy else "normal")
        self.stop_button.configure(state="normal" if busy else "disabled")

    def choose_folder(self):
        folder = filedialog.askdirectory(initialdir=self.folder_var.get())
        if folder:
            self.folder_var.set(folder)

    def clear_queries(self):
        self.query_box.delete("1.0", "end")

    def start_download(self):
        if self.busy:
            return
        queries = clean_queries(self.query_box.get("1.0", "end"))
        if not queries:
            messagebox.showinfo("Info", "Tempel link Spotify atau ketik judul lagu terlebih dahulu.")
            return
        if any(q.startswith("-") for q in queries):
            messagebox.showerror("Input tidak valid", "Baris tidak boleh diawali tanda minus (-).")
            return
        if not spotdl_installed():
            messagebox.showerror("spotDL belum terpasang",
                                 "Jalankan perintah ini, lalu coba lagi:\n\npip install -U spotdl")
            return
        if not find_program("ffmpeg"):
            messagebox.showerror("FFmpeg tidak ada",
                                 "Pasang FFmpeg dulu, atau letakkan ffmpeg di folder program ini.")
            return
        folder = self.folder_var.get().strip()
        try:
            os.makedirs(folder, exist_ok=True)
        except (OSError, ValueError) as error:
            messagebox.showerror("Folder", f"Folder tidak bisa dipakai:\n{error}")
            return

        client_id, client_secret = self.id_var.get().strip(), self.secret_var.get().strip()
        if bool(client_id) != bool(client_secret):
            messagebox.showerror("Akun Spotify", "Isi Client ID dan Client Secret sekaligus, atau kosongkan keduanya.")
            return
        settings = {
            "format": self.format_var.get(), "bitrate": self.bitrate_var.get(),
            "provider": PROVIDERS[self.provider_var.get()],
            "overwrite": OVERWRITE[self.overwrite_var.get()],
            "folder": folder, "by_artist_album": self.tree_var.get(),
            "client_id": client_id, "client_secret": client_secret,
        }
        self.cancel.clear()
        self.runner = Runner(self.cancel)
        self.set_busy(True)
        self.progress.configure(mode="indeterminate")
        self.progress.start(15)
        self.status_var.set("Menyiapkan...")
        threading.Thread(target=self.worker, args=(queries, settings), daemon=True).start()

    def worker(self, queries, settings):
        lines = []
        finished = {"count": 0, "total": 0}

        def on_event(kind, data):
            if kind == "overall":
                finished["count"], finished["total"] = data
                self.emit("overall", *data)
            elif kind == "song":
                self.emit("song", *data)
                if data[1] in ("Done", "Error"):
                    self.log(f"{data[0]}: {STATUS_ID[data[1]]}")
            else:
                lines.append(data)
                self.log(data)

        self.log(f"Memproses {len(queries)} permintaan...")
        try:
            code = self.runner.run(build_args(queries, settings), on_event)
        except Cancelled:
            self.emit("done", "Dihentikan.", None)
            return
        except OSError as error:
            self.log(f"Gagal menjalankan spotDL: {error}")
            self.emit("done", "Gagal menjalankan spotDL.", None)
            return
        if code != 0:
            self.log(f"Gagal: {last_error(lines) or f'spotDL berhenti dengan kode {code}'}")
            self.emit("done", "Gagal (lihat log).", None)
        else:
            count, total = finished["count"], finished["total"]
            text = f"Selesai. {count}/{total} lagu diproses." if total else "Selesai."
            self.emit("done", text, None)

    def stop(self):
        self.cancel.set()
        if self.runner:
            self.runner.kill()
        self.stop_button.configure(state="disabled")
        self.status_var.set("Menghentikan...")

    def on_close(self):
        if self.busy and not messagebox.askokcancel("Keluar", "Proses masih berjalan. Tetap keluar?"):
            return
        self.cancel.set()
        if self.runner:
            self.runner.kill()
        self.destroy()


if __name__ == "__main__":
    App().mainloop()
