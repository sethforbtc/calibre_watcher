#!/usr/bin/env python3
"""
setup_wizard.py
===============
Interactive setup wizard for calibre_watcher.

Launches a GUI wizard by default (uses tkinter, which ships with Python).
For terminals / headless environments, run with the --cli flag:
    python setup_wizard.py --cli
"""

import os
import re
import sys
import subprocess
from pathlib import Path

SCRIPT_DIR   = Path(__file__).parent.resolve()
WATCHER_FILE = SCRIPT_DIR / "calibre_watcher.py"

DEFAULT_CALIBRE_BIN = r"C:\Program Files\Calibre2"
DEFAULT_SERVER_URL  = "http://localhost:8080"

CONTENT_SERVER_HELP = (
    "The Calibre Content Server lets calibre_watcher add books even while\n"
    "Calibre is open. Without it the watcher still works — it just retries\n"
    "automatically until Calibre is closed or the server starts.\n\n"
    "How to enable the Content Server in Calibre:\n"
    "  1. Open Calibre\n"
    "  2. Click Preferences (toolbar) → Sharing → Sharing over the net\n"
    "  3. Check  'Run server automatically when Calibre starts'\n"
    "  4. Optional: check 'Require username and password'\n"
    "     → click 'Manage user accounts' → add a user account\n"
    "  5. Click Apply, then Start Server\n\n"
    "The default URL is http://localhost:8080\n"
    "Change the port in Calibre Preferences if you use a different one."
)


# ─── Shared utilities ─────────────────────────────────────────────

def find_calibre_bin() -> str:
    """Try to auto-detect the Calibre installation directory."""
    candidates = [
        r"C:\Program Files\Calibre2",
        r"C:\Program Files (x86)\Calibre2",
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Calibre2"),
    ]
    for path in candidates:
        if os.path.isfile(os.path.join(path, "calibredb.exe")):
            return path
    return DEFAULT_CALIBRE_BIN


def find_calibre_library() -> str:
    """Try to auto-detect the default Calibre library location."""
    default = str(Path.home() / "Calibre Library")
    return default  # return as suggestion whether or not it exists yet


def write_config(config: dict) -> None:
    """
    Patch calibre_watcher.py in-place with the user's settings.
    Uses regex to find and replace each config variable's value.
    """
    if not WATCHER_FILE.exists():
        raise FileNotFoundError(
            f"Could not find calibre_watcher.py at:\n{WATCHER_FILE}\n\n"
            "Make sure setup_wizard.py is in the same folder as calibre_watcher.py."
        )

    content = WATCHER_FILE.read_text(encoding="utf-8")

    def patch(text: str, var: str, value: str) -> str:
        # Use r"..." for Windows paths (containing backslashes), plain "..." otherwise
        quoted = f'r"{value}"' if "\\" in value else f'"{value}"'
        return re.sub(
            rf'^({re.escape(var)}\s*=\s*).*$',
            lambda m: m.group(1) + quoted,
            text,
            flags=re.MULTILINE,
        )

    for var, key in [
        ("WATCH_FOLDER",            "watch_folder"),
        ("ARCHIVE_FOLDER",          "archive_folder"),
        ("CALIBRE_BIN",             "calibre_bin"),
        ("CALIBRE_LIBRARY",         "calibre_library"),
        ("CALIBRE_SERVER_URL",      "server_url"),
        ("CALIBRE_SERVER_USERNAME", "server_username"),
        ("CALIBRE_SERVER_PASSWORD", "server_password"),
    ]:
        content = patch(content, var, config.get(key, ""))

    WATCHER_FILE.write_text(content, encoding="utf-8")


def install_requirements() -> tuple[bool, str]:
    """Run pip install -r requirements.txt and return (success, output)."""
    req = SCRIPT_DIR / "requirements.txt"
    result = subprocess.run(
        [sys.executable, "-m", "pip", "install", "-r", str(req)],
        capture_output=True, text=True,
    )
    return result.returncode == 0, result.stdout + result.stderr


# ─── CLI wizard ───────────────────────────────────────────────────

