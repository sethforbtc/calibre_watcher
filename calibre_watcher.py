#!/usr/bin/env python3
"""
calibre_watcher.py
==================
Monitors a folder for new ebook files, adds them to your Calibre library,
converts them to EPUB (if not already), then moves the originals to an
archive folder.

Dependencies:
    pip install watchdog

Usage:
    python calibre_watcher.py

Stop with Ctrl+C, or close the console window.
"""

import os
import sys
import time
import shutil
import subprocess
import logging
import tempfile
import threading
from pathlib import Path
from typing import Optional


# ─── Custom exceptions ────────────────────────────────────────────

class CalibreLibraryLocked(Exception):
    """Calibre is open without a Content Server; library is exclusively locked."""

class CalibreAuthRequired(Exception):
    """Content Server returned 403/401; set credentials in the config section."""

try:
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler
except ImportError:
    print("ERROR: 'watchdog' is not installed.")
    print("Run install_requirements.bat (or: pip install watchdog)")
    sys.exit(1)


# ╔══════════════════════════════════════════════════════════════════╗
# ║                        CONFIGURATION                            ║
# ╚══════════════════════════════════════════════════════════════════╝

# Folder to watch for incoming ebook files
WATCH_FOLDER = r"C:\Users\YourName\Documents\calibre_incoming"

# Folder where processed originals are moved
ARCHIVE_FOLDER = r"C:\Users\YourName\Documents\calibre_processed"

# Path to your Calibre installation (this is the default install location)
CALIBRE_BIN = r"C:\Program Files\Calibre2"

# Full path to your Calibre library folder.
# Found in Calibre: Preferences → Miscellaneous → Open Calibre library folder
CALIBRE_LIBRARY = r"C:\Users\YourName\Calibre Library"

# If Calibre is running as a Content Server, calibredb cannot access the library
# files directly. Set this to your Content Server URL and calibredb will route
# all commands through the running server instead.
# Default Calibre Content Server port is 8080.
# Leave as empty string "" to use direct file access (only works when Calibre is closed).
CALIBRE_SERVER_URL      = "http://localhost:8080"
CALIBRE_SERVER_USERNAME = ""   # Set if your Content Server requires a login
CALIBRE_SERVER_PASSWORD = ""   # Set if your Content Server requires a login

# When Calibre is open but the Content Server is not running, the library
# is locked. Files will be retried every RETRY_INTERVAL_SECS seconds,
# up to MAX_RETRY_ATTEMPTS times, before being abandoned.
RETRY_INTERVAL_SECS = 60    # seconds between retry attempts
MAX_RETRY_ATTEMPTS  = 60    # give up after this many attempts (~1 hour)

# Log file location (same folder as this script by default)
LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "calibre_watcher.log")

# How long to wait between file-size checks (seconds).
# Increase if you have slow/large transfers (e.g. over a network or sync folder).
FILE_STABLE_WAIT_SECS = 3

# How many consecutive same-size checks before we consider the file "done writing"
FILE_STABLE_CHECKS = 3

# File extensions to process (all others are silently ignored)
SUPPORTED_EXTENSIONS = {
    ".epub", ".mobi", ".azw", ".azw3", ".azw4",
    ".pdf", ".lit", ".lrf", ".rtf", ".txt",
    ".html", ".htm", ".docx", ".odt",
    ".cbz", ".cbr", ".fb2", ".djvu", ".pdb",
    ".prc", ".snb", ".rb", ".imp",
}

# ══════════════════════════════════════════════════════════════════


CALIBREDB     = os.path.join(CALIBRE_BIN, "calibredb.exe")
EBOOK_CONVERT = os.path.join(CALIBRE_BIN, "ebook-convert.exe")

# Serialize Calibre operations — calibredb can misbehave when run concurrently
_calibre_lock = threading.Lock()

# Retry queue: list of (path, attempt_number) for files that hit a locked library
_retry_list: list = []   # list of (Path, int)
_retry_lock = threading.Lock()


def _enqueue_retry(path: Path, attempt: int) -> None:
    with _retry_lock:
        _retry_list.append((path, attempt))


def _retry_worker() -> None:
    """
    Background thread: wakes every RETRY_INTERVAL_SECS and re-runs
    process_file() for any book that previously failed due to a locked library.
    """
    while True:
        time.sleep(RETRY_INTERVAL_SECS)
        with _retry_lock:
            pending = list(_retry_list)
            _retry_list.clear()
        for path, attempt in pending:
            if not path.exists():
                log.warning(f"[Retry] File no longer in watch folder, dropping: {path.name}")
                continue
            # Run sequentially to avoid hammering Calibre
            process_file(path, attempt=attempt)


