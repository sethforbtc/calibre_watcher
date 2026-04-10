# calibre_watcher

A lightweight Python background service for Windows that monitors a folder for new ebook files, automatically adds them to your [Calibre](https://calibre-ebook.com/) library, converts them to EPUB if needed, and moves the originals to an archive folder.

## Features

- Watches a folder continuously for new ebook files
- Adds books to Calibre automatically using `calibredb`
- Converts non-EPUB formats to EPUB using `ebook-convert` and attaches the result to the same library entry
- Moves original files to an archive folder after processing
- Works whether Calibre is **closed** (direct library access), **open with Content Server running** (routes through the server), or **open without Content Server** (queues and retries automatically every 60 seconds)
- Runs as a Windows startup task so it's always available in the background
- Logs all activity to `calibre_watcher.log`

---

## Quick start

### Option A — Use the setup wizard (recommended)

**If you downloaded a release `.exe`:**
Double-click `CalibreWatcher_Setup.exe` and follow the on-screen steps. Python is not required to run the wizard itself, but you will need Python installed to run the watcher afterward.

**If you cloned the repository:**
1. Install [Python 3.10+](https://www.python.org/downloads/) — check **"Add Python to PATH"** during installation
2. Double-click **`0_run_setup.bat`**

The wizard will ask for your folder paths and Calibre settings, write them into `calibre_watcher.py`, and install the required Python dependency automatically. A terminal (CLI) mode is also available:

```
python setup_wizard.py --cli
```

### Option B — Manual configuration

Open `calibre_watcher.py` in any text editor and update the paths near the top:

```python
WATCH_FOLDER    = r"C:\Users\YourName\Documents\calibre_incoming"
ARCHIVE_FOLDER  = r"C:\Users\YourName\Documents\calibre_processed"
CALIBRE_BIN     = r"C:\Program Files\Calibre2"
CALIBRE_LIBRARY = r"C:\Users\YourName\Calibre Library"
```

Then run **`1_install_requirements.bat`** to install dependencies.

---

## Requirements

- Windows 10 or later
- [Python 3.10+](https://www.python.org/downloads/) with "Add Python to PATH" checked
- [Calibre](https://calibre-ebook.com/download_windows) installed (default path: `C:\Program Files\Calibre2`)

---

## Running the watcher

| File | Purpose |
|---|---|
| `0_run_setup.bat` | First-time setup wizard |
| `1_install_requirements.bat` | Install Python dependency (watchdog) |
| `2_start_watcher.bat` | Start the watcher manually in a console window |
| `3_install_startup_task.bat` | Register as a Windows startup task *(run as Administrator)* |
| `4_uninstall_startup_task.bat` | Remove the startup task *(run as Administrator)* |

---

## Content Server setup (optional)

The Calibre Content Server lets calibre_watcher add books even while Calibre is open. Without it, the watcher will queue files and retry automatically.

To enable the Content Server in Calibre:
1. **Preferences** (toolbar) → **Sharing** → **Sharing over the net**
2. Check **"Run server automatically when Calibre starts"**
3. *(Optional)* Check **"Require username and password"** → **Manage user accounts** → add a user account
4. Click **Apply**, then **Start Server**

Default URL: `http://localhost:8080`. Set your credentials in the wizard or directly in `calibre_watcher.py`:

```python
CALIBRE_SERVER_URL      = "http://localhost:8080"
CALIBRE_SERVER_USERNAME = "your_username"
CALIBRE_SERVER_PASSWORD = "your_password"
```

---

## How it works

```
calibre_incoming/              ← drop ebook files here
        │
        ▼
  [wait for file to finish writing]
        │
        ▼
  calibredb add                ← adds book to Calibre library
        │
        ▼
  ebook-convert → .epub        ← converts if not already EPUB
  calibredb add_format         ← attaches EPUB to the library entry
        │
        ▼
calibre_processed/             ← original file moved here
```

Activity is logged to `calibre_watcher.log` in the same folder as the script.

---

## Supported formats

`.epub` `.mobi` `.azw` `.azw3` `.azw4` `.pdf` `.lit` `.lrf` `.rtf` `.txt` `.html` `.htm` `.docx` `.odt` `.cbz` `.cbr` `.fb2` `.djvu` `.pdb` `.prc` `.snb` `.rb` `.imp`

Any format Calibre can convert will also produce an EPUB. Formats it cannot convert will still be added to the library in their original format.

---

## Building a release `.exe` (for maintainers)

To produce a standalone `CalibreWatcher_Setup.exe` that users can run without installing Python:

1. Run **`build_release.bat`** — this installs PyInstaller and compiles the wizard
2. The output appears at `dist\CalibreWatcher_Setup.exe`
3. On GitHub: go to **Releases → Draft a new release**, set a version tag (e.g. `v1.0.0`), and attach the `.exe` as a release asset

> **Note:** The setup wizard `.exe` is standalone. However, `calibre_watcher.py` itself still requires Python to run. Users need Python installed to use the watcher after setup.

---

## License

MIT