def run_cli() -> None:
    """Terminal-based setup wizard."""
    os.system("")  # enable ANSI colour codes in Windows cmd

    BOLD  = "\033[1m"
    GREEN = "\033[92m"
    CYAN  = "\033[96m"
    RESET = "\033[0m"

    def banner(text):
        print(f"\n{BOLD}{CYAN}{text}{RESET}")
        print("─" * len(text))

    def ask(prompt, default="", required=True):
        hint = f"  [{default}]  " if default else "  "
        while True:
            val = input(f"{prompt}\n{hint}").strip() or default
            if val or not required:
                return val
            print("  (required — please enter a value)")

    print()
    print(f"{BOLD}{'═'*58}{RESET}")
    print(f"{BOLD}  Calibre Watcher — Setup Wizard{RESET}")
    print(f"{BOLD}{'═'*58}{RESET}")
    print("\nThis wizard writes your settings into calibre_watcher.py")
    print("and installs the required Python dependency (watchdog).\n")

    # ── Step 1: Folders ───────────────────────────────────────────
    banner("STEP 1 of 4  —  Watch & Archive Folders")
    watch   = ask("Folder to watch for incoming ebook files (will be created if missing)")
    archive = ask("Folder where originals are moved after processing (will be created if missing)")

    # ── Step 2: Calibre paths ─────────────────────────────────────
    banner("STEP 2 of 4  —  Calibre Paths")
    calibre_bin = ask("Calibre installation folder", find_calibre_bin())
    calibre_lib = ask("Calibre library folder", find_calibre_library())

    # ── Step 3: Content Server ────────────────────────────────────
    banner("STEP 3 of 4  —  Content Server  (optional)")
    print()
    print(CONTENT_SERVER_HELP)
    print()
    use_srv = input("Do you use Calibre's Content Server? (y/n)  [y]: ").strip().lower()
    use_srv = (use_srv != "n")

    server_url = server_user = server_pass = ""

    if use_srv:
        server_url  = ask("Content Server URL", DEFAULT_SERVER_URL)
        server_user = ask("Username  (blank = no authentication required)", required=False)
        if server_user:
            server_pass = ask("Password", required=False)

    # ── Step 4: Review ────────────────────────────────────────────
    banner("STEP 4 of 4  —  Review & Confirm")
    print(f"  Watch folder   : {watch}")
    print(f"  Archive folder : {archive}")
    print(f"  Calibre bin    : {calibre_bin}")
    print(f"  Calibre library: {calibre_lib}")
    if server_url:
        print(f"  Server URL     : {server_url}")
        print(f"  Username       : {server_user or '(none)'}")
    else:
        print("  Content Server : not configured")
    print()

    confirm = input("Save this configuration and install dependencies? (y/n)  [y]: ").strip().lower()
    if confirm == "n":
        print("\nSetup cancelled. No changes were made.")
        return

    # Write config
    print()
    try:
        write_config({
            "watch_folder":    watch,
            "archive_folder":  archive,
            "calibre_bin":     calibre_bin,
            "calibre_library": calibre_lib,
            "server_url":      server_url,
            "server_username": server_user,
            "server_password": server_pass,
        })
        print(f"{GREEN}✓  calibre_watcher.py updated.{RESET}")
    except Exception as exc:
        print(f"  Error writing config: {exc}")
        input("Press Enter to exit.")
        return

    # Install requirements
    print("Installing Python dependencies …")
    ok, output = install_requirements()
    if ok:
        print(f"{GREEN}✓  Dependencies installed.{RESET}")
    else:
        print("⚠  Dependency install may have failed. Output:")
        print(output[-600:])

    print()
    print(f"{GREEN}{BOLD}Setup complete!{RESET}")
    print("  →  Run 2_start_watcher.bat to start the watcher now.")
    print("  →  Run 3_install_startup_task.bat (as Administrator) to auto-start at login.")
    input("\nPress Enter to exit.")


# ─── GUI wizard ───────────────────────────────────────────────────

