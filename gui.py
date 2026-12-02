import json
import os
import signal
import subprocess
import sys
import tkinter as tk
from datetime import datetime, timezone
from pathlib import Path
from queue import Empty, Queue
from threading import Event, Thread
from tkinter import filedialog, messagebox, ttk
from tkinter.font import nametofont
from urllib.parse import urlsplit

from image_dimensions import DimensionLimits


ROOT = Path(__file__).resolve().parent
BACKGROUND = "#080808"
PANEL = "#131313"
FIELD = "#0d0d0d"
SURFACE = "#202020"
HOVER = "#2b2b2b"
BORDER = "#363636"
TEXT = "#f2f2f2"
MUTED = "#b3b3b3"
ACCENT = "#a5b9ff"
ACCENT_HOVER = "#becdff"
ACCENT_PRESSED = "#8ca5f7"


def configure_theme(root):
    root.configure(background=BACKGROUND)
    family = nametofont("TkDefaultFont", root=root).actual("family")
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", background=PANEL, foreground=TEXT, bordercolor=BORDER,
                    lightcolor=PANEL, darkcolor=PANEL, troughcolor=FIELD,
                    focuscolor=ACCENT, font="TkDefaultFont")
    style.map(".", background=[("disabled", PANEL), ("active", HOVER)],
              foreground=[("disabled", MUTED)],
              selectbackground=[("!focus", HOVER)], selectforeground=[("!focus", TEXT)])
    style.configure("Window.TFrame", background=BACKGROUND)
    style.configure("Title.TLabel", background=BACKGROUND, font=(family, 20, "bold"))
    style.configure("Section.TLabel", font=(family, 10, "bold"))
    style.configure("Muted.TLabel", foreground=MUTED)
    style.configure("Status.TLabel", foreground=ACCENT)
    style.configure("Card.TFrame", borderwidth=1, relief="solid")
    style.configure("Inset.TFrame", background=FIELD, borderwidth=1, relief="solid")
    style.configure("Inset.TLabel", background=FIELD)
    style.configure("InsetHint.TLabel", background=FIELD, foreground=MUTED)
    style.configure("InsetHeading.TLabel", background=FIELD, font=(family, 10, "bold"))

    style.configure("TEntry", fieldbackground=FIELD, insertcolor=TEXT, padding=(9, 6),
                    lightcolor=FIELD, darkcolor=FIELD,
                    selectbackground=ACCENT, selectforeground=BACKGROUND)
    style.map("TEntry", bordercolor=[("focus", ACCENT)], lightcolor=[("focus", ACCENT)],
              fieldbackground=[("disabled", PANEL)], foreground=[("disabled", MUTED)])

    style.configure("TButton", background=SURFACE, lightcolor=SURFACE,
                    darkcolor=SURFACE, padding=(13, 7), relief="flat")
    style.map("TButton", background=[("pressed", PANEL), ("active", HOVER)],
              bordercolor=[("focus", ACCENT)],
              lightcolor=[("pressed", PANEL)], darkcolor=[("pressed", PANEL)])
    style.configure("Primary.TButton", background=ACCENT, foreground=BACKGROUND,
                    bordercolor=ACCENT, lightcolor=ACCENT, darkcolor=ACCENT,
                    font=(family, 10, "bold"))
    primary_colors = [("disabled", SURFACE), ("pressed", ACCENT_PRESSED), ("active", ACCENT_HOVER)]
    style.map("Primary.TButton", background=primary_colors, lightcolor=primary_colors,
              darkcolor=primary_colors,
              foreground=[("disabled", MUTED)],
              bordercolor=[("disabled", BORDER), ("focus", TEXT)])

    style.configure("TCheckbutton", indicatorbackground=FIELD, indicatorforeground=BACKGROUND,
                    indicatormargin=(0, 0, 6, 0))
    style.map("TCheckbutton", background=[("active", PANEL)],
              indicatorbackground=[("selected", ACCENT), ("active", HOVER)])

    style.configure("TNotebook", background=BACKGROUND, borderwidth=1, tabmargins=(0, 0, 0, 0))
    # The clam tab border changes shape on selection. Use its rectangular panel border.
    [(_, tab_layout)] = style.layout("TNotebook.Tab")
    style.layout("TNotebook.Tab", [("Notebook.client", tab_layout)])
    style.configure("TNotebook.Tab", background=SURFACE, lightcolor=SURFACE, darkcolor=SURFACE,
                    foreground=TEXT, padding=(16, 9))
    tab_colors = [("selected", "#343434"), ("active", HOVER)]
    style.map("TNotebook.Tab", background=tab_colors, lightcolor=tab_colors, darkcolor=tab_colors,
              padding=[], expand=[])

    style.configure("Vertical.TScrollbar", background=HOVER, lightcolor=HOVER,
                    darkcolor=HOVER, arrowcolor=MUTED)
    style.map("Vertical.TScrollbar", background=[("active", BORDER)])


