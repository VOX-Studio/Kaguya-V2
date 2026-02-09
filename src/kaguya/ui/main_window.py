"""Main UI window for Kaguya chat."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QSignalBlocker, Qt, Signal
from PySide6.QtGui import QCloseEvent, QKeyEvent
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QSlider,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from kaguya.ui.controller import UIController
from kaguya.ui.hotkeys import HotkeyActions, install_hotkeys
from kaguya.ui.models import AppState
from kaguya.ui.widgets.chat_view import ChatView
from kaguya.ui.widgets.settings_dialog import SettingsDialog
from kaguya.ui.widgets.status_bar import StatusBarWidget

MAX_LOG_LINES = 10
PTT_KEY = Qt.Key_F8


class ComposerTextEdit(QTextEdit):
    """Text composer with Enter-to-send behavior."""

    submit_requested = Signal()

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            if event.modifiers() & Qt.ShiftModifier:
                super().keyPressEvent(event)
                return
            if event.modifiers() & Qt.ControlModifier:
                event.ignore()
                return
            self.submit_requested.emit()
            event.accept()
            return
        super().keyPressEvent(event)


class MainWindow(QMainWindow):
    """Top-level application window."""

    def __init__(self, controller: UIController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.controller = controller
        self._shortcuts = []
        self._ptt_key_down = False

        self.setWindowTitle("Kaguya")
        self.resize(1240, 820)
        self.setMinimumSize(980, 680)

        self._build_ui()
        self._bind_controller()
        self._install_shortcuts()

        self.controller.log_added.emit("UI initialized")
        self.controller.log_added.emit(
            "Shortcuts: Ctrl+Enter send, Esc stop audio, Ctrl+M/Ctrl+T mute, Ctrl+1/Ctrl+2 modes"
        )
        self._on_input_devices_changed(self.controller.input_devices)
        self._on_state_changed(self.controller.state)

    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)

        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(14, 14, 14, 14)
        root_layout.setSpacing(14)

        main_column = QVBoxLayout()
        main_column.setSpacing(12)
        root_layout.addLayout(main_column, 1)

        header = QFrame()
        header.setObjectName("headerFrame")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(16, 12, 16, 12)

        title = QLabel("Kaguya")
        title.setObjectName("titleLabel")
        self.status_widget = StatusBarWidget()

        header_layout.addWidget(title)
        header_layout.addStretch(1)
        header_layout.addWidget(self.status_widget)
        main_column.addWidget(header)

        self.chat_view = ChatView()
        main_column.addWidget(self.chat_view, 1)

        composer_row = QHBoxLayout()
        composer_row.setSpacing(10)
        self.composer = ComposerTextEdit()
        self.composer.setObjectName("composer")
        self.composer.setPlaceholderText("Type your message here...")
        self.composer.setFixedHeight(96)

        self.send_button = QPushButton("Send")
        self.send_button.setObjectName("sendButton")
        self.send_button.setFixedHeight(96)
        self.send_button.setMinimumWidth(124)

        composer_row.addWidget(self.composer, 1)
        composer_row.addWidget(self.send_button, 0)
        main_column.addLayout(composer_row)

        footer = QFrame()
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(0, 0, 0, 0)
        footer_layout.setSpacing(8)

        self.start_button = QPushButton("Start")
        self.stop_button = QPushButton("Stop")
        self.play_test_tone_button = QPushButton("Play Test Tone")
        self.stop_audio_button = QPushButton("Stop Audio")
        self.mute_mic_button = QPushButton("Mute Mic")
        self.mute_tts_button = QPushButton("Mute TTS")
        self.settings_button = QPushButton("Settings")
        self.mode_combo = QComboBox()

        self.mute_mic_button.setCheckable(True)
        self.mute_tts_button.setCheckable(True)
        self.mode_combo.addItem("Realtime", "realtime")
        self.mode_combo.addItem("Quality", "quality")

        footer_layout.addWidget(self.start_button)
        footer_layout.addWidget(self.stop_button)
        footer_layout.addSpacing(6)
        footer_layout.addWidget(self.play_test_tone_button)
        footer_layout.addWidget(self.stop_audio_button)
        footer_layout.addWidget(self.mute_mic_button)
        footer_layout.addWidget(self.mute_tts_button)
        footer_layout.addStretch(1)
        footer_layout.addWidget(QLabel("Mode"))
        footer_layout.addWidget(self.mode_combo)
        footer_layout.addWidget(self.settings_button)
        main_column.addWidget(footer)

        side_column = QVBoxLayout()
        side_column.setSpacing(12)
        root_layout.addLayout(side_column, 0)

        mic_group = QGroupBox("Microphone")
        mic_layout = QVBoxLayout(mic_group)
        mic_layout.setContentsMargins(10, 12, 10, 10)
        mic_layout.setSpacing(8)

        mic_mode_row = QHBoxLayout()
        mic_mode_row.setSpacing(6)
        mic_mode_row.addWidget(QLabel("Capture"))
        self.input_mode_combo = QComboBox()
        self.input_mode_combo.addItem("VAD Auto", "vad_auto")
        self.input_mode_combo.addItem("Push-To-Talk", "ptt")
        mic_mode_row.addWidget(self.input_mode_combo, 1)
        mic_layout.addLayout(mic_mode_row)

        mic_device_row = QHBoxLayout()
        mic_device_row.setSpacing(6)
        mic_device_row.addWidget(QLabel("Input"))
        self.input_device_combo = QComboBox()
        self.input_device_combo.addItem("Default System Device", -1)
        mic_device_row.addWidget(self.input_device_combo, 1)
        self.refresh_devices_button = QPushButton("Refresh")
        mic_device_row.addWidget(self.refresh_devices_button)
        mic_layout.addLayout(mic_device_row)

        self.vad_calibrate_button = QPushButton("Calibrate VAD")
        mic_layout.addWidget(self.vad_calibrate_button)

        self.mic_level_bar = QProgressBar()
        self.mic_level_bar.setRange(0, 100)
        self.mic_level_bar.setValue(0)
        self.mic_level_bar.setTextVisible(False)
        self.mic_level_bar.setObjectName("micLevelBar")
        mic_layout.addWidget(self.mic_level_bar)

        self.ptt_hint_label = QLabel("PTT key: hold F8 while speaking")
        self.ptt_hint_label.setObjectName("subtleLabel")
        mic_layout.addWidget(self.ptt_hint_label)
        side_column.addWidget(mic_group)

        voice_group = QGroupBox("Voice")
        voice_layout = QVBoxLayout(voice_group)
        voice_layout.setContentsMargins(10, 12, 10, 10)
        voice_layout.setSpacing(8)

        voice_style_row = QHBoxLayout()
        voice_style_row.setSpacing(6)
        voice_style_row.addWidget(QLabel("Style"))
        self.voice_style_combo = QComboBox()
        for style_name in self.controller.voice_styles:
            self.voice_style_combo.addItem(style_name.capitalize(), style_name)
        voice_style_row.addWidget(self.voice_style_combo, 1)
        voice_layout.addLayout(voice_style_row)

        intensity_top = QHBoxLayout()
        intensity_top.setSpacing(6)
        intensity_top.addWidget(QLabel("Intensity"))
        self.voice_intensity_value = QLabel("")
        intensity_top.addStretch(1)
        intensity_top.addWidget(self.voice_intensity_value)
        voice_layout.addLayout(intensity_top)

        self.voice_intensity_slider = QSlider(Qt.Horizontal)
        self.voice_intensity_slider.setRange(0, 100)
        self.voice_intensity_slider.setSingleStep(1)
        self.voice_intensity_slider.setPageStep(5)
        self.voice_intensity_slider.setValue(int(self.controller.state.voice_intensity * 100))
        voice_layout.addWidget(self.voice_intensity_slider)
        self._set_intensity_label(self.controller.state.voice_intensity)

        voice_buttons = QHBoxLayout()
        voice_buttons.setSpacing(8)
        self.voice_test_button = QPushButton("Test Voice")
        self.voice_bench_button = QPushButton("Run Bench")
        voice_buttons.addWidget(self.voice_test_button, 1)
        voice_buttons.addWidget(self.voice_bench_button, 1)
        voice_layout.addLayout(voice_buttons)
        side_column.addWidget(voice_group)

        logs_group = QGroupBox("Logs")
        logs_layout = QVBoxLayout(logs_group)
        logs_layout.setContentsMargins(10, 12, 10, 10)
        logs_layout.setSpacing(8)

        self.logs_list = QListWidget()
        self.logs_list.setObjectName("logsList")
        logs_layout.addWidget(self.logs_list)

        logs_group.setMinimumWidth(300)
        logs_group.setMaximumWidth(380)
        side_column.addWidget(logs_group, 1)

    def _bind_controller(self) -> None:
        self.composer.submit_requested.connect(self._on_send_requested)
        self.send_button.clicked.connect(self._on_send_requested)

        self.start_button.clicked.connect(self.controller.start)
        self.stop_button.clicked.connect(self._on_stop_pressed)
        self.play_test_tone_button.clicked.connect(self.controller.play_test_tone)
        self.stop_audio_button.clicked.connect(self._on_stop_audio_requested)
        self.mute_mic_button.clicked.connect(self.controller.toggle_mic_mute)
        self.mute_tts_button.clicked.connect(self.controller.toggle_tts_mute)
        self.mode_combo.currentIndexChanged.connect(self._on_mode_changed)
        self.settings_button.clicked.connect(self._open_settings)
        self.voice_style_combo.currentIndexChanged.connect(self._on_voice_style_changed)
        self.voice_intensity_slider.valueChanged.connect(self._on_voice_intensity_changed)
        self.voice_test_button.clicked.connect(self.controller.test_voice)
        self.voice_bench_button.clicked.connect(self.controller.run_voice_bench)
        self.input_mode_combo.currentIndexChanged.connect(self._on_input_mode_changed)
        self.input_device_combo.currentIndexChanged.connect(self._on_input_device_changed)
        self.refresh_devices_button.clicked.connect(self._on_refresh_devices_requested)
        self.vad_calibrate_button.clicked.connect(self.controller.calibrate_vad)

        self.controller.message_added.connect(self.chat_view.add_message)
        self.controller.draft_changed.connect(self.chat_view.set_draft_text)
        self.controller.mic_level_changed.connect(self._on_mic_level_changed)
        self.controller.input_devices_changed.connect(self._on_input_devices_changed)
        self.controller.state_changed.connect(self._on_state_changed)
        self.controller.log_added.connect(self._append_log)

    def _install_shortcuts(self) -> None:
        self._shortcuts = install_hotkeys(
            self,
            HotkeyActions(
                send=self._on_send_requested,
                stop_audio=self._on_stop_audio_requested,
                toggle_mic=self.controller.toggle_mic_mute,
                toggle_tts=self.controller.toggle_tts_mute,
                set_realtime=lambda: self.controller.set_mode("realtime"),
                set_quality=lambda: self.controller.set_mode("quality"),
            ),
        )

    def _on_send_requested(self) -> None:
        text = self.composer.toPlainText()
        if not text.strip():
            return
        self.controller.submit_user_text(text)
        self.composer.clear()
        self.composer.setFocus()

    def _on_stop_pressed(self) -> None:
        self.controller.stop()

    def _on_stop_audio_requested(self) -> None:
        self.controller.stop_audio()

    def _on_mode_changed(self, index: int) -> None:
        mode = self.mode_combo.itemData(index)
        if isinstance(mode, str):
            self.controller.set_mode(mode)

    def _on_input_mode_changed(self, index: int) -> None:
        mode = self.input_mode_combo.itemData(index)
        if isinstance(mode, str):
            self.controller.set_input_mode(mode)

    def _on_input_device_changed(self, index: int) -> None:
        data = self.input_device_combo.itemData(index)
        if isinstance(data, int):
            self.controller.set_input_device(None if data < 0 else data)

    def _on_refresh_devices_requested(self) -> None:
        self.controller.refresh_input_devices()

    def _on_voice_style_changed(self, index: int) -> None:
        style = self.voice_style_combo.itemData(index)
        if isinstance(style, str):
            self.controller.set_voice_style(style)

    def _on_voice_intensity_changed(self, value: int) -> None:
        intensity = max(0.0, min(1.0, value / 100.0))
        self._set_intensity_label(intensity)
        self.controller.set_voice_intensity(intensity)

    def _set_intensity_label(self, intensity: float) -> None:
        self.voice_intensity_value.setText(f"{intensity:.2f}")

    def _on_state_changed(self, state: AppState) -> None:
        self.status_widget.set_status(state.status)
        self._on_mic_level_changed(state.mic_level)

        mic_blocker = QSignalBlocker(self.mute_mic_button)
        self.mute_mic_button.setChecked(state.muted_mic)
        del mic_blocker

        tts_blocker = QSignalBlocker(self.mute_tts_button)
        self.mute_tts_button.setChecked(state.muted_tts)
        del tts_blocker

        mode_index = self.mode_combo.findData(state.mode)
        if mode_index >= 0 and mode_index != self.mode_combo.currentIndex():
            combo_blocker = QSignalBlocker(self.mode_combo)
            self.mode_combo.setCurrentIndex(mode_index)
            del combo_blocker

        input_mode_index = self.input_mode_combo.findData(state.input_mode)
        if (
            input_mode_index >= 0
            and input_mode_index != self.input_mode_combo.currentIndex()
        ):
            input_mode_blocker = QSignalBlocker(self.input_mode_combo)
            self.input_mode_combo.setCurrentIndex(input_mode_index)
            del input_mode_blocker

        selected_device_data = (
            -1 if state.input_device_index is None else int(state.input_device_index)
        )
        device_index = self.input_device_combo.findData(selected_device_data)
        if device_index >= 0 and device_index != self.input_device_combo.currentIndex():
            device_blocker = QSignalBlocker(self.input_device_combo)
            self.input_device_combo.setCurrentIndex(device_index)
            del device_blocker

        style_index = self.voice_style_combo.findData(state.voice_style)
        if style_index >= 0 and style_index != self.voice_style_combo.currentIndex():
            style_blocker = QSignalBlocker(self.voice_style_combo)
            self.voice_style_combo.setCurrentIndex(style_index)
            del style_blocker

        slider_value = int(max(0.0, min(1.0, state.voice_intensity)) * 100)
        if slider_value != self.voice_intensity_slider.value():
            slider_blocker = QSignalBlocker(self.voice_intensity_slider)
            self.voice_intensity_slider.setValue(slider_value)
            del slider_blocker
        self._set_intensity_label(state.voice_intensity)

    def _on_mic_level_changed(self, level: float) -> None:
        value = int(max(0.0, min(1.0, level)) * 100.0)
        self.mic_level_bar.setValue(value)

    def _on_input_devices_changed(self, devices: object) -> None:
        if isinstance(devices, tuple):
            sequence = devices
        elif isinstance(devices, list):
            sequence = tuple(devices)
        else:
            sequence = tuple()
        blocker = QSignalBlocker(self.input_device_combo)
        self.input_device_combo.clear()
        self.input_device_combo.addItem("Default System Device", -1)
        for device in sequence:
            name = device.name
            if device.is_default:
                name = f"{name} (Default)"
            self.input_device_combo.addItem(name, int(device.index))
        del blocker
        if not sequence:
            self.input_device_combo.addItem("No input device detected", -2)
            self.input_device_combo.setCurrentIndex(1)
            self.input_device_combo.setEnabled(False)
            return
        self.input_device_combo.setEnabled(True)

    def _append_log(self, line: str) -> None:
        timestamped = f"{datetime.now().strftime('%H:%M:%S')} | {line}"
        self.logs_list.addItem(timestamped)
        while self.logs_list.count() > MAX_LOG_LINES:
            self.logs_list.takeItem(0)
        self.logs_list.scrollToBottom()

    def _open_settings(self) -> None:
        dialog = SettingsDialog(self)
        dialog.exec()

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.key() == PTT_KEY and not event.isAutoRepeat():
            if not self._ptt_key_down:
                self._ptt_key_down = True
                self.controller.ptt_press()
            event.accept()
            return
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.key() == PTT_KEY and not event.isAutoRepeat():
            if self._ptt_key_down:
                self._ptt_key_down = False
                self.controller.ptt_release()
            event.accept()
            return
        super().keyReleaseEvent(event)

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        self.controller.shutdown()
        super().closeEvent(event)
