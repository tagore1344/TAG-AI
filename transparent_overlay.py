# transparent_overlay.py
# Tag AI desktop HUD aligned with the Figma control-center design.
# Keeps the existing update_status(text, state) interface used by the backend.

import math
import sys
import threading

from PyQt6.QtCore import Qt, QTimer, QThread, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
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
        shell = QFrame()
        shell.setObjectName("Shell")
        shell.setStyleSheet(
            "QFrame#Shell { background: rgba(10,13,18,205); border: 1px solid rgba(74,92,118,170); border-radius: 22px; }"
            "QFrame#Panel { background: rgba(17,23,34,182); border: 1px solid rgba(74,92,118,135); border-radius: 16px; }"
            "QFrame#SubPanel { background: rgba(21,28,40,158); border: 1px solid rgba(74,92,118,120); border-radius: 13px; }"
            "QLabel { color: #F4F7FB; }"
            "QLabel[muted=\"true\"] { color: #8E9AAF; }"
        )
        self.setCentralWidget(shell)

        root = QHBoxLayout(shell)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(14)

        sidebar = QFrame()
        sidebar.setObjectName("Panel")
        sidebar.setFixedWidth(200)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(18, 18, 18, 18)
        side.setSpacing(8)

        brand = QLabel("Tag AI")
        brand.setFont(QFont("Inter", 28, QFont.Weight.Bold))
        side.addWidget(brand)
        subtitle = QLabel("AUTONOMOUS AI")
        subtitle.setStyleSheet("color:#35E6FF;")
        subtitle.setFont(QFont("Inter", 9, QFont.Weight.DemiBold))
        side.addWidget(subtitle)
        side.addSpacing(20)

        self.nav_buttons = {}
        for name in ("OVERVIEW", "CONVERSATION", "MEMORY", "TASKS", "VOICE", "SETTINGS"):
            item = QPushButton(name)
            item.setCheckable(True)
            item.setChecked(name == "OVERVIEW")
            item.setFont(QFont("Inter", 9, QFont.Weight.DemiBold))
            item.clicked.connect(lambda checked=False, page=name: self.open_section(page))
            side.addWidget(item)
            self.nav_buttons[name] = item

        side.addStretch()
        system = QFrame()
        system.setObjectName("SubPanel")
        system_layout = QVBoxLayout(system)
        system_layout.setContentsMargins(12, 12, 12, 12)
        lbl = QLabel("SYSTEM")
        lbl.setProperty("muted", True)
        lbl.setFont(QFont("Inter", 8, QFont.Weight.DemiBold))
        system_layout.addWidget(lbl)
        self.online_label = QLabel("● ONLINE")
        self.online_label.setStyleSheet("color:#43E09B;")
        self.online_label.setFont(QFont("Inter", 9, QFont.Weight.DemiBold))
        system_layout.addWidget(self.online_label)
        detail = QLabel("Local model + tools")
        detail.setProperty("muted", True)
        detail.setFont(QFont("Inter", 8))
        system_layout.addWidget(detail)
        side.addWidget(system)
        root.addWidget(sidebar)

        content = QVBoxLayout()
        content.setSpacing(12)
        title_row = QHBoxLayout()
        title_box = QVBoxLayout()
        title = QLabel("Control Center")
        title.setFont(QFont("Inter", 24, QFont.Weight.DemiBold))
        ready = QLabel("Tag AI is ready")
        ready.setProperty("muted", True)
        ready.setFont(QFont("Inter", 9))
        title_box.addWidget(title)
        title_box.addWidget(ready)
        title_row.addLayout(title_box)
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
        for metric in ("CPU 23%", "RAM 41%", "MODEL LOCAL"):
            metric_label = QLabel(metric)
            metric_label.setFont(QFont("Inter", 8, QFont.Weight.DemiBold))
            metric_label.setStyleSheet("color:#8E9AAF; padding-left:12px;")
            title_row.addWidget(metric_label)
        content.addLayout(title_row)

        center_row = QHBoxLayout()
        center_row.setSpacing(12)

        session = QFrame()
        session.setObjectName("Panel")
        session_layout = QVBoxLayout(session)
        session_layout.setContentsMargins(20, 18, 20, 16)

        live = QLabel("LIVE SESSION")
        live.setProperty("muted", True)
        live.setFont(QFont("Inter", 8, QFont.Weight.DemiBold))
        session_layout.addWidget(live)
        user = QLabel("Tell me what is running right now.")
        user.setFont(QFont("Inter", 13, QFont.Weight.DemiBold))
        session_layout.addWidget(user)
        meta = QLabel("YOU  •  LIVE")
        meta.setProperty("muted", True)
        meta.setFont(QFont("Inter", 8))
        session_layout.addWidget(meta)

        response = QFrame()
        response.setObjectName("SubPanel")
        response_layout = QVBoxLayout(response)
        response_layout.setContentsMargins(14, 12, 14, 12)
        tag_label = QLabel("Tag AI")
        tag_label.setStyleSheet("color:#35E6FF;")
        tag_label.setFont(QFont("Inter", 9, QFont.Weight.Bold))
        response_layout.addWidget(tag_label)
        self.response_text = QLabel("Core systems are online. Memory, voice, tools, and the reasoning loop are ready.")
        self.response_text.setWordWrap(True)
        self.response_text.setFont(QFont("Inter", 10))
        response_layout.addWidget(self.response_text)
        verified = QLabel("LOCAL RESPONSE  •  VERIFIED")
        verified.setStyleSheet("color:#43E09B;")
        verified.setFont(QFont("Inter", 8, QFont.Weight.DemiBold))
        response_layout.addWidget(verified)
        session_layout.addWidget(response)
        session_layout.addStretch()

        self.orb = OrbWidget()
        session_layout.addWidget(self.orb, 0, Qt.AlignmentFlag.AlignCenter)
        self.state_label = QLabel("READY")
        self.state_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.state_label.setFont(QFont("Inter", 11, QFont.Weight.Bold))
        session_layout.addWidget(self.state_label)
        hint = QLabel("Press Space to talk")
        hint.setProperty("muted", True)
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint.setFont(QFont("Inter", 8))
        session_layout.addWidget(hint)
        center_row.addWidget(session, 3)

        runtime = QFrame()
        runtime.setObjectName("Panel")
        runtime_layout = QVBoxLayout(runtime)
        runtime_layout.setContentsMargins(18, 18, 18, 18)
        runtime_title = QLabel("RUNTIME")
        runtime_title.setProperty("muted", True)
        runtime_title.setFont(QFont("Inter", 8, QFont.Weight.DemiBold))
        runtime_layout.addWidget(runtime_title)

        self.status_rows = {}
        stats = [
            ("Reasoning", "READY", "#43E09B"),
            ("Memory", "ACTIVE", "#43E09B"),
            ("Microphone", "ARMED", "#35E6FF"),
            ("TTS", "READY", "#43E09B"),
            ("Tools", "LOADED", "#35E6FF"),
        ]
        for name, value, color in stats:
            row = QHBoxLayout()
            left = QLabel(name)
            left.setFont(QFont("Inter", 9, QFont.Weight.DemiBold))
            right = QLabel(value)
            right.setAlignment(Qt.AlignmentFlag.AlignRight)
            right.setFont(QFont("Inter", 8, QFont.Weight.DemiBold))
            right.setStyleSheet(f"color:{color};")
            row.addWidget(left)
            row.addStretch()
            row.addWidget(right)
            runtime_layout.addLayout(row)
            self.status_rows[name] = right

        runtime_layout.addStretch()
        next_box = QFrame()
        next_box.setObjectName("SubPanel")
        next_layout = QVBoxLayout(next_box)
        next_layout.setContentsMargins(12, 10, 12, 10)
        nt = QLabel("NEXT TASK")
        nt.setProperty("muted", True)
        nt.setFont(QFont("Inter", 8, QFont.Weight.DemiBold))
        nv = QLabel("Awaiting command")
        nv.setFont(QFont("Inter", 9, QFont.Weight.DemiBold))
        next_layout.addWidget(nt)
        next_layout.addWidget(nv)
        runtime_layout.addWidget(next_box)
        center_row.addWidget(runtime, 1)
        content.addLayout(center_row, 1)

        command = QFrame()
        command.setObjectName("Panel")
        command_layout = QHBoxLayout(command)
        command_layout.setContentsMargins(14, 11, 14, 11)
        command_title = QLabel("COMMAND")
        command_title.setProperty("muted", True)
        command_title.setFont(QFont("Inter", 8, QFont.Weight.DemiBold))
        command_layout.addWidget(command_title)
        command_layout.addSpacing(12)
        self.command_input = QLineEdit()
        self.command_input.setPlaceholderText("Ask Tag AI anything…")
        self.command_input.returnPressed.connect(self.prompt_command)
        command_layout.addWidget(self.command_input, 1)
        self.mic_button = QPushButton("MIC")
        self.mic_button.clicked.connect(self.toggle_microphone)
        self.go_button = QPushButton("GO")
        self.go_button.clicked.connect(self.prompt_command)
        command_layout.addWidget(self.mic_button)
        command_layout.addSpacing(8)
        command_layout.addWidget(self.go_button)
        content.addWidget(command)
        root.addLayout(content, 1)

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

    def prompt_command(self):
        text = self.command_input.text().strip()
        if not text:
            self.command_input.setFocus()
            return
        if self.backend is None:
            self.update_status("ASSISTANT BACKEND NOT CONNECTED", "offline")
            return

        self.command_input.clear()
        self.command_input.setPlaceholderText("Sending command…")
        self.go_button.setEnabled(False)

        def run_command():
            try:
                self.backend.process_command(text)
            except Exception as exc:
                print(f"[UI COMMAND ERROR] {exc}")
            finally:
                self.command_finished.emit()

        import threading
        threading.Thread(target=run_command, daemon=True).start()
        self.update_status("PROCESSING COMMAND", "thinking")

    @pyqtSlot()
    def _command_finished(self):
        self.command_input.setPlaceholderText("Ask Tag AI anything…")
        self.go_button.setEnabled(True)
        self.command_input.setFocus()

    def toggle_microphone(self):
        if not self.backend:
            QMessageBox.warning(self, "Tag AI", "Assistant backend is not connected.")
            return
        try:
            enabled = self.backend.toggle_voice()
            self.mic_button.setText("MIC ON" if enabled else "MIC OFF")
        except Exception as exc:
            QMessageBox.warning(self, "Voice control", str(exc))

    def _set_state(self, state: str):
        title, detail, accent = self.STATE_CONFIG.get(state, self.STATE_CONFIG["idle"])
        self.state_label.setText(title)
        self.state_label.setStyleSheet(f"color:{accent};")
        self.orb.set_state(state)
        self.online_label.setText("● ONLINE" if state != "offline" else "● OFFLINE")
        self.online_label.setStyleSheet(f"color:{accent if state == 'offline' else '#43E09B'};")
        self.mic_button.setStyleSheet(f"color:{accent}; border:1px solid {accent};")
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