def read_job_output(stream, lines):
    with stream:
        for line in stream:
            lines.put(line)


def terminate_job(process):
    if os.name == "nt":
        if process.poll() is None:
            taskkill = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "taskkill.exe"
            try:
                result = subprocess.run(
                    [str(taskkill), "/PID", str(process.pid), "/T", "/F"],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    creationflags=subprocess.CREATE_NO_WINDOW, timeout=5,
                )
                if result.returncode == 0:
                    return True
            except (OSError, subprocess.TimeoutExpired):
                pass
            process.kill()
        return False
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    return True


class DimensionFields(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent, style="Inset.TFrame", padding=(12, 9))
        self.entries = {}
        self.columnconfigure((1, 2, 4, 5), weight=1, uniform="limit")
        ttk.Label(self, text="Image size filter (px)", style="InsetHeading.TLabel").grid(
            row=0, column=0, columnspan=6, sticky="w", pady=(0, 5)
        )
        for axis, first_column in (("width", 0), ("height", 3)):
            ttk.Label(self, text=axis.title(), style="Inset.TLabel").grid(
                row=2, column=first_column, sticky="w", padx=(12 if first_column else 0, 9)
            )
            for offset, (bound, label) in enumerate((("min", "Min"), ("max", "Max")), 1):
                column = first_column + offset
                ttk.Label(self, text=label, style="InsetHint.TLabel").grid(
                    row=1, column=column, sticky="w", padx=(0, 7)
                )
                entry = ttk.Entry(self, width=10)
                entry.grid(row=2, column=column, sticky="ew", padx=(0, 7))
                self.entries[f"{bound}_{axis}"] = entry
        ttk.Label(self, text="Blank fields have no limit.", style="InsetHint.TLabel").grid(
            row=3, column=0, columnspan=6, sticky="w", pady=(6, 0)
        )

    def cli_args(self):
        values = {key: entry.get().strip() for key, entry in self.entries.items()}
        try:
            numbers = {key: int(value) for key, value in values.items() if value}
        except ValueError:
            raise ValueError("Enter image size limits as whole numbers.") from None
        DimensionLimits(**numbers)
        return [part for key, value in numbers.items()
                for part in (f"--{key.replace('_', '-')}", str(value))]

    def set_enabled(self, enabled):
        for entry in self.entries.values():
            entry.state(["!disabled"] if enabled else ["disabled"])


