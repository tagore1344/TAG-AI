# transparent_overlay.py
# Tag AI desktop HUD aligned with the Figma control-center design.
# Keeps the existing update_status(text, state) interface used by the backend.

import math
import sys
import threading

from PyQt6.QtCore import Qt, QSize, QTimer, QThread, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QColor, QFont, QPainter, QPen, QIcon, QPixmap, QPainterPath
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QInputDialog,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)


class OrbWidget(QWidget):
    """Animated Tag AI state orb used by the HUD."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._state = "idle"
        self._phase = 0.0
        self.setMinimumSize(260, 260)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(40)

    def set_state(self, state: str):
        self._state = state if state in {"idle", "listening", "thinking", "speaking", "offline"} else "idle"
        self.update()

    def _tick(self):
        self._phase += 0.08
        self.update()

    def _colors(self):
        return {
            "idle": (QColor("#35E6FF"), QColor("#173544")),
            "listening": (QColor("#35E6FF"), QColor("#104E60")),
            "thinking": (QColor("#8A72FF"), QColor("#33245D")),
            "speaking": (QColor("#43E09B"), QColor("#164B3A")),
            "offline": (QColor("#FF5E72"), QColor("#5B202B")),
        }[self._state]

    def paintEvent(self, event):
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        accent, secondary = self._colors()

        cx = self.width() / 2
        cy = self.height() / 2
        pulse = 1.0 + (0.035 * math.sin(self._phase * 1.4)) if self._state != "offline" else 1.0

        for radius, alpha, color in [
            (108 * pulse, 38, secondary),
            (88 * pulse, 70, secondary),
        ]:
            c = QColor(color)
            c.setAlpha(alpha)
            painter.setBrush(c)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(int(cx - radius), int(cy - radius), int(radius * 2), int(radius * 2))

        pen = QPen(accent, 2)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(int(cx - 112), int(cy - 112), 224, 224)
        painter.drawEllipse(int(cx - 86), int(cy - 86), 172, 172)

        core_radius = 34 if self._state != "thinking" else 30 + int(5 * (0.5 + 0.5 * math.sin(self._phase * 2.0)))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(accent)
        painter.drawEllipse(int(cx - core_radius), int(cy - core_radius), core_radius * 2, core_radius * 2)


class StatusPill(QFrame):
    def __init__(self, text: str, color: str, parent=None):
        super().__init__(parent)
        self.setObjectName("StatusPill")
        self.label = QLabel(text)
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setFont(QFont("Inter", 9, QFont.Weight.DemiBold))
        self.set_color(color)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 5, 10, 5)
        layout.addWidget(self.label)

    def set_color(self, color: str):
        self.setStyleSheet(
            f"QFrame#StatusPill {{ background: rgba(13,19,28,180); border: 1px solid {color}; border-radius: 9px; }}"
            f"QLabel {{ color: {color}; }}"
        )


class TagAITopOverlay(QMainWindow):
    """Tag AI HUD window kept under its legacy import name."""

    freefall_task_approval_requested = pyqtSignal(object)
    freefall_action_confirmation_requested = pyqtSignal(object)
    command_finished = pyqtSignal()

    STATE_CONFIG = {
        "idle": ("SYSTEM IDLE", "READY", "#35E6FF"),
        "listening": ("LISTENING", "CAPTURING VOICE", "#35E6FF"),
        "thinking": ("THINKING", "REASONING", "#8A72FF"),
        "speaking": ("SPEAKING", "VOICE OUTPUT", "#43E09B"),
        "offline": ("OFFLINE", "SYSTEM UNAVAILABLE", "#FF5E72"),
    }

    def __init__(self):
        super().__init__()

        self.setWindowFlags(
            Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.FramelessWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.resize(900, 600)
        self.setMinimumSize(720, 480)
        self._drag_offset = None

        screen = QApplication.primaryScreen()
        if screen:
            geo = screen.availableGeometry()
            self.move(
                geo.x() + max(0, (geo.width() - self.width()) // 2),
                geo.y() + max(0, (geo.height() - self.height()) // 2),
            )

        self.freefall_task_approval_requested.connect(
            self._show_freefall_task_approval, Qt.ConnectionType.QueuedConnection
        )
        self.freefall_action_confirmation_requested.connect(
            self._show_freefall_action_confirmation, Qt.ConnectionType.QueuedConnection
        )
        self.command_finished.connect(self._command_finished, Qt.ConnectionType.QueuedConnection)
        self.response_updated.connect(self._set_response, Qt.ConnectionType.QueuedConnection)
        self.backend = None
        self._build_ui()
        self._set_state("idle")
        print("[OVERLAY] Tag AI desktop HUD initialized with translucent glass surfaces.")

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_offset = None
        super().mouseReleaseEvent(event)

    def _build_ui(self):
        """Build a compact, session-first desktop assistant inspired by Skydive."""
        shell = QFrame()
        shell.setObjectName("Shell")
        shell.setStyleSheet(
            "QFrame#Shell { background: rgba(9,13,20,252); border: 1px solid rgba(93,111,139,190); border-radius: 20px; }"
            "QFrame#Panel { background: rgba(18,24,35,248); border: 1px solid rgba(77,94,120,155); border-radius: 15px; }"
            "QFrame#SubPanel { background: rgba(24,32,46,248); border: 1px solid rgba(77,94,120,145); border-radius: 12px; }"
            "QLabel { color: #F3F6FC; background: transparent; }"
            "QLabel[muted=\"true\"] { color: #91A0B6; }"
            "QPushButton { color: #DCE5F2; background: rgba(32,43,60,230); border: 1px solid rgba(100,119,148,125); border-radius: 9px; padding: 8px 12px; }"
            "QPushButton:hover { background: rgba(48,65,89,245); border-color: #35C9E8; }"
            "QPushButton:checked { color: #35D8F2; background: rgba(24,65,79,240); border-color: #35C9E8; }"
            "QLineEdit { color: #F4F7FB; background: rgba(9,14,22,255); border: 1px solid rgba(94,114,145,170); border-radius: 11px; padding: 12px 14px; selection-background-color: #176A80; }"
        )
        self.setCentralWidget(shell)

        root = QVBoxLayout(shell)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(12)

        # Compact custom title bar.
        title_row = QHBoxLayout()
        title_row.setSpacing(10)
        brand = QLabel("TAG")
        brand.setFont(QFont("Inter", 19, QFont.Weight.Bold))
        brand.setStyleSheet("color:#35D8F2;")
        title_row.addWidget(brand)
        title = QLabel("AI  /  DESKTOP SESSION")
        title.setFont(QFont("Inter", 9, QFont.Weight.DemiBold))
        title.setProperty("muted", True)
        title_row.addWidget(title)
        title_row.addSpacing(8)
        self.online_label = QLabel("● READY")
        self.online_label.setFont(QFont("Inter", 9, QFont.Weight.DemiBold))
        self.online_label.setStyleSheet("color:#43E09B;")
        title_row.addWidget(self.online_label)
        title_row.addStretch()

        self.maximize_button = QPushButton("□")
        self.maximize_button.setToolTip("Maximize Tag AI")
        self.maximize_button.setFixedSize(36, 32)
        self.maximize_button.clicked.connect(self.toggle_maximize)
        title_row.addWidget(self.maximize_button)

        self.minimize_button = QPushButton("—")
        self.minimize_button.setToolTip("Minimize Tag AI")
        self.minimize_button.setFixedSize(36, 32)
        self.minimize_button.clicked.connect(self.showMinimized)
        title_row.addWidget(self.minimize_button)
        root.addLayout(title_row)

        # Keep the existing sections, but make them compact session tabs.
        nav_row = QHBoxLayout()
        nav_row.setSpacing(7)
        self.nav_buttons = {}
        for name in ("OVERVIEW", "CONVERSATION", "MEMORY", "TASKS", "VOICE", "SETTINGS"):
            item = QPushButton(name.title())
            item.setCheckable(True)
            item.setChecked(name == "OVERVIEW")
            item.setFont(QFont("Inter", 8, QFont.Weight.DemiBold))
            item.clicked.connect(lambda checked=False, page=name: self.open_section(page))
            nav_row.addWidget(item)
            self.nav_buttons[name] = item
        nav_row.addStretch()
        root.addLayout(nav_row)

        # Main live session area: visual state on the left, live response on the right.
        session = QFrame()
        session.setObjectName("Panel")
        session_layout = QHBoxLayout(session)
        session_layout.setContentsMargins(18, 16, 18, 16)
        session_layout.setSpacing(18)

        visual = QVBoxLayout()
        visual.setSpacing(5)
        session_tag = QLabel("LIVE SESSION")
        session_tag.setProperty("muted", True)
        session_tag.setFont(QFont("Inter", 8, QFont.Weight.DemiBold))
        session_tag.setAlignment(Qt.AlignmentFlag.AlignCenter)
        visual.addWidget(session_tag)

        self.orb = OrbWidget()
        self.orb.setMinimumSize(230, 230)
        self.orb.setMaximumSize(250, 250)
        visual.addWidget(self.orb, 0, Qt.AlignmentFlag.AlignCenter)

        self.state_label = QLabel("READY")
        self.state_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.state_label.setFont(QFont("Inter", 11, QFont.Weight.Bold))
        visual.addWidget(self.state_label)
        hint = QLabel("Speak or type a task")
        hint.setProperty("muted", True)
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint.setFont(QFont("Inter", 8))
        visual.addWidget(hint)
        session_layout.addLayout(visual, 1)

        divider = QFrame()
        divider.setFrameShape(QFrame.Shape.VLine)
        divider.setStyleSheet("color:rgba(105,124,153,100);")
        session_layout.addWidget(divider)

        details = QVBoxLayout()
        details.setSpacing(10)
        response_heading = QHBoxLayout()
        response_title = QLabel("WHAT'S HAPPENING")
        response_title.setProperty("muted", True)
        response_title.setFont(QFont("Inter", 8, QFont.Weight.DemiBold))
        response_heading.addWidget(response_title)
        response_heading.addStretch()
        self.session_mode = QLabel("LOCAL • OLLAMA")
        self.session_mode.setFont(QFont("Inter", 8, QFont.Weight.DemiBold))
        self.session_mode.setStyleSheet("color:#35D8F2;")
        response_heading.addWidget(self.session_mode)
        details.addLayout(response_heading)

        response_card = QFrame()
        response_card.setObjectName("SubPanel")
        response_layout = QVBoxLayout(response_card)
        response_layout.setContentsMargins(15, 14, 15, 14)
        response_layout.setSpacing(8)
        speaker = QLabel("TAG AI")
        speaker.setFont(QFont("Inter", 9, QFont.Weight.Bold))
        speaker.setStyleSheet("color:#35D8F2;")
        response_layout.addWidget(speaker)
        self.response_text = QLabel("Ready when you are. Tell Tag AI what you want done on your computer.")
        self.response_text.setWordWrap(True)
        self.response_text.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.response_text.setFont(QFont("Inter", 11))
        response_layout.addWidget(self.response_text, 1)
        details.addWidget(response_card, 1)

        activity_label = QLabel("SYSTEM STATUS")
        activity_label.setProperty("muted", True)
        activity_label.setFont(QFont("Inter", 8, QFont.Weight.DemiBold))
        details.addWidget(activity_label)

        status_row = QHBoxLayout()
        self.status_rows = {}
        for name, value, color in (
            ("Reasoning", "READY", "#43E09B"),
            ("Memory", "ACTIVE", "#43E09B"),
            ("Microphone", "ARMED", "#35D8F2"),
            ("TTS", "READY", "#43E09B"),
            ("Tools", "LOADED", "#35D8F2"),
        ):
            box = QFrame()
            box.setObjectName("SubPanel")
            box_layout = QVBoxLayout(box)
            box_layout.setContentsMargins(8, 7, 8, 7)
            label = QLabel(name.upper())
            label.setProperty("muted", True)
            label.setFont(QFont("Inter", 7, QFont.Weight.DemiBold))
            value_label = QLabel(value)
            value_label.setFont(QFont("Inter", 8, QFont.Weight.Bold))
            value_label.setStyleSheet(f"color:{color};")
            box_layout.addWidget(label)
            box_layout.addWidget(value_label)
            status_row.addWidget(box, 1)
            self.status_rows[name] = value_label
        details.addLayout(status_row)
        session_layout.addLayout(details, 2)
        root.addWidget(session, 1)

        # Single composer for both typed commands and voice input.
        command = QFrame()
        command.setObjectName("Panel")
        command_layout = QHBoxLayout(command)
        command_layout.setContentsMargins(12, 10, 12, 10)
        command_layout.setSpacing(8)
        self.command_input = QLineEdit()
        self.command_input.setPlaceholderText("Tell Tag AI what to do…")
        self.command_input.returnPressed.connect(lambda: self.prompt_command())
        command_layout.addWidget(self.command_input, 1)

        self.mic_button = QPushButton("MICROPHONE ON")
        self.mic_button.setToolTip("Microphone is active. Click to pause voice input.")
        self.mic_button.setIcon(self._microphone_icon("#43E09B"))
        self.mic_button.setIconSize(QSize(18, 18))
        self.mic_button.setMinimumWidth(156)
        self.mic_button.setMinimumHeight(42)
        self.mic_button.setFont(QFont("Inter", 8, QFont.Weight.DemiBold))
        self._set_microphone_button(True)
        self.mic_button.clicked.connect(self.toggle_microphone)
        command_layout.addWidget(self.mic_button)

        self.go_button = QPushButton("RUN  →")
        self.go_button.setStyleSheet("QPushButton { color:#07141A; background:#35D8F2; border:0; font-weight:700; padding:10px 18px; } QPushButton:hover { background:#72E8F7; }")
        # QPushButton.clicked emits a bool; use an explicit adapter so the
        # click always reaches the no-argument command handler on PyQt6.
        self.go_button.clicked.connect(self._on_run_clicked)
        command_layout.addWidget(self.go_button)
        root.addWidget(command)

    def toggle_maximize(self):
        """Toggle between the normal resizable window and maximized view."""
        if self.isMaximized():
            self.showNormal()
            self.maximize_button.setText("□")
            self.maximize_button.setToolTip("Maximize Tag AI")
        else:
            self.showMaximized()
            self.maximize_button.setText("❐")
            self.maximize_button.setToolTip("Restore Tag AI")

    def set_backend(self, backend):
        self.backend = backend

    def open_section(self, section):
        """Switch the dashboard's central information panel without modal popups."""
        for name, button in self.nav_buttons.items():
            button.setChecked(name == section)

        if section == "OVERVIEW":
            message = "Core systems are online. Memory, voice, tools, and the reasoning loop are ready."
        elif section == "CONVERSATION":
            message = "Conversation\\nSelect GO below to send a command to Tag AI."
        elif section == "MEMORY":
            try:
                notes = self.backend.memory.get_notes() if self.backend else []
                username = self.backend.memory.get_user_name() if self.backend else None
                rows = ([f"User: {username}"] if username else []) + [f"• {note}" for note in notes]
                message = "Saved memory\\n" + ("\\n".join(rows) if rows else "No saved notes yet.")
            except Exception as exc:
                message = f"Memory unavailable: {exc}"
        elif section == "TASKS":
            from pathlib import Path
            run_dir = Path(__file__).resolve().parent / "runs"
            logs = sorted(run_dir.glob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)[:8] if run_dir.exists() else []
            message = "Recent Freefall sessions\\n" + ("\\n".join(p.name for p in logs) if logs else "No Freefall run logs found.")
        elif section == "VOICE":
            active = bool(self.backend and self.backend.wake_detector and self.backend.wake_detector.is_running)
            message = "Voice controls\\nMicrophone: " + ("ACTIVE" if active else "PAUSED") + "\\nUse MIC below to pause or resume the wake-word listener.\\nWake phrases: Tag, Hey Tag, OK Tag, Hi Tag."
        else:
            message = "Runtime settings\\nProvider: Ollama (configured by your environment)\\nComputer use: Freefall\\nDefault mode: dry-run\\nLive actions require explicit task and per-action approval."

        self.response_text.setText(message)
        self.state_label.setText(section)
        self.orb.set_state("idle")

    @pyqtSlot(bool)
    def _on_run_clicked(self, checked=False):
        # QPushButton.clicked(bool) adapter.
        del checked
        self.prompt_command()

    def prompt_command(self):
        text = self.command_input.text().strip()
        print(f"[UI] RUN requested; text_length={len(text)}")
        if not text:
            self.command_input.setFocus()
            self.response_text.setText("Type a command first, then press RUN.")
            return
        processor = getattr(self.backend, "process_command", None) if self.backend else None
        if not callable(processor):
            self.update_status("ASSISTANT BACKEND NOT CONNECTED", "offline")
            self.response_text.setText("The assistant backend is not connected. Restart TAG-AI.")
            print("[UI COMMAND ERROR] Backend or process_command() is unavailable.")
            return

        self.command_input.clear()
        self.command_input.setPlaceholderText("Sending command…")
        self.command_input.setEnabled(False)
        self.go_button.setEnabled(False)
        self.mic_button.setEnabled(False)
        self.response_text.setText(f"Working on: {text}")
        self._set_state("thinking")

        def run_command():
            try:
                print(f"[UI] Dispatching typed command: {text}")
                processor(text)
            except Exception as exc:
                print(f"[UI COMMAND ERROR] {exc}")
                self.response_updated.emit(f"Command failed: {exc}")
            finally:
                self.command_finished.emit()

        threading.Thread(target=run_command, name="TagAI-UI-Command", daemon=True).start()

    response_updated = pyqtSignal(str)

    @pyqtSlot(str)
    def _set_response(self, text):
        self.response_text.setText(text)

    @pyqtSlot()
    def _command_finished(self):
        self.command_input.setPlaceholderText("Ask Tag AI anything…")
        self.command_input.setEnabled(True)
        self.go_button.setEnabled(True)
        self.mic_button.setEnabled(True)
        self.command_input.setFocus()

    def _microphone_icon(self, color: str) -> QIcon:
        """Create a crisp vector-style microphone icon without external assets."""
        pixmap = QPixmap(24, 24)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(
            QColor(color), 2.0,
            Qt.PenStyle.SolidLine,
            Qt.PenCapStyle.RoundCap,
            Qt.PenJoinStyle.RoundJoin,
        )
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(9, 3, 6, 11, 3, 3)
        arc = QPainterPath()
        arc.moveTo(5, 11)
        arc.cubicTo(5, 15.5, 8.1, 19, 12, 19)
        arc.cubicTo(15.9, 19, 19, 15.5, 19, 11)
        painter.drawPath(arc)
        painter.drawLine(12, 19, 12, 22)
        painter.drawLine(8, 22, 16, 22)
        painter.end()
        return QIcon(pixmap)

    def _set_microphone_button(self, enabled: bool):
        """Keep the microphone control's label, icon, and tooltip in sync."""
        accent = "#43E09B" if enabled else "#91A0B6"
        self.mic_button.setText("MICROPHONE ON" if enabled else "MICROPHONE OFF")
        self.mic_button.setIcon(self._microphone_icon(accent))
        self.mic_button.setToolTip(
            "Microphone is active. Click to pause voice input."
            if enabled else
            "Microphone is paused. Click to resume voice input."
        )
        self.mic_button.setStyleSheet(
            f"QPushButton {{ color:{accent}; border:1px solid {accent}; "
            "border-radius:9px; padding:8px 12px; background:rgba(13,19,28,220); }"
            f"QPushButton:hover {{ background:rgba(38,52,70,245); }}"
        )

    def toggle_microphone(self):
        if not self.backend:
            QMessageBox.warning(self, "Tag AI", "Assistant backend is not connected.")
            return
        try:
            enabled = self.backend.toggle_voice()
            self._set_microphone_button(enabled)
            self.status_rows["Microphone"].setText("ARMED" if enabled else "PAUSED")
            self.status_rows["Microphone"].setStyleSheet(
                f"color:{'#43E09B' if enabled else '#91A0B6'};"
            )
        except Exception as exc:
            QMessageBox.warning(self, "Voice control", str(exc))

    def _set_state(self, state: str):
        title, detail, accent = self.STATE_CONFIG.get(state, self.STATE_CONFIG["idle"])
        self.state_label.setText(title)
        self.state_label.setStyleSheet(f"color:{accent};")
        self.orb.set_state(state)
        self.online_label.setText("● ONLINE" if state != "offline" else "● OFFLINE")
        self.online_label.setStyleSheet(f"color:{accent if state == 'offline' else '#43E09B'};")
        self.status_rows["Reasoning"].setText(detail if state == "thinking" else "READY")
        self.status_rows["Reasoning"].setStyleSheet(f"color:{accent if state == 'thinking' else '#43E09B'};")
        self.status_rows["Microphone"].setText("CAPTURING" if state == "listening" else "ARMED")
        self.status_rows["Microphone"].setStyleSheet(f"color:{accent if state == 'listening' else '#35E6FF'};")
        self.status_rows["TTS"].setText("OUTPUT" if state == "speaking" else "READY")
        self.status_rows["TTS"].setStyleSheet(f"color:{accent if state == 'speaking' else '#43E09B'};")


    def request_freefall_task_approval(self, task: str, timeout_seconds: int = 30):
        """Ask on the Qt UI thread and return a one-use grant, or None on denial/timeout."""
        task = str(task or "").strip()
        if not task:
            return None
        state = {
            "task": task,
            "timeout": max(5, min(int(timeout_seconds), 60)),
            "event": threading.Event(),
            "grant": None,
        }
        if QThread.currentThread() == self.thread():
            self._show_freefall_task_approval(state)
        else:
            self.freefall_task_approval_requested.emit(state)
            if not state["event"].wait(state["timeout"] + 3):
                return None
        return state["grant"]

    @pyqtSlot(object)
    def _show_freefall_task_approval(self, state):
        try:
            dialog = QMessageBox(self)
            dialog.setIcon(QMessageBox.Icon.Warning)
            dialog.setWindowTitle("Tag AI — Desktop control approval")
            dialog.setText("Allow Freefall to control your desktop for this task?")
            dialog.setInformativeText(
                "Exact request:\n\n"
                + state["task"]
                + "\n\nApproving allows mouse and keyboard actions for this task. "
                "Freefall will still ask separately for actions its safety gate flags. "
                "Press Esc twice to stop Freefall immediately."
            )
            dialog.setMinimumWidth(560)
            approve = dialog.addButton("Approve this task once", QMessageBox.ButtonRole.AcceptRole)
            cancel = dialog.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
            dialog.setDefaultButton(cancel)
            dialog.setEscapeButton(cancel)
            timer = QTimer(dialog)
            timer.setSingleShot(True)
            timer.timeout.connect(dialog.reject)
            timer.start(state["timeout"] * 1000)
            dialog.exec()
            timer.stop()
            if dialog.clickedButton() is approve:
                from core.tools.freefall_approval import ApprovalGrant

                state["grant"] = ApprovalGrant(state["task"], ttl_seconds=30)
        except Exception as exc:
            print(f"[APPROVAL UI ERROR] {exc}")
            state["grant"] = None
        finally:
            state["event"].set()

    def confirm_freefall_action(self, prompt: str, timeout_seconds: int = 50) -> bool:
        """Show Freefall safety-gate prompts individually; fail closed on timeout."""
        state = {
            "prompt": str(prompt or "Freefall requests confirmation."),
            "timeout": max(5, min(int(timeout_seconds), 50)),
            "event": threading.Event(),
            "approved": False,
        }
        if QThread.currentThread() == self.thread():
            self._show_freefall_action_confirmation(state)
        else:
            self.freefall_action_confirmation_requested.emit(state)
            if not state["event"].wait(state["timeout"] + 3):
                return False
        return bool(state["approved"])

    @pyqtSlot(object)
    def _show_freefall_action_confirmation(self, state):
        try:
            dialog = QMessageBox(self)
            dialog.setIcon(QMessageBox.Icon.Warning)
            dialog.setWindowTitle("Tag AI — Confirm this desktop action")
            dialog.setText("Freefall safety gate requires your confirmation.")
            dialog.setInformativeText(
                "Requested action:\n\n"
                + state["prompt"]
                + "\n\nApprove only this action? Declining stops this action."
            )
            dialog.setMinimumWidth(560)
            approve = dialog.addButton("Approve this action", QMessageBox.ButtonRole.AcceptRole)
            cancel = dialog.addButton("Deny", QMessageBox.ButtonRole.RejectRole)
            dialog.setDefaultButton(cancel)
            dialog.setEscapeButton(cancel)
            timer = QTimer(dialog)
            timer.setSingleShot(True)
            timer.timeout.connect(dialog.reject)
            timer.start(state["timeout"] * 1000)
            dialog.exec()
            timer.stop()
            state["approved"] = dialog.clickedButton() is approve
        except Exception as exc:
            print(f"[ACTION CONFIRMATION ERROR] {exc}")
            state["approved"] = False
        finally:
            state["event"].set()

    @pyqtSlot(str, str)
    def update_status(self, text: str, state: str):
        """Backend-compatible status update entry point."""
        self._set_state(state)
        if text:
            self.state_label.setText(text.upper())


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = TagAITopOverlay()
    window.show()
    sys.exit(app.exec())
