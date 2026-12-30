"""Pastel conversation bubble positioned neatly beside MayaKannan."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPoint, QPropertyAnimation, QRect, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from PySide6.QtGui import QColor

from mayakannan.core.dialogue import DialogueMessage


def _position_bubble_near(anchor_rect: QRect, bubble_size, screen_rect: QRect) -> QPoint:
    """Place bubble cleanly above/beside anchor while staying fully inside screen."""
    bw, bh = bubble_size.width(), bubble_size.height()
    gap = 10

    # Preferred: right-aligned just above MayaKannan's head.
    x = anchor_rect.right() - bw + 6
    y = anchor_rect.top() - bh - gap

    # If not enough space above, try left of the character.
    if y < screen_rect.top() + 8:
        x = anchor_rect.left() - bw - gap
        y = anchor_rect.top() + 12
        # If left doesn't fit either, try right of the character.
        if x < screen_rect.left() + 8:
            x = anchor_rect.right() + gap
            y = anchor_rect.top() + 12

    max_x = max(screen_rect.left() + 8, screen_rect.right() - bw - 8)
    max_y = max(screen_rect.top() + 8, screen_rect.bottom() - bh - 8)
    return QPoint(max(screen_rect.left() + 8, min(x, max_x)), max(screen_rect.top() + 8, min(y, max_y)))


class ConversationBubble(QWidget):
    """Floating pastel speech bubble supporting Malayalam Unicode and response chips."""

    option_selected = Signal(str)
    dismissed = Signal(bool)  # True when dismissed manually by user

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("MayaKannanConversationBubble")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_QuitOnClose, False)
        self.setMaximumWidth(320)

        self._anchor_widget: QWidget | None = None
        self._fade_anim: QPropertyAnimation | None = None
        self._auto_hide_timer = QTimer(self)
        self._auto_hide_timer.setSingleShot(True)
        self._auto_hide_timer.timeout.connect(lambda: self.hide_bubble(manual=False))
        self._current_message: DialogueMessage | None = None

        self._build_ui()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 10, 10, 10)

        self.card = QFrame(self)
        self.card.setObjectName("ConversationBubbleCard")
        shadow = QGraphicsDropShadowEffect(self.card)
        shadow.setBlurRadius(18)
        shadow.setOffset(0, 4)
        shadow.setColor(QColor(122, 92, 184, 48))
        self.card.setGraphicsEffect(shadow)

        layout = QVBoxLayout(self.card)
        layout.setContentsMargins(14, 10, 12, 12)
        layout.setSpacing(8)

        header = QHBoxLayout()
        header.setSpacing(6)
        self.title_label = QLabel("MayaKannan")
        self.title_label.setObjectName("BubbleHeader")
        self.close_btn = QPushButton("×")
        self.close_btn.setObjectName("BubbleCloseButton")
        self.close_btn.setToolTip("Dismiss")
        self.close_btn.setFixedSize(24, 24)
        self.close_btn.clicked.connect(lambda: self.hide_bubble(manual=True))
        header.addWidget(self.title_label)
        header.addStretch()
        header.addWidget(self.close_btn)
        layout.addLayout(header)

        self.message_label = QLabel("")
        self.message_label.setObjectName("BubbleText")
        self.message_label.setWordWrap(True)
        self.message_label.setTextFormat(Qt.TextFormat.PlainText)
        self.message_label.setMinimumWidth(210)
        self.message_label.setMaximumWidth(276)
        layout.addWidget(self.message_label)

        self.options_container = QWidget(self.card)
        self.options_layout = QVBoxLayout(self.options_container)
        self.options_layout.setContentsMargins(0, 2, 0, 0)
        self.options_layout.setSpacing(6)
        layout.addWidget(self.options_container)

        outer.addWidget(self.card)

    @property
    def current_message(self) -> DialogueMessage | None:
        return self._current_message

    def show_message(
        self,
        message: DialogueMessage,
        *,
        anchor_widget: QWidget,
        duration_seconds: int = 10,
        reduced_motion: bool = False,
        header_tag: str | None = None,
    ) -> None:
        self._current_message = message
        self._anchor_widget = anchor_widget
        self.title_label.setText(header_tag or "MayaKannan")
        self.message_label.setText(message.text)

        self._clear_options()
        if message.options:
            self.options_container.show()
            row: QHBoxLayout | None = None
            for idx, opt in enumerate(message.options):
                if idx % 2 == 0:
                    row = QHBoxLayout()
                    row.setSpacing(6)
                    self.options_layout.addLayout(row)
                btn = QPushButton(opt.label, self.options_container)
                btn.setObjectName("BubbleOptionButton")
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                btn.clicked.connect(lambda _checked=False, oid=opt.id: self._on_option_clicked(oid))
                row.addWidget(btn)
        else:
            self.options_container.hide()

        self.adjustSize()
        self.reposition_to_anchor()

        self._stop_fade()
        self._auto_hide_timer.stop()
        if reduced_motion:
            self.setWindowOpacity(1.0)
            self.show()
        else:
            self.setWindowOpacity(0.0)
            self.show()
            anim = QPropertyAnimation(self, b"windowOpacity", self)
            anim.setStartValue(0.0)
            anim.setEndValue(1.0)
            anim.setDuration(220)
            anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            self._fade_anim = anim
            anim.start()
        self.raise_()

        # Keep interactive prompt visible slightly longer so Pavi has time to respond.
        timeout_s = max(duration_seconds, 18) if message.options else max(3, duration_seconds)
        self._auto_hide_timer.start(timeout_s * 1000)

    def reposition_to_anchor(self) -> None:
        if self._anchor_widget is None:
            return
        anchor_rect = self._anchor_widget.frameGeometry()
        screen = self._anchor_widget.screen() or QGuiApplication.primaryScreen()
        if screen is None:
            return
        pos = _position_bubble_near(anchor_rect, self.sizeHint(), screen.availableGeometry())
        self.move(pos)

    def hide_bubble(self, *, manual: bool = False, immediate: bool = False) -> None:
        self._auto_hide_timer.stop()
        if not self.isVisible():
            return
        self._stop_fade()

        if immediate:
            self.hide()
            self.setWindowOpacity(1.0)
            self.dismissed.emit(manual)
            return

        anim = QPropertyAnimation(self, b"windowOpacity", self)
        anim.setStartValue(self.windowOpacity())
        anim.setEndValue(0.0)
        anim.setDuration(160)

        def _done() -> None:
            self.hide()
            self.setWindowOpacity(1.0)
            self.dismissed.emit(manual)

        anim.finished.connect(_done)
        self._fade_anim = anim
        anim.start()

    def _on_option_clicked(self, option_id: str) -> None:
        self._auto_hide_timer.stop()
        self.option_selected.emit(option_id)

    def _clear_options(self) -> None:
        while self.options_layout.count():
            item = self.options_layout.takeAt(0)
            if item.layout() is not None:
                sub = item.layout()
                while sub.count():
                    child = sub.takeAt(0)
                    if child.widget() is not None:
                        child.widget().deleteLater()
            elif item.widget() is not None:
                item.widget().deleteLater()

    def _stop_fade(self) -> None:
        if self._fade_anim is not None:
            self._fade_anim.stop()
            self._fade_anim.deleteLater()
            self._fade_anim = None