class App:
    def __init__(self, root):
        self.root = root
        self.events = Queue()
        self.run_buttons = []
        self.running = False
        self.stop_requested = Event()
        self.status = tk.StringVar(value="Ready")

        root.title("Grab-Those-Images")
        root.protocol("WM_DELETE_WINDOW", self.close)
        configure_theme(root)

        layout = ttk.Frame(root, padding=(20, 16), style="Window.TFrame")
        layout.pack(fill="both", expand=True)
        ttk.Label(layout, text="Grab-Those-Images", style="Title.TLabel").pack(
            anchor="w", pady=(0, 14)
        )
        tabs = ttk.Notebook(layout)
        tabs.pack(fill="x")
        tabs.enable_traversal()
        self.build_scraper(self.add_tab(tabs, "Scrape chapters"))
        self.build_cdn(self.add_tab(tabs, "Download from URL lists"))
        self.build_manga_export(self.add_tab(tabs, "Export..."))

        log_panel = ttk.Frame(layout, style="Card.TFrame", padding=12)
        log_panel.pack(fill="both", expand=True, pady=(14, 0))
        log_panel.columnconfigure(0, weight=1)
        log_panel.rowconfigure(1, weight=1)
        log_header = ttk.Frame(log_panel)
        log_header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        ttk.Label(log_header, text="Activity", style="Section.TLabel").pack(side="left")
        ttk.Button(log_header, text="Save log…", command=self.save_activity_log).pack(
            side="right", padx=(12, 0)
        )
        self.stop_button = ttk.Button(log_header, text="Stop job", command=self.stop_job,
                                      state="disabled")
        self.stop_button.pack(side="right", padx=(12, 0))
        ttk.Label(log_header, textvariable=self.status, style="Status.TLabel").pack(side="right")
        scrollbar = ttk.Scrollbar(log_panel, orient="vertical")
        scrollbar.grid(row=1, column=1, sticky="ns", padx=(5, 0))
        self.log = tk.Text(
            log_panel, height=6, width=1, wrap="word", state="disabled", font="TkFixedFont",
            background=FIELD, foreground=TEXT, selectbackground=ACCENT, selectforeground=BACKGROUND,
            borderwidth=0, highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT,
            padx=9, pady=7, yscrollcommand=scrollbar.set,
        )
        self.log.grid(row=1, column=0, sticky="nsew")
        scrollbar.configure(command=self.log.yview)
        layout.update_idletasks()
        min_width = max(590, layout.winfo_reqwidth())
        min_height = layout.winfo_reqheight()
        root.minsize(min_width, min_height)
        root.geometry(f"{max(820, min_width)}x{max(660, min_height)}")
        self.url_entry.focus_set()
        root.after(75, self.poll_events)

    def add_tab(self, notebook, title):
        panel = ttk.Frame(notebook, padding=(16, 12))
        panel.columnconfigure(1, weight=1)
        notebook.add(panel, text=title)
        return panel

    def add_entry(self, panel, row, title, *, folder=False):
        ttk.Label(panel, text=title).grid(row=row, column=0, sticky="w")
        entry = ttk.Entry(panel)
        entry.grid(row=row, column=1, columnspan=1 if folder else 2, sticky="ew", padx=(12, 0), pady=4)
        if folder:
            def browse():
                selected = filedialog.askdirectory(parent=self.root)
                if selected:
                    entry.delete(0, tk.END)
                    entry.insert(0, selected)

            ttk.Button(panel, text="Browse…", command=browse).grid(row=row, column=2, padx=(8, 0))
        return entry

    def add_run_button(self, panel, row, title, command):
        button = ttk.Button(panel, text=title, command=command, style="Primary.TButton")
        button.grid(row=row, column=0, columnspan=3, sticky="e", pady=(10, 0))
        self.run_buttons.append(button)

    def build_scraper(self, panel):
        self.url_entry = self.add_entry(panel, 0, "Series index URL")
        self.retry_entry = self.add_entry(panel, 1, "Chapters (optional)")
        ttk.Label(panel, text="Example: 12-15,18", style="Muted.TLabel").grid(
            row=2, column=1, sticky="w", padx=12
        )
        self.scrape_output = self.add_entry(panel, 3, "Output folder (optional)", folder=True)
        self.extract_only = tk.BooleanVar()
        self.use_requests = tk.BooleanVar()
        options = ttk.Frame(panel)
        options.grid(row=4, column=0, columnspan=3, sticky="w", pady=6)
        ttk.Checkbutton(options, text="Save URLs only", variable=self.extract_only,
                        command=self.toggle_scrape_filter).pack(side="left")
        ttk.Checkbutton(options, text="Fetch index with requests",
                        variable=self.use_requests).pack(side="left", padx=(16, 0))
        self.scrape_dimensions = DimensionFields(panel)
        self.scrape_dimensions.grid(row=5, column=0, columnspan=3, sticky="ew")
        self.add_run_button(panel, 6, "Start scrape", self.run_scraper)

    def build_cdn(self, panel):
        self.cdn_folder = self.add_entry(panel, 0, "URL list folder", folder=True)
        self.cdn_dimensions = DimensionFields(panel)
        self.cdn_dimensions.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(8, 0))
        self.add_run_button(panel, 2, "Download images", self.run_cdn)

    def build_manga_export(self, panel):
        self.manga_folder = self.add_entry(panel, 0, "Manga folder", folder=True)
        self.manga_output = self.add_entry(panel, 1, "Output folder (optional)", folder=True)
        self.manga_name = self.add_entry(panel, 2, "Output name (optional)")
        self.manga_format = tk.StringVar(value="pdf")
        self.rebuild_pdf = tk.BooleanVar()
        self.common_size = tk.BooleanVar()

        ttk.Label(panel, text="Format").grid(row=3, column=0, sticky="w")
        formats = ttk.Frame(panel)
        formats.grid(row=3, column=1, columnspan=2, sticky="w", padx=(12, 0), pady=6)
        for value in ("pdf", "cbz"):
            ttk.Radiobutton(formats, text=value.upper(), value=value, variable=self.manga_format,
                            command=self.update_manga_options).pack(side="left", padx=(0, 16))
        self.rebuild_option = ttk.Checkbutton(
            formats, text="Rebuild PDF from scratch", variable=self.rebuild_pdf
        )
        self.rebuild_option.pack(side="left")

        ttk.Checkbutton(panel, text="Keep only the most common exact image size",
                        variable=self.common_size, command=self.update_manga_options).grid(
            row=4, column=0, columnspan=3, sticky="w", pady=(0, 8)
        )
        self.manga_dimensions = DimensionFields(panel)
        self.manga_dimensions.grid(row=5, column=0, columnspan=3, sticky="ew")

        actions = ttk.Frame(panel)
        actions.grid(row=6, column=0, columnspan=3, sticky="e", pady=(10, 0))
        preview = ttk.Button(actions, text="Preview page sizes",
                             command=lambda: self.run_manga_export(preview=True))
        preview.pack(side="left", padx=(0, 8))
        export = ttk.Button(actions, text="Export manga", command=self.run_manga_export,
                            style="Primary.TButton")
        export.pack(side="left")
        self.run_buttons.extend([preview, export])

    def update_manga_options(self):
        self.manga_dimensions.set_enabled(not self.common_size.get())
        self.rebuild_option.state(["!disabled"] if self.manga_format.get() == "pdf" else ["disabled"])

    def toggle_scrape_filter(self):
        self.scrape_dimensions.set_enabled(not self.extract_only.get())

    def run_scraper(self):
        url = self.url_entry.get().strip()
        try:
            parsed = urlsplit(url)
            if parsed.scheme not in {"http", "https"} or not parsed.hostname:
                raise ValueError
        except ValueError:
            self.input_error("Enter a series index URL starting with http:// or https://.")
            return

        args = [url]
        try:
            if output := self.read_folder(self.scrape_output, optional=True):
                args.extend(["--output-dir", output])
            if self.extract_only.get():
                args.append("--extract-only")
            else:
                args.extend(self.scrape_dimensions.cli_args())
        except ValueError as error:
            self.input_error(str(error))
            return
        if retry := self.retry_entry.get().strip():
            args.extend(["--retry-chapter", retry])
        if self.use_requests.get():
            args.append("--use-requests")
        self.start("scraper.py", "Scrape", args)

    def run_cdn(self):
        try:
            folder = self.read_folder(self.cdn_folder)
            dimensions = self.cdn_dimensions.cli_args()
        except ValueError as error:
            self.input_error(str(error))
            return
        self.start("cdn_downloader.py", "Download", ["--folder", folder, *dimensions])

    def run_manga_export(self, *, preview=False):
        output_format = self.manga_format.get()
        try:
            folder = self.read_folder(self.manga_folder)
            dimensions = ["--common-size"] if self.common_size.get() else self.manga_dimensions.cli_args()
            output = None if preview else self.read_folder(self.manga_output, optional=True)
        except ValueError as error:
            self.input_error(str(error))
            return
        args = [folder, "--format", output_format, *dimensions]
        if preview:
            self.start("manga_to_pdf.py", "Page size preview", [*args, "--preview"])
            return
        if output:
            args.extend(["--output-dir", output])
        if name := self.manga_name.get().strip():
            if any(character in name for character in '/\\:*?"<>|'):
                self.input_error("Enter an output filename without a folder path.")
                return
            args.extend(["--name", name])
        if output_format == "pdf" and self.rebuild_pdf.get():
            args.append("--rebuild")
        self.start("manga_to_pdf.py", f"{output_format.upper()} export", args)

    def read_folder(self, entry, *, optional=False):
        value = entry.get().strip()
        if optional and not value:
            return None
        folder = Path(value).expanduser()
        if not value or not folder.is_dir():
            raise ValueError("Select an existing output folder." if optional else "Select an existing folder.")
        return str(folder.resolve())

    def input_error(self, message):
        messagebox.showerror("Check your input", message, parent=self.root)

    def start(self, script, label, args):
        self.running = True
        self.stop_requested.clear()
        self.stop_button.state(["!disabled"])
        for button in self.run_buttons:
            button.state(["disabled"])
        self.status.set(f"{label} running…")
        self.append_log(f"\n--- {label} started ---\n")
        Thread(target=self.run_process, args=(script, label, args), daemon=True).start()

    def stop_job(self):
        if self.running:
            self.stop_button.state(["disabled"])
            self.status.set("Stopping job…")
            self.stop_requested.set()

    def run_process(self, script, label, args):
        command = [sys.executable, "-u", "-X", "utf8", str(ROOT / script), *args]
        if self.stop_requested.is_set():
            status = f"{label} stopped"
        else:
            try:
                process = subprocess.Popen(
                    command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    encoding="utf-8", errors="replace", start_new_session=os.name != "nt",
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
                )
            except OSError as error:
                self.events.put(("log", f"Could not start {script}: {error}\n"))
                status = f"{label} failed"
            else:
                status = self.monitor_process(process, label)
        self.events.put(("done", status))

    def monitor_process(self, process, label):
        lines = Queue()
        reader = Thread(target=read_job_output, args=(process.stdout, lines), daemon=True)
        reader.start()
        # Read stdout separately so a silent subprocess cannot block a stop request.
        while True:
            if not reader.is_alive() and lines.empty() and (code := process.poll()) is not None:
                return f"{label} finished" if code == 0 else f"{label} failed (exit {code})"
            if self.stop_requested.is_set():
                try:
                    tree_stopped = terminate_job(process)
                    process.wait(timeout=5)
                except (OSError, subprocess.TimeoutExpired) as error:
                    self.stop_requested.clear()
                    self.events.put(("stop_failed", f"Could not stop {label}: {error}"))
                else:
                    reader.join(timeout=0.25)
                    for _ in range(lines.qsize()):
                        self.events.put(("log", lines.get_nowait()))
                    if not tree_stopped:
                        self.events.put(("log", "Windows could not confirm that child processes stopped.\n"))
                    return f"{label} stopped"
            try:
                self.events.put(("log", lines.get(timeout=0.1)))
            except Empty:
                continue

    def append_log(self, text):
        self.log.configure(state="normal")
        self.log.insert(tk.END, text)
        self.log.see(tk.END)
        self.log.configure(state="disabled")

    def save_activity_log(self):
        filename = filedialog.asksaveasfilename(
            parent=self.root,
            title="Save activity log",
            initialfile="activity-log.json",
            defaultextension=".json",
            filetypes=[("JSON files", "*.json")],
        )
        if not filename:
            return

        snapshot = {
            "saved_at": datetime.now(timezone.utc).isoformat(),
            "status": self.status.get(),
            "lines": self.log.get("1.0", "end-1c").splitlines(),
        }
        try:
            Path(filename).write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n",
                                      encoding="utf-8")
        except OSError as error:
            messagebox.showerror("Could not save activity log", str(error), parent=self.root)

    def poll_events(self):
        lines = []
        for _ in range(200):
            try:
                event, message = self.events.get_nowait()
            except Empty:
                break
            if event == "log":
                lines.append(message)
            elif event == "stop_failed":
                lines.append(f"{message}\n")
                self.status.set(message)
                self.stop_button.state(["!disabled"])
            else:
                lines.append(f"--- {message} ---\n")
                self.status.set(message)
                self.running = False
                self.stop_button.state(["disabled"])
                for button in self.run_buttons:
                    button.state(["!disabled"])
        if lines:
            self.append_log("".join(lines))
        self.root.after(75, self.poll_events)

    def close(self):
        if self.running:
            messagebox.showinfo("Job running", "Use Stop job in Activity or wait for the job to finish.",
                                parent=self.root)
        else:
            self.root.destroy()


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
