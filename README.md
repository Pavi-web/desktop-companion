# MayaKannan — Desktop Companion (Phase 1)

A local-first, offline-capable Windows desktop companion built for **Pavithra (Pavi)** using Python and PySide6.

Phase 1 delivers the core foundation:
- Clean, modular Python package layout (`src/mayakannan/`)
- Local SQLite persistence with SQLAlchemy 2.0 and Alembic migrations (with idempotent upgrades and strict input validation)
- Background-removed MayaKannan desktop sprite in a frameless, transparent, draggable, HiDPI-aware window
- System tray icon with **Open**, **Hide**, **Settings**, and **Exit** options
- Pastel-themed dashboard (lavender, pink, cream, muted blue) with personalized greeting for Pavi
- Persistent settings & live schedule customization (with invalid-timezone protection)
- Timezone-aware activation schedule (`Asia/Kolkata`: Mon–Fri after 18:00, Sat–Sun after 09:00)
- Once-per-day automatic welcome tracking across restarts, sleep/wake, and Wi-Fi reconnections
- Offline activation fallback (no paid services or API keys required)
- Duplicate-instance prevention via per-user Qt local IPC (`QLocalServer` / `QLocalSocket`)
- Automatic Windows session startup via Task Scheduler (`schtasks`)

## Project Structure

```text
desktop-companion/
├── alembic/                 # Database migration scripts
├── assets/
│   ├── raw/                 # Original uploaded reference image
│   ├── character/           # Background-removed RGBA sprite
│   └── icons/               # Tray PNG, Windows ICO, and custom UI icons
├── docs/
│   ├── ARCHITECTURE.md      # Architecture overview
│   └── PROGRESS.md          # Phase-by-phase progress & audit log
├── scripts/                 # Asset generation scripts (cutout + icons)
├── src/mayakannan/
│   ├── core/                # Clock, scheduler, connectivity, power, startup, IPC
│   ├── db/                  # SQLAlchemy models, session, Alembic runner, repository
│   └── ui/                  # Pastel theme, character window, tray, dashboard, settings
└── tests/                   # pytest + pytest-qt unit, IPC, and E2E test suite
```

## Installation (Windows)

### Prerequisites
- Windows 10 or 11
- Python 3.11+ (tested with Python 3.13.2)
- Git

### Setup
```powershell
git clone <your-repo-url> desktop-companion
cd desktop-companion

python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

### Run MayaKannan
```powershell
# Normal interactive launch (opens dashboard and desktop character)
.\.venv\Scripts\python.exe -m mayakannan

# Background autostart mode (stays silently in tray before scheduled time)
.\.venv\Scripts\pythonw.exe -m mayakannan --autostart
```

### Run Tests
```powershell
.\.venv\Scripts\python.exe -m pytest
```
Current audit status: **28 passed, 0 failed, 0 warnings**.

### Enable / Disable Windows Auto-Startup
Auto-startup is enabled by default in **Settings**. When toggled, MayaKannan creates or removes the per-user Windows Task Scheduler entry `MayaKannanCompanion` configured with:
- Logon trigger (`PT10S` delay so the desktop shell and Wi-Fi initialize first)
- `pythonw.exe -m mayakannan --autostart` (no console window)
- `RunLevel=LeastPrivilege` and `LogonType=InteractiveToken` (no admin rights, no stored credentials)
- Battery-safe settings (`DisallowStartIfOnBatteries=false`, `StopIfGoingOnBatteries=false`)

## Privacy & Security
- **100% local data**: Settings, activation state, and logs stay strictly under `%LOCALAPPDATA%\MayaKannan\` (override with `MAYAKANNAN_DATA_DIR`).
- **Minimal network check**: Connectivity detection performs only a lightweight TCP handshake to `1.1.1.1:53` or `8.8.8.8:53` after Windows `InternetGetConnectedState` — zero HTTP payloads, telemetry, analytics, or paid APIs.
- **User-scoped IPC**: The single-instance named pipe uses `QLocalServer.SocketOption.UserAccessOption`, restricting access to your Windows user account.
- **Safe persistence & XML**: Parameterized SQLAlchemy queries with input validation before saving; Task Scheduler XML escapes all values with `xml.sax.saxutils.escape`.
- **Bounded logs**: Rotating log file capped at `1 MB × 3 backups`.

## Data & Logs Location
```text
%LOCALAPPDATA%\MayaKannan\mayakannan.db
%LOCALAPPDATA%\MayaKannan\logs\mayakannan.log
```

## Regenerating Character Assets
```powershell
# Requires opencv-python, numpy, and Pillow
python scripts\remove_background.py
python scripts\generate_icons.py
```

## Known Limitations (Phase 1)
- **Original image edge cropping**: The uploaded reference JPG touches the left and right frame edges on the ponytail/wings, so the cutout inherits those flat crop borders.
- **Background removal edge slivers**: A couple of tiny tan/orange pixels remain right along the wing feather edge and behind the left boot outline where the JPEG backdrop blends into the ink line.
- **Windows-only OS hooks**: Task Scheduler registration (`schtasks`) and `WM_POWERBROADCAST` wake detection are Windows-specific; non-Windows systems fall back to monotonic sleep-gap detection and skip Task Scheduler calls cleanly.
- **Connectivity check**: Restrictive corporate firewalls blocking outbound TCP port 53 may trigger offline fallback instead of online detection.
- **No Phase 2+ features**: Vision board items, goals, habits, reminders, mood tracking, animations, and cloud sync are intentionally excluded from Phase 1.

## Manual Verification Checklist (Windows)
See [docs/PROGRESS.md](docs/PROGRESS.md) for the step-by-step manual testing guide for Task Scheduler logon, physical sleep/wake, Wi-Fi reconnect, tray behavior, and duplicate-instance launches.
