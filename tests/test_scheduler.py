"""Simulated-time tests for MayaKannan's activation schedule and state machine."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from mayakannan.core.clock import FakeClock
from mayakannan.core.scheduler import ScheduleController
from mayakannan.db import Repository

IST = ZoneInfo("Asia/Kolkata")


def test_weekday_before_1800_stays_silent_and_activates_at_1800(
    migrated_repo: Repository,
    qtbot,
) -> None:
    # Wednesday 2026-12-30 17:59:30 IST
    clock = FakeClock(datetime(2026, 12, 30, 17, 59, 30, tzinfo=IST))
    controller = ScheduleController(migrated_repo, clock=clock, heartbeat_interval_ms=60_000)
    events: list[tuple[str, bool]] = []
    controller.activated.connect(lambda reason, show: events.append((reason, show)))

    r1 = controller.start(is_startup=True)
    assert r1.should_activate is False
    assert events == []

    controller.set_connectivity(True)
    assert events == []

    # Advance 30s to exactly 18:00:00 IST while laptop is running.
    clock.advance(30)
    r2 = controller.evaluate(trigger="scheduled")
    assert r2.should_activate is True
    assert r2.reason == "scheduled"
    assert r2.show_welcome is True
    assert events == [("scheduled", True)]
    controller.stop()


def test_weekend_schedule_before_and_after_0900(migrated_repo: Repository) -> None:
    # Saturday 2027-01-02 08:59 IST -> silent
    clock = FakeClock(datetime(2027, 1, 2, 8, 59, 0, tzinfo=IST))
    controller = ScheduleController(migrated_repo, clock=clock)
    controller.set_connectivity(True)
    assert controller.evaluate(trigger="tick").should_activate is False

    # Saturday 2027-01-02 09:00 IST -> activate
    clock.advance(60)
    res = controller.evaluate(trigger="scheduled")
    assert res.should_activate is True
    assert res.reason == "scheduled"
    assert res.local_now.weekday() == 5
    controller.stop()


def test_sunday_schedule_at_0900_and_once_per_day_welcome(migrated_repo: Repository) -> None:
    # Sunday 2027-01-03 10:15 IST (laptop opened after scheduled time)
    clock = FakeClock(datetime(2027, 1, 3, 10, 15, 0, tzinfo=IST))
    controller = ScheduleController(migrated_repo, clock=clock)
    events: list[tuple[str, bool]] = []
    controller.activated.connect(lambda reason, show: events.append((reason, show)))

    # Startup before connectivity detection waits briefly.
    startup_res = controller.start(is_startup=True)
    assert startup_res.should_activate is False
    assert startup_res.waiting_for_connectivity is True

    # Connectivity detected online -> activates as post_schedule_login.
    controller.set_connectivity(True)
    assert events == [("post_schedule_login", True)]

    # Later the same day (restart, wake, Wi-Fi reconnect) must NOT repeat welcome.
    clock.advance(3600)
    assert controller.notify_wake().should_activate is False
    assert controller.set_connectivity(True, is_reconnect=True).should_activate is False
    assert len(events) == 1

    # Next day (Monday 2027-01-04) before 18:00 -> silent again.
    clock.set_time(datetime(2027, 1, 4, 12, 0, 0, tzinfo=IST))
    assert controller.evaluate(trigger="tick").should_activate is False

    # Monday 2027-01-04 at 18:00 -> welcomes again for the new day.
    clock.set_time(datetime(2027, 1, 4, 18, 0, 0, tzinfo=IST))
    monday_res = controller.evaluate(trigger="scheduled")
    assert monday_res.should_activate is True
    assert monday_res.show_welcome is True
    assert len(events) == 2
    controller.stop()


def test_offline_fallback_activates_after_configured_delay(migrated_repo: Repository) -> None:
    migrated_repo.update_settings(offline_fallback_enabled=True, offline_fallback_delay_seconds=20)
    clock = FakeClock(datetime(2026, 12, 30, 18, 30, 0, tzinfo=IST))
    controller = ScheduleController(migrated_repo, clock=clock)

    first = controller.set_connectivity(False)
    assert first.should_activate is False
    assert first.waiting_for_connectivity is True

    # Only 10s elapsed -> still waiting.
    clock.advance(10)
    assert controller.evaluate(trigger="tick").should_activate is False

    # 21s elapsed offline -> offline fallback fires.
    clock.advance(11)
    fallback = controller.evaluate(trigger="tick")
    assert fallback.should_activate is True
    assert fallback.reason == "offline_fallback"
    assert fallback.show_welcome is True
    controller.stop()


def test_wifi_reconnect_before_fallback_delay_activates_as_reconnect(
    migrated_repo: Repository,
) -> None:
    migrated_repo.update_settings(offline_fallback_enabled=True, offline_fallback_delay_seconds=30)
    clock = FakeClock(datetime(2026, 12, 30, 19, 0, 0, tzinfo=IST))
    controller = ScheduleController(migrated_repo, clock=clock)

    assert controller.set_connectivity(False).should_activate is False
    clock.advance(5)
    reconnected = controller.set_connectivity(True, is_reconnect=True)
    assert reconnected.should_activate is True
    assert reconnected.reason == "reconnect"
    controller.stop()


def test_sleep_wake_gap_detected_without_native_event(migrated_repo: Repository) -> None:
    # Start before 18:00, then laptop sleeps and wakes at 21:00 IST with paused monotonic clock.
    clock = FakeClock(datetime(2026, 12, 30, 17, 0, 0, tzinfo=IST))
    controller = ScheduleController(migrated_repo, clock=clock)
    controller.set_connectivity(True)
    assert controller.evaluate(trigger="tick").should_activate is False

    # Wall clock jumps +4 hours while monotonic only advances 2 seconds (simulated sleep).
    clock.advance(4 * 3600, real_monotonic_delta=2.0)
    wake_res = controller.evaluate(trigger="tick")
    assert wake_res.should_activate is True
    assert wake_res.reason == "wake"
    controller.stop()


def test_manual_activation_works_before_schedule_and_marks_today(
    migrated_repo: Repository,
) -> None:
    clock = FakeClock(datetime(2026, 12, 30, 11, 0, 0, tzinfo=IST))
    controller = ScheduleController(migrated_repo, clock=clock)

    res = controller.trigger_manual()
    assert res.should_activate is True
    assert res.reason == "manual"
    assert res.show_welcome is True
    assert migrated_repo.get_activation_state().last_welcome_date == "2026-12-30"

    # Scheduled 18:00 later the same day shouldn't pop a second automatic welcome.
    clock.set_time(datetime(2026, 12, 30, 18, 0, 0, tzinfo=IST))
    controller.set_connectivity(True)
    assert controller.evaluate(trigger="scheduled").should_activate is False
    controller.stop()


def test_custom_schedule_times_apply_immediately(migrated_repo: Repository) -> None:
    clock = FakeClock(datetime(2026, 12, 30, 17, 15, 0, tzinfo=IST))
    controller = ScheduleController(migrated_repo, clock=clock)
    controller.set_connectivity(True)
    assert controller.evaluate(trigger="tick").should_activate is False

    migrated_repo.update_settings(weekday_activation_time="17:00")
    res = controller.refresh_schedule()
    assert res.should_activate is True
    controller.stop()
