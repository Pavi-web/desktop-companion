"""Phase 2 tests for dialogue, Malayalam/Manglish, voice fallback, bubbles & interruptions."""

from __future__ import annotations

import random

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel

from mayakannan.core.animation import CharacterState
from mayakannan.core.dialogue import LocalDialogueService
from mayakannan.core.interruption import InterruptionGuard
from mayakannan.core.voice import LocalVoiceService, contains_malayalam
from mayakannan.db import Repository
from mayakannan.ui.conversation_bubble import ConversationBubble


def test_dialogue_personalities_languages_and_duplicate_avoidance(
    migrated_repo: Repository,
) -> None:
    service = LocalDialogueService(
        get_recent_keys=migrated_repo.get_recent_dialogue_keys,
        record_key=lambda m: migrated_repo.record_dialogue_shown(
            message_key=m.key,
            language=m.language,
            personality=m.personality,
            emotion=m.emotion.value,
        ),
        rng=random.Random(42),
    )

    # Malayalam Unicode works and includes Pavi.
    ml_msg = service.select_message(
        category="talk",
        display_name="Pavi",
        personality="best_friend",
        language="ml",
    )
    assert "Pavi" in ml_msg.text
    assert contains_malayalam(ml_msg.text)

    # Manglish & strict mode
    st_msg = service.select_message(
        category="talk",
        display_name="Pavi",
        personality="strict",
        language="manglish",
    )
    assert "Pavi" in st_msg.text
    assert st_msg.language == "manglish"

    # Soft motivation English
    sf_msg = service.select_message(
        category="motivate",
        display_name="Pavi",
        personality="soft",
        language="en",
    )
    assert "Pavi" in sf_msg.text

    # Duplicate avoidance: second call in same category/language picks a different key.
    m1 = service.select_message(
        category="talk", display_name="Pavi", personality="best_friend", language="en"
    )
    m2 = service.select_message(
        category="talk", display_name="Pavi", personality="best_friend", language="en"
    )
    assert m1.key != m2.key

    # Interactive option responses
    for option_id in ("good", "working", "tired", "later"):
        reply = service.response_for_option(
            option_id, display_name="Pavi", personality="best_friend", language="mixed"
        )
        assert "Pavi" in reply.text


def test_conversation_bubble_malayalam_and_response_buttons(qtbot) -> None:
    anchor = QLabel("anchor")
    anchor.resize(140, 180)
    anchor.move(600, 400)
    qtbot.addWidget(anchor)
    anchor.show()

    service = LocalDialogueService()
    prompt = service.select_message(
        category="checkin",
        display_name="Pavi",
        personality="best_friend",
        language="ml",
        include_options=True,
    )
    bubble = ConversationBubble()
    qtbot.addWidget(bubble)
    bubble.show_message(prompt, anchor_widget=anchor, duration_seconds=5, reduced_motion=True)

    assert bubble.isVisible()
    assert contains_malayalam(bubble.message_label.text())
    assert bubble.current_message is not None
    assert len(bubble.current_message.options) == 4

    picked: list[str] = []
    bubble.option_selected.connect(picked.append)
    first_btn = bubble.options_container.findChildren(type(bubble.close_btn))[0]
    qtbot.mouseClick(first_btn, Qt.MouseButton.LeftButton)
    assert picked == ["good"]

    # Manual dismiss emits dismissed(True)
    dismissed_flags: list[bool] = []
    bubble.dismissed.connect(dismissed_flags.append)
    bubble.hide_bubble(manual=True, immediate=True)
    assert dismissed_flags == [True]


def test_voice_service_mock_engine_and_malayalam_fallback(qtbot) -> None:
    voice = LocalVoiceService(engine_name="mock", enabled=False, volume=0.6, rate=0.1)
    assert voice.is_available is True
    assert voice.is_enabled is False

    # Disabled by default -> does not speak automatically.
    assert voice.speak("Hello Pavi") is False

    # Force preview works on English text.
    assert voice.speak("Hello Pavi!", force=True) is True
    voice.stop()

    # Honest Malayalam fallback when no ml_* voice is installed.
    statuses: list[str] = []
    voice.status_message.connect(statuses.append)
    if not voice.has_malayalam_voice():
        assert voice.speak("ഹായ് Pavi!", force=True) is False
        assert any("Malayalam" in s for s in statuses)


def test_interruption_guard_enforces_silent_quiet_cooldown_and_fullscreen() -> None:
    now = [100.0]
    fullscreen = [False]
    guard = InterruptionGuard(
        cooldown_seconds=90,
        monotonic_fn=lambda: now[0],
        fullscreen_fn=lambda: fullscreen[0],
    )

    assert guard.can_show_bubble(manual=False, silent_mode=False, personality_mode="best_friend") is True
    assert guard.can_show_bubble(manual=False, silent_mode=True, personality_mode="best_friend") is False
    assert guard.can_show_bubble(manual=False, silent_mode=False, personality_mode="silent_focus") is False
    # Manual click always overrides silent guards.
    assert guard.can_show_bubble(manual=True, silent_mode=True, personality_mode="silent_focus") is True

    # Fullscreen suppresses spontaneous bubbles & auto movement.
    fullscreen[0] = True
    assert guard.can_show_bubble(manual=False, silent_mode=False, personality_mode="best_friend") is False
    assert guard.can_auto_move(
        movement_enabled=True,
        silent_mode=False,
        personality_mode="best_friend",
        character_visible=True,
        dashboard_or_settings_open=False,
        is_dragging=False,
    ) is False
    fullscreen[0] = False

    # Quiet timer and cooldown
    guard.set_quiet_for(600)
    assert guard.can_show_bubble(manual=False, silent_mode=False, personality_mode="best_friend") is False
    now[0] += 601
    assert guard.can_show_bubble(manual=False, silent_mode=False, personality_mode="best_friend") is True

    guard.mark_bubble_shown()
    assert guard.can_show_bubble(manual=False, silent_mode=False, personality_mode="best_friend") is False
    guard.mark_bubble_closed(dismissed_manually=True)
    now[0] += 30
    assert guard.can_show_bubble(manual=False, silent_mode=False, personality_mode="best_friend") is False
    now[0] += 70
    assert guard.can_show_bubble(manual=False, silent_mode=False, personality_mode="best_friend") is True