# ─── Logging ──────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
log = logging.getLogger(__name__)


# ─── Helpers ──────────────────────────────────────────────────────

def _run_calibredb(*args) -> tuple[int, str, str]:
    """
    Run a calibredb command. Returns (returncode, stdout, stderr).

    Strategy:
      1. If CALIBRE_SERVER_URL is set, try connecting to the Content Server first.
      2. If the server is unreachable (Calibre is closed), automatically fall back
         to direct library file access using CALIBRE_LIBRARY.
    """
    def _build_cmd(library_target: str, is_url: bool) -> list:
        cmd = [CALIBREDB, "--with-library", library_target]
        if is_url:
            if CALIBRE_SERVER_USERNAME:
                cmd += ["--username", CALIBRE_SERVER_USERNAME]
            if CALIBRE_SERVER_PASSWORD:
                cmd += ["--password", CALIBRE_SERVER_PASSWORD]
        cmd += list(args)
        return cmd

    if CALIBRE_SERVER_URL:
        # First attempt: Content Server
        result = subprocess.run(
            _build_cmd(CALIBRE_SERVER_URL, is_url=True),
            capture_output=True, text=True, timeout=120,
        )
        # Connection refused means Calibre isn't running — fall back silently
        if result.returncode != 0 and (
            "ConnectionRefusedError" in result.stderr
            or "urlopen error" in result.stderr
            or "No connection could be made" in result.stderr
        ):
            log.info("  [Calibre] Content Server unreachable — falling back to direct library access.")
            result = subprocess.run(
                _build_cmd(CALIBRE_LIBRARY, is_url=False),
                capture_output=True, text=True, timeout=120,
            )
        return result.returncode, result.stdout.strip(), result.stderr.strip()

    # No server configured — direct file access only
    cmd = [CALIBREDB]
    if CALIBRE_LIBRARY:
        cmd += ["--with-library", CALIBRE_LIBRARY]
    cmd += list(args)
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    return result.returncode, result.stdout.strip(), result.stderr.strip()


def _validate_setup() -> bool:
    """Check that Calibre executables exist before starting."""
    ok = True
    for exe in (CALIBREDB, EBOOK_CONVERT):
        if not os.path.isfile(exe):
            log.error(f"Cannot find Calibre executable: {exe}")
            log.error("Check CALIBRE_BIN in this script and re-run.")
            ok = False
    return ok


def wait_for_stable_file(path: Path) -> bool:
    """
    Block until the file stops growing (i.e. is fully written/copied).
    Returns False if the file disappears before it stabilises.
    """
    stable_count = 0
    prev_size = -1
    while stable_count < FILE_STABLE_CHECKS:
        if not path.exists():
            return False
        try:
            size = path.stat().st_size
        except OSError:
            return False
        if size == prev_size and size > 0:
            stable_count += 1
        else:
            stable_count = 0
            prev_size = size
        time.sleep(FILE_STABLE_WAIT_SECS)
    return True


def _query_latest_book_id() -> Optional[int]:
    """
    Ask Calibre for the ID of the most recently added book.
    Used as a fallback when 'calibredb add' succeeds but prints the file
    path instead of 'Added book ids: X' (seen in some Calibre versions).
    """
    with _calibre_lock:
        rc, out, _ = _run_calibredb(
            "list",
            "--fields=id",
            "--sort-by=timestamp",
            "--ascending=false",
            "--limit=1",
        )
    if rc != 0:
        return None
    # Output has a header line ("id") followed by the value
    for line in out.splitlines():
        line = line.strip()
        if line.isdigit():
            return int(line)
    return None


