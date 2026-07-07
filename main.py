"""
Главный файл приложения.
Запуск: python main.py
"""
import sys
import ctypes

# DPI Awareness — ДО создания QApplication!
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QComboBox, QMessageBox, QSizePolicy
)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QPixmap, QImage, QIcon

from camera_worker import CameraWorker


# Тёмная тема
DARK_THEME_QSS = """
    QMainWindow, QWidget {
        background-color: #1e1e1e;
        color: #e0e0e0;
        font-family: 'Segoe UI', sans-serif;
        font-size: 10pt;
    }
    QLabel#videoLabel {
        background-color: #000000;
        border: 1px solid #333333;
        border-radius: 4px;
    }
    QPushButton {
        background-color: #2d2d30;
        color: #e0e0e0;
        border: 1px solid #3f3f46;
        border-radius: 4px;
        padding: 8px 16px;
        min-width: 100px;
    }
    QPushButton:hover {
        background-color: #3e3e42;
        border: 1px solid #0078d4;
    }
    QPushButton:pressed {
        background-color: #0078d4;
    }
    QPushButton:disabled {
        background-color: #252526;
        color: #666666;
    }
    QComboBox {
        background-color: #2d2d30;
        color: #e0e0e0;
        border: 1px solid #3f3f46;
        border-radius: 4px;
        padding: 6px 10px;
        min-width: 200px;
    }
    QComboBox:hover {
        border: 1px solid #0078d4;
    }
    QComboBox::drop-down {
        border: none;
        width: 24px;
    }
    QComboBox QAbstractItemView {
        background-color: #2d2d30;
        color: #e0e0e0;
        selection-background-color: #0078d4;
        border: 1px solid #3f3f46;
    }
"""


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Desktop Camera Viewer")
        self.setMinimumSize(800, 600)
        self.resize(1024, 768)

        self.worker = None
        self.is_fullscreen = False
        self._privacy_warned = False

        self._init_ui()
        self._connect_signals()

        QTimer.singleShot(100, self.scan_cameras)

    def _init_ui(self):
        """Создание интерфейса."""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(12, 12, 12, 12)
        main_layout.setSpacing(10)

        # --- Верхняя панель управления (сохраняем ссылку!) ---
        self.controls_widget = QWidget()
        controls_layout = QHBoxLayout(self.controls_widget)
        controls_layout.setContentsMargins(0, 0, 0, 0)
        controls_layout.setSpacing(10)

        self.camera_combo = QComboBox()
        self.camera_combo.setToolTip("Выберите камеру из списка")
        controls_layout.addWidget(self.camera_combo)

        self.btn_refresh = QPushButton("🔄 Обновить")
        self.btn_refresh.setToolTip("Пересканировать доступные камеры")
        controls_layout.addWidget(self.btn_refresh)

        controls_layout.addStretch()

        self.btn_toggle = QPushButton("▶ Старт")
        self.btn_toggle.setToolTip("Запустить или остановить видеопоток")
        controls_layout.addWidget(self.btn_toggle)

        self.btn_fullscreen = QPushButton("⛶ Полный экран")
        self.btn_fullscreen.setToolTip("Развернуть видео на весь экран (F11)")
        controls_layout.addWidget(self.btn_fullscreen)

        main_layout.addWidget(self.controls_widget)

        # --- Область видео ---
        self.video_label = QLabel()
        self.video_label.setObjectName("videoLabel")
        self.video_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.video_label.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self.video_label.setText("Видеопоток остановлен")
        self.video_label.setStyleSheet(
            "QLabel#videoLabel { color: #666666; font-size: 14pt; }"
        )
        main_layout.addWidget(self.video_label, 1)

    def _connect_signals(self):
        """Привязка обработчиков к кнопкам."""
        self.btn_refresh.clicked.connect(self.scan_cameras)
        self.btn_toggle.clicked.connect(self.toggle_capture)
        self.btn_fullscreen.clicked.connect(self.toggle_fullscreen)

    # ==================== ЛОГИКА КАМЕРЫ ====================

    def scan_cameras(self):
        """Сканирование доступных камер."""
        self.btn_refresh.setEnabled(False)
        self.btn_refresh.setText("⏳ Сканирование...")
        QApplication.processEvents()

        self.camera_combo.clear()
        found_cameras = []

        for i in range(10):
            cap = None
            try:
                cap = cv2.VideoCapture(i, cv2.CAP_DSHOW)
                if cap.isOpened():
                    camera_name = f"Камера {i}"
                    found_cameras.append((i, camera_name))
                    cap.release()
            except Exception:
                pass
            finally:
                if cap is not None:
                    try:
                        cap.release()
                    except Exception:
                        pass

        if not found_cameras:
            QMessageBox.warning(
                self,
                "Камеры не найдены",
                "Не удалось обнаружить ни одной видеокамеры.\n\n"
                "Проверьте:\n"
                "• Подключена ли камера\n"
                "• Не занята ли она другим приложением\n"
                "• Разрешён ли доступ в «Параметры → Конфиденциальность → Камера»"
            )
        else:
            for idx, name in found_cameras:
                self.camera_combo.addItem(f"{name} (индекс {idx})", idx)

        self.btn_refresh.setEnabled(True)
        self.btn_refresh.setText("🔄 Обновить")

    def toggle_capture(self):
        """Запуск или остановка захвата видео."""
        if self.worker is None or not self.worker.isRunning():
            self._start_capture()
        else:
            self._stop_capture()

    def _start_capture(self):
        """Запуск потока захвата."""
        if self.camera_combo.count() == 0:
            QMessageBox.information(
                self, "Нет камер",
                "Сначала выберите камеру из списка."
            )
            return

        camera_index = self.camera_combo.currentData()
        self.worker = CameraWorker(camera_index)
        self.worker.frame_ready.connect(self._on_frame_ready)
        self.worker.error_occurred.connect(self._on_error)
        self.worker.privacy_block_detected.connect(self._on_privacy_block)
        self.worker.finished.connect(self._on_worker_finished)
        self.worker.start()

        self.btn_toggle.setText("⏸ Стоп")
        self.video_label.setStyleSheet("")

    def _stop_capture(self):
        """Остановка потока захвата."""
        if self.worker is not None:
            self.worker.stop()
            self.worker = None
        self.btn_toggle.setText("▶ Старт")
        self.video_label.setText("Видеопоток остановлен")
        self.video_label.setStyleSheet(
            "QLabel#videoLabel { color: #666666; font-size: 14pt; }"
        )

    def _on_frame_ready(self, q_image: QImage):
        """Получен новый кадр — отображаем его."""
        pixmap = QPixmap.fromImage(q_image)
        scaled = pixmap.scaled(
            self.video_label.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )
        self.video_label.setPixmap(scaled)

    def _on_error(self, message: str):
        """Обработка ошибок от потока."""
        self._stop_capture()
        QMessageBox.critical(self, "Ошибка камеры", message)

    def _on_privacy_block(self):
        """Обработка блокировки камеры Windows."""
        if self._privacy_warned:
            return
        self._privacy_warned = True
        self._stop_capture()
        QMessageBox.warning(
            self,
            "Доступ к камере заблокирован Windows",
            "Камера открыта, но не передаёт изображение.\n\n"
            "Скорее всего, доступ заблокирован настройками конфиденциальности Windows.\n\n"
            "Как исправить:\n"
            "1. Откройте «Параметры» Windows (Win + I)\n"
            "2. Перейдите в «Конфиденциальность и безопасность» → «Камера»\n"
            "3. Включите «Доступ к камере»\n"
            "4. Включите «Разрешить классическим приложениям доступ к камере»\n"
            "5. Перезапустите приложение"
        )

    def _on_worker_finished(self):
        """Вызывается, когда поток завершился."""
        if self.btn_toggle.text() == "⏸ Стоп":
            self.btn_toggle.setText("▶ Старт")

    # ==================== ПОЛНОЭКРАННЫЙ РЕЖИМ (ИСПРАВЛЕНО!) ====================

    def toggle_fullscreen(self):
        """Переключение полноэкранного режима."""
        if self.is_fullscreen:
            # Выход из полноэкранного режима
            self.showNormal()
            self.controls_widget.show()  # Показываем панель управления
            self.btn_fullscreen.setText("⛶ Полный экран")
            self.is_fullscreen = False
        else:
            # Вход в полноэкранный режим
            self.controls_widget.hide()  # Скрываем панель управления
            self.showFullScreen()
            self.btn_fullscreen.setText("⛶ Выйти из полного экрана")
            self.is_fullscreen = True

    def keyPressEvent(self, event):
        """Горячие клавиши."""
        if event.key() == Qt.Key.Key_F11 or event.key() == Qt.Key.Key_Escape:
            if self.is_fullscreen:
                self.toggle_fullscreen()
        else:
            super().keyPressEvent(event)

    def resizeEvent(self, event):
        """При изменении размера окна перерисовываем последний кадр."""
        super().resizeEvent(event)
        if self.video_label.pixmap() is not None:
            scaled = self.video_label.pixmap().scaled(
                self.video_label.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
            self.video_label.setPixmap(scaled)

    def closeEvent(self, event):
        """Освобождение ресурсов при закрытии."""
        if self.worker is not None:
            self.worker.stop()
            self.worker.wait(2000)
        event.accept()


import cv2


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyleSheet(DARK_THEME_QSS)

    window = MainWindow()
    window.show()

    sys.exit(app.exec())