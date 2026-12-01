import os
import subprocess
import sys
import tkinter as tk
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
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
        self.build_pdf(self.add_tab(tabs, "Build PDF"))

        log_panel = ttk.Frame(layout, style="Card.TFrame", padding=12)
        log_panel.pack(fill="both", expand=True, pady=(14, 0))
        log_panel.columnconfigure(0, weight=1)
        log_panel.rowconfigure(1, weight=1)
        log_header = ttk.Frame(log_panel)
        log_header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        ttk.Label(log_header, text="Activity", style="Section.TLabel").pack(side="left")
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
        self.extract_only = tk.BooleanVar()
        self.use_requests = tk.BooleanVar()
        options = ttk.Frame(panel)
        options.grid(row=3, column=0, columnspan=3, sticky="w", pady=6)
        ttk.Checkbutton(options, text="Save URLs only", variable=self.extract_only,
                        command=self.toggle_scrape_filter).pack(side="left")
        ttk.Checkbutton(options, text="Fetch index with requests",
                        variable=self.use_requests).pack(side="left", padx=(16, 0))
        self.scrape_dimensions = DimensionFields(panel)
        self.scrape_dimensions.grid(row=4, column=0, columnspan=3, sticky="ew")
        self.add_run_button(panel, 5, "Start scrape", self.run_scraper)

    def build_cdn(self, panel):
        self.cdn_folder = self.add_entry(panel, 0, "URL list folder", folder=True)
        self.cdn_dimensions = DimensionFields(panel)
        self.cdn_dimensions.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(8, 0))
        self.add_run_button(panel, 2, "Download images", self.run_cdn)

    def build_pdf(self, panel):
        self.pdf_folder = self.add_entry(panel, 0, "Manga folder", folder=True)
        self.pdf_name = self.add_entry(panel, 1, "PDF name (optional)")
        self.rebuild_pdf = tk.BooleanVar()
        ttk.Checkbutton(panel, text="Rebuild from scratch", variable=self.rebuild_pdf).grid(
            row=2, column=0, columnspan=3, sticky="w", pady=6
        )
        self.add_run_button(panel, 3, "Build PDF", self.run_pdf)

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
        if self.extract_only.get():
            args.append("--extract-only")
        else:
            try:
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

    def run_pdf(self):
        try:
            folder = self.read_folder(self.pdf_folder)
        except ValueError as error:
            self.input_error(str(error))
            return
        args = [folder]
        if name := self.pdf_name.get().strip():
            name = name.removesuffix(".pdf")
            if not name or any(character in name for character in '/\\:*?"<>|'):
                self.input_error("Enter a PDF filename without a folder path.")
                return
            args.extend(["--name", name])
        if self.rebuild_pdf.get():
            args.append("--rebuild")
        self.start("manga_to_pdf.py", "PDF build", args)

    def read_folder(self, entry):
        value = entry.get().strip()
        folder = Path(value).expanduser()
        if not value or not folder.is_dir():
            raise ValueError("Select an existing folder.")
        return str(folder.resolve())

    def input_error(self, message):
        messagebox.showerror("Check your input", message, parent=self.root)

    def start(self, script, label, args):
        self.running = True
        for button in self.run_buttons:
            button.state(["disabled"])
        self.status.set(f"{label} running…")
        self.append_log(f"\n--- {label} started ---\n")
        Thread(target=self.run_process, args=(script, label, args), daemon=True).start()

    def run_process(self, script, label, args):
        command = [sys.executable, "-u", "-X", "utf8", str(ROOT / script), *args]
        try:
            with subprocess.Popen(
                command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                encoding="utf-8", errors="replace",
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            ) as process:
                for line in process.stdout:
                    self.events.put(("log", line))
                code = process.wait()
            status = f"{label} finished" if code == 0 else f"{label} failed (exit {code})"
        except OSError as error:
            self.events.put(("log", f"Could not start {script}: {error}\n"))
            status = f"{label} failed"
        self.events.put(("done", status))

    def append_log(self, text):
        self.log.configure(state="normal")
        self.log.insert(tk.END, text)
        self.log.see(tk.END)
        self.log.configure(state="disabled")

    def poll_events(self):
        lines = []
        for _ in range(200):
            try:
                event, message = self.events.get_nowait()
            except Empty:
                break
            if event == "log":
                lines.append(message)
            else:
                lines.append(f"--- {message} ---\n")
                self.status.set(message)
                self.running = False
                for button in self.run_buttons:
                    button.state(["!disabled"])
        if lines:
            self.append_log("".join(lines))
        self.root.after(75, self.poll_events)

    def close(self):
        if self.running:
            messagebox.showinfo("Job running", "Wait for the current job to finish before closing.",
                                parent=self.root)
        else:
            self.root.destroy()


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