def add_to_calibre(path: Path) -> Optional[int]:
    """
    Add a book file to Calibre.
    Returns the new book ID on success, or None on failure.
    """
    log.info(f"  [Calibre] Adding: {path.name}")
    with _calibre_lock:
        rc, out, err = _run_calibredb("add", str(path))

    if rc != 0:
        combined = (err + out).lower()
        if "another calibre program" in combined:
            raise CalibreLibraryLocked(err or out)
        if "forbidden" in combined or "401" in combined or "403" in combined or "unauthorized" in combined:
            raise CalibreAuthRequired(err or out)
        log.error(f"  [Calibre] calibredb add failed (rc={rc}): {err or out}")
        return None

    # Output is typically: "Added book ids: 42"
    for line in out.splitlines():
        if "Added book ids:" in line:
            try:
                raw_id = line.split(":")[-1].strip().split(",")[0].strip()
                book_id = int(raw_id)
                log.info(f"  [Calibre] Book added — ID {book_id}")
                return book_id
            except ValueError:
                pass

    # Duplicate detection: calibredb may print a different message
    if "already exist" in out.lower() or "duplicate" in out.lower():
        log.warning(f"  [Calibre] Book may already be in library: {path.name}")
        log.warning(f"            calibredb output: {out}")
        return None

    # Some Calibre versions (especially with direct library access) print only
    # the file path on success rather than "Added book ids: X".
    # The add succeeded (rc=0), so query the library for the newest entry.
    log.info("  [Calibre] Non-standard output — querying library for most recent book ID …")
    book_id = _query_latest_book_id()
    if book_id is not None:
        log.info(f"  [Calibre] Book added — ID {book_id} (resolved via library query)")
        return book_id

    log.warning(f"  [Calibre] Could not determine book ID. Raw output: {out!r}")
    return None


def convert_to_epub(path: Path, book_id: int) -> bool:
    """
    Convert *path* to EPUB using ebook-convert, then attach the EPUB
    as an additional format to the existing Calibre library entry.
    Returns True on success.
    """
    # Write EPUB to a temp file so we don't clutter the watch folder
    tmp_fd, tmp_path_str = tempfile.mkstemp(suffix=".epub")
    os.close(tmp_fd)
    tmp_epub = Path(tmp_path_str)

    try:
        log.info(f"  [Convert] {path.suffix.upper()} → EPUB …")
        result = subprocess.run(
            [EBOOK_CONVERT, str(path), str(tmp_epub)],
            capture_output=True, text=True, timeout=300,
        )
        if result.returncode != 0:
            # Show last 500 chars of stderr for useful diagnostics
            snippet = (result.stderr or result.stdout)[-500:]
            log.error(f"  [Convert] ebook-convert failed:\n{snippet}")
            return False

        log.info(f"  [Convert] Conversion complete. Attaching EPUB to book {book_id} …")
        with _calibre_lock:
            rc, out, err = _run_calibredb("add_format", str(book_id), str(tmp_epub))

        if rc != 0:
            log.error(f"  [Calibre] add_format failed (rc={rc}): {err or out}")
            return False

        log.info(f"  [Calibre] EPUB format attached to book {book_id}.")
        return True

    finally:
        if tmp_epub.exists():
            try:
                tmp_epub.unlink()
            except OSError:
                pass


def archive_file(path: Path) -> None:
    """Move the original file to ARCHIVE_FOLDER, avoiding name collisions."""
    dest_dir = Path(ARCHIVE_FOLDER)
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / path.name

    if dest.exists():
        stem, suffix = path.stem, path.suffix
        counter = 1
        while dest.exists():
            dest = dest_dir / f"{stem}_{counter}{suffix}"
            counter += 1

    shutil.move(str(path), str(dest))
    log.info(f"  [Archive] Moved original → {dest.name}")


# ─── Core pipeline ────────────────────────────────────────────────

def process_file(path: Path, attempt: int = 1) -> None:
    """Full pipeline for one file: stabilise → add → convert → archive."""
    sep = "─" * 55
    log.info(sep)
    if attempt == 1:
        log.info(f"New file detected: {path.name}")
        # Wait for the file to finish writing (skip on retries — it's already stable)
        log.info("  Waiting for file to finish writing …")
        if not wait_for_stable_file(path):
            log.warning(f"  File vanished before processing: {path.name}")
            return
    else:
        log.info(f"Retrying (attempt {attempt}/{MAX_RETRY_ATTEMPTS}): {path.name}")

    # Add to Calibre library
    try:
        book_id = add_to_calibre(path)
    except CalibreLibraryLocked:
        remaining = MAX_RETRY_ATTEMPTS - attempt
        if remaining > 0:
            log.warning(
                f"  [Calibre] Library is locked — Calibre is open without a Content Server.\n"
                f"            Will retry in {RETRY_INTERVAL_SECS}s "
                f"({remaining} attempt(s) remaining)."
            )
            _enqueue_retry(path, attempt + 1)
        else:
            log.error(
                f"  [Calibre] Gave up after {MAX_RETRY_ATTEMPTS} retries: {path.name}\n"
                f"            The file is still in the watch folder — restart the watcher to try again."
            )
        return
    except CalibreAuthRequired as e:
        if CALIBRE_SERVER_USERNAME and CALIBRE_SERVER_PASSWORD:
            log.error(
                f"  [Calibre] Content Server rejected credentials for user '{CALIBRE_SERVER_USERNAME}' (403/401).\n"
                f"            The username and password are set in the script, but Calibre's server\n"
                f"            doesn't have this account registered.\n"
                f"            Fix: In Calibre → Preferences → Sharing over the net →\n"
                f"                 'Require username and password' → add the user '{CALIBRE_SERVER_USERNAME}'.\n"
                f"            Details: {e}"
            )
        else:
            log.error(
                f"  [Calibre] Content Server requires authentication (403/401).\n"
                f"            Open calibre_watcher.py and fill in:\n"
                f"              CALIBRE_SERVER_USERNAME = \"your_username\"\n"
                f"              CALIBRE_SERVER_PASSWORD = \"your_password\"\n"
                f"            Then restart the watcher.\n"
                f"            Details: {e}"
            )
        return

    if book_id is None:
        log.error(f"  Could not add {path.name} to Calibre. Skipping.")
        return

    # Convert to EPUB if needed
    if path.suffix.lower() == ".epub":
        log.info("  File is already EPUB — no conversion needed.")
    else:
        ok = convert_to_epub(path, book_id)
        if not ok:
            log.warning(
                "  Conversion failed, but the original format was still added to Calibre."
            )

    # Archive the original
    archive_file(path)
    log.info(f"Done: {path.name}")
    log.info(sep)


