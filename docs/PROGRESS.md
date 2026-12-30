# MayaKannan — Development Progress

## Current Status
**Phase 1 — Foundation: Audited & Verified (Awaiting Approval for Phase 2)**

Last updated: 2026-12-30  
Branch: `main`  
Automated test status: **28 passed, 0 failed, 0 warnings** (`pytest` + `pytest-qt`)

---

## Phase 1 Checklist

| Requirement | Status | Notes |
| :--- | :---: | :--- |
| Clean modular project structure | Done | `src/mayakannan/{db,core,ui}`, `alembic/`, `assets/`, `scripts/`, `tests/` |
| Local SQLite + SQLAlchemy + Alembic | Done | Idempotent migrations (`upgrade` / `downgrade` / `upgrade` verified) |
| Transparent, frameless desktop character | Done | `WA_TranslucentBackground`, `FramelessWindowHint`, HiDPI-aware scaling |
| Background removal from reference image | Done | Offline GrabCut sprite (`assets/character/mayakannan.png`, 297×397 RGBA) |
| Drag and reposition with persistence | Done | Coordinates clamped to screen bounds and persisted in SQLite |
| System tray (Open, Hide, Settings, Exit) | Done | Silent pre-schedule mode, minimize-to-tray button and window close |
| Basic dashboard with greeting for Pavi | Done | Time-aware greeting, schedule, timezone, connectivity pill, Activate Now |
| Automatic startup (Windows Task Scheduler) | Done | Per-user `MayaKannanCompanion` task via `schtasks` + `pythonw.exe` |
| Duplicate-instance prevention | Done | Two-process Windows named-pipe IPC verified; silent duplicate `--autostart` |
| Persistent & customizable settings | Done | Profile, weekday/weekend times, timezone validation, offline fallback, scale |
| Activation schedule (Asia/Kolkata) | Done | Mon–Fri ≥ 18:00, Sat–Sun ≥ 09:00, once-per-day welcome tracking |
| Sleep/wake, restart, reconnect, offline fallback | Done | `WM_POWERBROADCAST` + monotonic gap + background connectivity monitor |
| Modern pastel theme | Done | Lavender, blush pink, warm cream, muted blue + custom icons |
| Offline-first / zero paid services | Done | No API keys, cloud sync, or telemetry |

---

## Phase 1 Audit Fixes Applied (2026-12-30)

1. **Minimize to Tray button fix**: `DashboardWindow._on_minimize_to_tray_clicked()` now hides the window before emitting `hide_to_tray_requested` (previously only refreshed the dashboard without hiding).
2. **Duplicate `--autostart` silence**: `run()` passes `notify_existing=not is_autostart` to `SingleInstanceGuard.acquire()` so duplicate background launches never prematurely pop the dashboard.
3. **Startup DB error dialog**: Wrapped Alembic migration/DB setup in `try/except` with logging, guard release, and a user-facing `QMessageBox.critical` dialog (crucial under `pythonw.exe`).
4. **Input validation**: Added strict validation for `HH:MM` format, IANA timezone names, `offline_fallback_delay_seconds` (0–300), and `character_scale` (0.5–2.0) in both `Repository.update_settings()` and `SettingsDialog._on_save()`.
5. **Immutable log snapshots**: `Repository.list_activation_logs()` now returns `ActivationLogEntry` dataclasses instead of detached ORM instances.
6. **Connectivity shutdown safety**: Added `_stopped` flag in `ConnectivityMonitor` to prevent stale worker emissions after shutdown.
7. **Hidden-tray CPU/I/O optimization**: `_ui_refresh_timer` skips DB queries while the dashboard window is hidden (`_refresh_dashboard_if_visible`).
8. **HiDPI sharpness**: `CharacterWindow._rebuild_pixmap()` scales by `devicePixelRatioF()`.
9. **SettingsDialog UX polish**:
   - Escaped `"Desktop Companion && Startup"` so Qt renders the ampersand properly.
   - Disabled the offline fallback delay spinbox when offline fallback is unchecked.
   - Added crisp custom icons (`check_white.png`, `chevron_up.png`, `chevron_down.png`) so checkboxes, spinboxes, time pickers, and dropdowns match the pastel theme cleanly.

---

## Performance Baseline (Measured)
- Cold DB migration + SQLite init: `~427 ms`
- Controller + UI + sprite creation: `~80 ms`
- Total cold startup before event loop: `~507 ms`
- Traced Python memory footprint: `~1.88 MB`

---

## Next Phase
Not started — awaiting explicit approval from Pavi before planning or implementing Phase 2 features.
