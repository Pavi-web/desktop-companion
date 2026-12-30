"""Developer Preview panel for testing states, bubbles, modes, languages & voice."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from mayakannan.core.animation import CharacterAssetRegistry, CharacterState
from mayakannan.core.dialogue import LANGUAGE_LABELS, PERSONALITY_LABELS


class DeveloperPreviewDialog(QDialog):
    """Testing interface to preview Phase 2 companion behaviors on demand."""

    preview_state_requested = Signal(str)
    preview_bubble_requested = Signal(str, str, str)  # category, personality, language
    preview_movement_requested = Signal()
    preview_return_default_requested = Signal()
    preview_voice_requested = Signal(str, str)  # personality, language
    reduced_motion_toggled = Signal(bool)
    toggle_dashboard_requested = Signal()

    def __init__(
        self,
        asset_registry: CharacterAssetRegistry,
        *,
        reduced_motion: bool = False,
        malayalam_voice_available: bool = False,
        icon: QIcon | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("MayaKannan — Developer Preview (Phase 2)")
        if icon is not None:
            self.setWindowIcon(icon)
        self.setMinimumWidth(460)
        self.asset_registry = asset_registry
        self._build_ui(reduced_motion, malayalam_voice_available)

    def _build_ui(self, reduced_motion: bool, malayalam_voice_available: bool) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(12)

        title = QLabel("Developer Preview Mode")
        title.setObjectName("TitleLabel")
        note = QLabel(
            "Manually preview all Phase 2 states, bubbles, modes, languages, movement, "
            "and voice without waiting for scheduled events."
        )
        note.setObjectName("MutedLabel")
        note.setWordWrap(True)
        root.addWidget(title)
        root.addWidget(note)

        # Animation & state preview
        anim_box = QGroupBox("Character State & Animation", self)
        anim_form = QFormLayout(anim_box)
        self.state_combo = QComboBox()
        for st in CharacterState:
            info = self.asset_registry.resolve(st)
            tag = "Asset" if info.kind == "dedicated_asset" else "Fallback"
            self.state_combo.addItem(f"{st.value}  [{tag}]", st.value)
        self.state_combo.currentIndexChanged.connect(self._update_asset_note)

        self.asset_status_label = QLabel("")
        self.asset_status_label.setObjectName("MutedLabel")
        self.asset_status_label.setWordWrap(True)

        self.play_state_btn = QPushButton("Play State on Maya")
        self.play_state_btn.setObjectName("PrimaryButton")
        self.play_state_btn.clicked.connect(
            lambda: self.preview_state_requested.emit(self.state_combo.currentData())
        )

        self.reduced_motion_chk = QCheckBox("Preview Reduced-Motion Mode")
        self.reduced_motion_chk.setChecked(reduced_motion)
        self.reduced_motion_chk.toggled.connect(self.reduced_motion_toggled.emit)

        anim_form.addRow("State:", self.state_combo)
        anim_form.addRow("Rendering:", self.asset_status_label)
        anim_form.addRow("", self.reduced_motion_chk)
        anim_form.addRow("", self.play_state_btn)
        root.addWidget(anim_box)
        self._update_asset_note()

        # Bubble / personality / language preview
        dlg_box = QGroupBox("Conversation Bubble, Personality && Language", self)
        dlg_form = QFormLayout(dlg_box)
        self.personality_combo = QComboBox()
        for k, v in PERSONALITY_LABELS.items():
            self.personality_combo.addItem(v, k)
        self.language_combo = QComboBox()
        for k, v in LANGUAGE_LABELS.items():
            self.language_combo.addItem(v, k)
        self.category_combo = QComboBox()
        for cat in ("checkin", "greeting", "talk", "motivate", "how_are_you"):
            self.category_combo.addItem(cat.replace("_", " ").title(), cat)

        bubble_btns = QHBoxLayout()
        self.show_bubble_btn = QPushButton("Show Bubble")
        self.show_bubble_btn.setObjectName("SecondaryPinkButton")
        self.show_bubble_btn.clicked.connect(
            lambda: self.preview_bubble_requested.emit(
                self.category_combo.currentData(),
                self.personality_combo.currentData(),
                self.language_combo.currentData(),
            )
        )
        self.test_voice_btn = QPushButton("Test Voice")
        self.test_voice_btn.clicked.connect(
            lambda: self.preview_voice_requested.emit(
                self.personality_combo.currentData(),
                self.language_combo.currentData(),
            )
        )
        bubble_btns.addWidget(self.show_bubble_btn)
        bubble_btns.addWidget(self.test_voice_btn)

        ml_note = (
            "Malayalam voice detected on system."
            if malayalam_voice_available
            else "No Malayalam voice installed on Windows — Malayalam text uses text-only fallback."
        )
        voice_note = QLabel(ml_note)
        voice_note.setObjectName("MutedLabel")
        voice_note.setWordWrap(True)

        dlg_form.addRow("Personality:", self.personality_combo)
        dlg_form.addRow("Language:", self.language_combo)
        dlg_form.addRow("Context:", self.category_combo)
        dlg_form.addRow("", bubble_btns)
        dlg_form.addRow("Voice check:", voice_note)
        root.addWidget(dlg_box)

        # Movement & visibility preview
        move_box = QGroupBox("Movement && Visibility", self)
        move_row = QHBoxLayout(move_box)
        self.walk_btn = QPushButton("Preview Walk")
        self.walk_btn.clicked.connect(self.preview_movement_requested.emit)
        self.reset_pos_btn = QPushButton("Default Position")
        self.reset_pos_btn.clicked.connect(self.preview_return_default_requested.emit)
        self.toggle_dash_btn = QPushButton("Toggle Dashboard")
        self.toggle_dash_btn.clicked.connect(self.toggle_dashboard_requested.emit)
        move_row.addWidget(self.walk_btn)
        move_row.addWidget(self.reset_pos_btn)
        move_row.addWidget(self.toggle_dash_btn)
        root.addWidget(move_box)

        close_row = QHBoxLayout()
        close_row.addStretch()
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        close_row.addWidget(close_btn)
        root.addLayout(close_row)

    def _update_asset_note(self) -> None:
        state_val = self.state_combo.currentData()
        if not state_val:
            return
        info = self.asset_registry.resolve(CharacterState(state_val))
        kind_label = "Dedicated sprite asset" if info.kind == "dedicated_asset" else "Fallback motion (no per-state sprite yet)"
        self.asset_status_label.setText(f"{kind_label} — {info.description}")