# ─── Watchdog handler ─────────────────────────────────────────────

class BookHandler(FileSystemEventHandler):
    """Fires process_file() for any supported file that lands in WATCH_FOLDER."""

    def _handle(self, src_path: str) -> None:
        path = Path(src_path)
        if path.suffix.lower() in SUPPORTED_EXTENSIONS:
            # Run in a background thread so the observer loop stays responsive
            t = threading.Thread(target=process_file, args=(path,), daemon=True)
            t.start()

    def on_created(self, event):
        if not event.is_directory:
            self._handle(event.src_path)

    def on_moved(self, event):
        """Catches files dragged/renamed into the watch folder."""
        if not event.is_directory:
            self._handle(event.dest_path)


# ─── Startup scan ─────────────────────────────────────────────────

def process_existing() -> None:
    """Process any ebook files already sitting in WATCH_FOLDER at startup."""
    watch = Path(WATCH_FOLDER)
    existing = sorted(
        f for f in watch.iterdir()
        if f.is_file() and f.suffix.lower() in SUPPORTED_EXTENSIONS
    )
    if existing:
        log.info(f"Found {len(existing)} existing file(s) to process on startup …")
        for f in existing:
            process_file(f)
    else:
        log.info("Watch folder is empty — waiting for new files.")


# ─── Entry point ──────────────────────────────────────────────────

def main() -> None:
    banner = "=" * 55
    log.info(banner)
    log.info("  Calibre Auto-Add Watcher")
    log.info(banner)
    log.info(f"  Watch folder  : {WATCH_FOLDER}")
    log.info(f"  Archive folder: {ARCHIVE_FOLDER}")
    log.info(f"  Calibre bin   : {CALIBRE_BIN}")
    log.info(f"  Library       : {CALIBRE_LIBRARY or '(Calibre default)'}")
    if CALIBRE_SERVER_URL:
        log.info(f"  Server mode   : {CALIBRE_SERVER_URL} (Content Server)")
    else:
        log.info(f"  Server mode   : direct file access")
    log.info(f"  Log file      : {LOG_FILE}")
    log.info(banner)

    if not _validate_setup():
        sys.exit(1)

    # Ensure folders exist
    Path(WATCH_FOLDER).mkdir(parents=True, exist_ok=True)
    Path(ARCHIVE_FOLDER).mkdir(parents=True, exist_ok=True)

    # Start retry worker
    t = threading.Thread(target=_retry_worker, daemon=True, name="RetryWorker")
    t.start()

    # Process anything already there
    process_existing()

    # Start watching
    observer = Observer()
    observer.schedule(BookHandler(), str(WATCH_FOLDER), recursive=False)
    observer.start()
    log.info("Watching for new files … (press Ctrl+C to stop)")

    try:
        while True:
            time.sleep(1)
            if not observer.is_alive():
                log.error("Observer thread died unexpectedly — restarting …")
                observer = Observer()
                observer.schedule(BookHandler(), str(WATCH_FOLDER), recursive=False)
                observer.start()
    except KeyboardInterrupt:
        log.info("Shutdown requested.")
    finally:
        observer.stop()
        observer.join()
        log.info("Watcher stopped.")


if __name__ == "__main__":
    main()