def run_gui() -> None:
    """Multi-page tkinter GUI wizard."""
    try:
        import tkinter as tk
        from tkinter import ttk, filedialog, messagebox
        from tkinter.scrolledtext import ScrolledText
    except ImportError:
        print("tkinter is not available. Falling back to --cli mode.")
        run_cli()
        return

    # ── Wizard window ─────────────────────────────────────────────

    class Wizard(tk.Tk):
        HEADER_BG = "#1b3f6b"
        ACCENT    = "#2874a6"

        def __init__(self):
            super().__init__()
            self.title("Calibre Watcher — Setup")
            self.geometry("610x530")
            self.resizable(False, False)
            try:
                ttk.Style(self).theme_use("vista")
            except Exception:
                pass

            # ── Config variables ──────────────────────────────────
            self.watch_folder    = tk.StringVar()
            self.archive_folder  = tk.StringVar()
            self.calibre_bin     = tk.StringVar(value=find_calibre_bin())
            self.calibre_library = tk.StringVar(value=find_calibre_library())
            self.use_server      = tk.BooleanVar(value=True)
            self.server_url      = tk.StringVar(value=DEFAULT_SERVER_URL)
            self.server_username = tk.StringVar()
            self.server_password = tk.StringVar()

            self._current_idx = 0
            self._build_chrome()

            self._pages = [
                self._page_welcome(),
                self._page_folders(),
                self._page_calibre(),
                self._page_server(),
                self._page_install(),
            ]
            self._show(0)

        # ── Window chrome (header + body area + footer) ───────────

        def _build_chrome(self):
            # Header bar
            hdr = tk.Frame(self, bg=self.HEADER_BG, height=72)
            hdr.pack(fill="x")
            hdr.pack_propagate(False)
            tk.Label(
                hdr, text="Calibre Watcher  —  Setup Wizard",
                bg=self.HEADER_BG, fg="white",
                font=("Segoe UI", 14, "bold"),
            ).pack(side="left", padx=22, pady=(16, 0))
            self._step_lbl = tk.Label(
                hdr, text="", bg=self.HEADER_BG, fg="#85c1e9",
                font=("Segoe UI", 9),
            )
            self._step_lbl.pack(side="left", padx=6, pady=(20, 0))

            ttk.Separator(self, orient="horizontal").pack(fill="x")

            # Scrollable body
            self._body = tk.Frame(self)
            self._body.pack(fill="both", expand=True, padx=24, pady=14)

            # Footer
            ttk.Separator(self, orient="horizontal").pack(fill="x")
            ftr = tk.Frame(self, pady=9)
            ftr.pack(fill="x", padx=24)
            self._btn_back = ttk.Button(ftr, text="← Back",  command=self._back,  width=12)
            self._btn_next = ttk.Button(ftr, text="Next →",  command=self._next,  width=12)
            self._btn_back.pack(side="left")
            self._btn_next.pack(side="right")

        def _show(self, idx: int):
            for p in self._pages:
                p.pack_forget()
            self._pages[idx].pack(fill="both", expand=True)
            self._current_idx = idx
            steps = len(self._pages) - 1
            self._step_lbl.config(
                text="" if idx == 0 else f"Step {idx} of {steps}"
            )
            self._btn_back.config(state="normal" if idx > 0 else "disabled")
            is_last = idx == len(self._pages) - 1
            self._btn_next.config(text="Install  ✓" if is_last else "Next →")
            if is_last:
                self._refresh_review()

        def _back(self):
            if self._current_idx > 0:
                self._show(self._current_idx - 1)

        def _next(self):
            if not self._validate_current():
                return
            if self._current_idx < len(self._pages) - 1:
                self._show(self._current_idx + 1)
            else:
                self._run_install()

        # ── Validation ────────────────────────────────────────────

        def _validate_current(self) -> bool:
            idx = self._current_idx
            if idx == 1:
                if not self.watch_folder.get().strip():
                    messagebox.showwarning("Required", "Please enter a watch folder path.")
                    return False
                if not self.archive_folder.get().strip():
                    messagebox.showwarning("Required", "Please enter an archive folder path.")
                    return False
            if idx == 2:
                exe = os.path.join(self.calibre_bin.get().strip(), "calibredb.exe")
                if not os.path.isfile(exe):
                    return messagebox.askyesno(
                        "calibredb.exe not found",
                        f"calibredb.exe was not found at:\n  {self.calibre_bin.get()}\n\n"
                        "This usually means the Calibre path is wrong.\n\n"
                        "Continue anyway?",
                    )
            return True

        # ── Helper widgets ────────────────────────────────────────

        def _heading(self, parent, text):
            tk.Label(
                parent, text=text,
                font=("Segoe UI", 12, "bold"), anchor="w",
            ).pack(anchor="w", pady=(0, 10))

        def _note(self, parent, text, color="#555555"):
            tk.Label(
                parent, text=text, wraplength=555,
                font=("Segoe UI", 9), fg=color, justify="left", anchor="w",
            ).pack(anchor="w", pady=(4, 0))

        def _labeled_entry(self, parent, label, var, row, browse=False, show=None):
            """Create a label + entry (+ optional Browse button) in a grid parent."""
            tk.Label(parent, text=label, font=("Segoe UI", 9),
                     anchor="w").grid(row=row, column=0, columnspan=2,
                                      sticky="w", pady=(10, 0))
            kw = {"show": show} if show else {}
            ttk.Entry(parent, textvariable=var, width=52, **kw).grid(
                row=row + 1, column=0, sticky="ew", pady=(2, 0))
            if browse:
                def pick(v=var):
                    chosen = filedialog.askdirectory(title="Select folder")
                    if chosen:
                        v.set(chosen.replace("/", "\\"))
                ttk.Button(parent, text="Browse…", command=pick, width=9).grid(
                    row=row + 1, column=1, padx=(6, 0), sticky="w")

        # ── Page builders ─────────────────────────────────────────

        def _page_welcome(self) -> tk.Frame:
            f = tk.Frame(self._body)
            self._heading(f, "Welcome!")
            tk.Label(
                f,
                text=(
                    "This wizard will configure calibre_watcher for your machine.\n\n"
                    "You will be asked for:\n"
                    "   •  The folder to watch for new ebook files\n"
                    "   •  The folder where originals are archived after processing\n"
                    "   •  Your Calibre library and installation paths\n"
                    "   •  Optional: Content Server URL and login credentials\n\n"
                    "Your answers will be written into calibre_watcher.py, and the\n"
                    "required Python dependency (watchdog) will be installed.\n\n"
                    "Click  Next →  to begin."
                ),
                font=("Segoe UI", 10), justify="left", anchor="nw",
                wraplength=560,
            ).pack(anchor="w")
            return f

        def _page_folders(self) -> tk.Frame:
            f = tk.Frame(self._body)
            self._heading(f, "Watch & Archive Folders")
            g = tk.Frame(f)
            g.pack(fill="x")
            g.columnconfigure(0, weight=1)
            self._labeled_entry(g, "Watch folder  —  drop ebook files here",
                                self.watch_folder, 0, browse=True)
            self._labeled_entry(g, "Archive folder  —  originals moved here after processing",
                                self.archive_folder, 2, browse=True)
            self._note(f, "Both folders will be created automatically if they don't exist yet.")
            return f

        def _page_calibre(self) -> tk.Frame:
            f = tk.Frame(self._body)
            self._heading(f, "Calibre Paths")
            g = tk.Frame(f)
            g.pack(fill="x")
            g.columnconfigure(0, weight=1)
            self._labeled_entry(g, "Calibre installation folder  (contains calibredb.exe)",
                                self.calibre_bin, 0, browse=True)

            def auto_detect():
                found = find_calibre_bin()
                self.calibre_bin.set(found)
                if os.path.isfile(os.path.join(found, "calibredb.exe")):
                    messagebox.showinfo("Found", f"Calibre detected at:\n{found}")
                else:
                    messagebox.showwarning("Not found",
                        "Could not auto-detect Calibre.\n"
                        "Please enter the path manually.")

            ttk.Button(g, text="Auto-detect", command=auto_detect, width=12).grid(
                row=1, column=1, padx=(6, 0), sticky="w")

            self._labeled_entry(
                g,
                "Calibre library folder\n"
                "(find it in Calibre: Preferences → Miscellaneous → Open Calibre library folder)",
                self.calibre_library, 2, browse=True,
            )
            return f

        def _page_server(self) -> tk.Frame:
            f = tk.Frame(self._body)
            self._heading(f, "Content Server  (optional)")

            ttk.Checkbutton(
                f, text="I use Calibre's Content Server",
                variable=self.use_server,
                command=self._toggle_server_fields,
            ).pack(anchor="w")

            # Scrollable instructions box
            info = ScrolledText(f, height=7, wrap="word",
                                font=("Consolas", 8), bg="#f0f3f4",
                                relief="flat", state="normal")
            info.insert("1.0", CONTENT_SERVER_HELP)
            info.config(state="disabled")
            info.pack(fill="x", pady=(8, 6))

            # Credentials fields (shown/hidden based on checkbox)
            self._server_fields = tk.Frame(f)
            self._server_fields.pack(fill="x")
            self._server_fields.columnconfigure(0, weight=1)
            self._labeled_entry(self._server_fields, "Server URL",
                                self.server_url, 0)
            self._labeled_entry(self._server_fields, "Username  (leave blank if no login required)",
                                self.server_username, 2)
            self._labeled_entry(self._server_fields, "Password  (leave blank if no login required)",
                                self.server_password, 4, show="●")

            self._toggle_server_fields()  # set initial state
            return f

        def _toggle_server_fields(self):
            state = "normal" if self.use_server.get() else "disabled"
            for child in self._server_fields.winfo_children():
                try:
                    child.config(state=state)
                except Exception:
                    pass

        def _page_install(self) -> tk.Frame:
            f = tk.Frame(self._body)
            self._heading(f, "Review & Install")

            self._review_box = tk.Text(
                f, height=9, font=("Consolas", 9),
                bg="#f0f3f4", relief="flat", state="disabled",
            )
            self._review_box.pack(fill="x")

            self._note(f, (
                "\nClicking Install will:\n"
                "   1.  Write your settings into calibre_watcher.py\n"
                "   2.  Install the watchdog Python dependency\n\n"
                "After setup:\n"
                "   →  Run 2_start_watcher.bat to start the watcher now\n"
                "   →  Run 3_install_startup_task.bat (as Administrator) to auto-start at login"
            ), color="#333333")

            self._status_var = tk.StringVar()
            tk.Label(f, textvariable=self._status_var,
                     font=("Segoe UI", 9, "bold"), fg="#1a7a1a",
                     anchor="w").pack(anchor="w", pady=(10, 0))
            return f

        def _refresh_review(self):
            lines = [
                f"  Watch folder   : {self.watch_folder.get() or '(not set)'}",
                f"  Archive folder : {self.archive_folder.get() or '(not set)'}",
                f"  Calibre bin    : {self.calibre_bin.get()}",
                f"  Calibre library: {self.calibre_library.get()}",
            ]
            if self.use_server.get():
                lines += [
                    f"  Server URL     : {self.server_url.get()}",
                    f"  Username       : {self.server_username.get() or '(none)'}",
                    f"  Password       : {'●●●●●●' if self.server_password.get() else '(none)'}",
                ]
            else:
                lines.append("  Content Server : not configured")

            self._review_box.config(state="normal")
            self._review_box.delete("1.0", "end")
            self._review_box.insert("1.0", "\n".join(lines))
            self._review_box.config(state="disabled")

        # ── Installation ──────────────────────────────────────────

        def _run_install(self):
            config = {
                "watch_folder":    self.watch_folder.get().strip(),
                "archive_folder":  self.archive_folder.get().strip(),
                "calibre_bin":     self.calibre_bin.get().strip(),
                "calibre_library": self.calibre_library.get().strip(),
                "server_url":      self.server_url.get().strip()      if self.use_server.get() else "",
                "server_username": self.server_username.get().strip() if self.use_server.get() else "",
                "server_password": self.server_password.get().strip() if self.use_server.get() else "",
            }

            # Disable buttons during install
            self._btn_back.config(state="disabled")
            self._btn_next.config(state="disabled")

            self._status_var.set("Writing configuration…")
            self.update_idletasks()

            try:
                write_config(config)
            except Exception as exc:
                self._btn_back.config(state="normal")
                self._btn_next.config(state="normal")
                messagebox.showerror("Error", f"Could not write config:\n\n{exc}")
                self._status_var.set("")
                return

            self._status_var.set("Installing Python dependencies…")
            self.update_idletasks()

            ok, output = install_requirements()

            if ok:
                self._status_var.set("✓  Setup complete!")
                self._btn_next.config(text="Close", state="normal",
                                      command=self.destroy)
                messagebox.showinfo(
                    "Setup complete!",
                    "Everything is configured.\n\n"
                    "Next steps:\n"
                    "  • Run  2_start_watcher.bat  to start the watcher now\n"
                    "  • Run  3_install_startup_task.bat  (as Administrator)\n"
                    "    to have it start automatically at every login",
                )
            else:
                self._status_var.set("⚠  Config saved, but dependency install may have failed.")
                self._btn_next.config(text="Close", state="normal",
                                      command=self.destroy)
                messagebox.showwarning(
                    "Partial success",
                    "calibre_watcher.py was updated, but the dependency install\n"
                    "may have failed. Try running  1_install_requirements.bat  manually.\n\n"
                    f"pip output:\n{output[-400:]}",
                )

    Wizard().mainloop()


# ─── Entry point ──────────────────────────────────────────────────

def main():
    if "--cli" in sys.argv:
        run_cli()
    else:
        run_gui()


if __name__ == "__main__":
    main()
