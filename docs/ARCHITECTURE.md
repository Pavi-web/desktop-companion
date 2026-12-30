# MayaKannan Architecture Summary

- **Composition Root**: `src/mayakannan/app.py` wires `SingleInstanceGuard`, Alembic migrations, SQLite `Repository`, `ScheduleController`, `ConnectivityMonitor`, `WindowsPowerEventFilter`, `WindowsStartupManager`, `MayaKannanTray`, `CharacterWindow`, `DashboardWindow`, and `SettingsDialog`.
- **Persistence**: SQLite (WAL mode, foreign keys enabled) managed via SQLAlchemy 2.0 and Alembic migrations (`alembic/versions/0001_initial_schema.py`). Tables: `app_settings`, `activation_state`, `activation_logs`.
- **Scheduling**: `ActivationPolicyEngine` is a pure state machine injected with a `Clock` protocol (`SystemClock` in production, `FakeClock` in tests). Handles weekday/weekend schedules in `Asia/Kolkata`, once-per-day welcome tracking, sleep/wake gap recovery, connectivity/reconnection transitions, offline fallback delay, and manual activation.
- **UI**: Unified pastel QSS theme (`#FFF9F5` cream, `#C9B8E8`/`#7A5CB8` lavender, `#F4C2D7`/`#C26D95` pink, `#B5CDE4`/`#517CA6` muted blue).
