"""
Модуль захвата видео в отдельном потоке.
Критически важно: чтение кадров из OpenCV вынесено в QThread,
чтобы главный поток (GUI) не зависал.
"""
import cv2
from PyQt6.QtCore import QThread, pyqtSignal, QMutex, QMutexLocker
from PyQt6.QtGui import QImage


class CameraWorker(QThread):
    """
    Рабочий поток для чтения кадров с камеры.
    Передаёт кадры в GUI через pyqtSignal.
    """
    # Сигнал отправки кадра в GUI ( QImage )
    frame_ready = pyqtSignal(QImage)
    # Сигнал об ошибке (например, камера отключилась)
    error_occurred = pyqtSignal(str)
    # Сигнал, что камера открыта, но не отдаёт кадры (проблема Privacy Settings Windows)
    privacy_block_detected = pyqtSignal()

    def __init__(self, camera_index: int = 0, parent=None):
        super().__init__(parent)
        self.camera_index = camera_index
        self.cap = None
        self._running = False
        self._mutex = QMutex()

    def run(self):
        """Основной цикл потока. Запускается вызовом worker.start()."""
        # Используем DirectShow — самый стабильный бэкенд для Windows
        self.cap = cv2.VideoCapture(self.camera_index, cv2.CAP_DSHOW)

        if not self.cap.isOpened():
            self.error_occurred.emit(
                f"Не удалось открыть камеру с индексом {self.camera_index}.\n"
                "Возможно, она занята другим приложением."
            )
            return

        # Опционально: задаём разрешение по умолчанию (можно менять)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

        # Счётчик подряд идущих неудачных чтений
        fail_counter = 0

        with QMutexLocker(self._mutex):
            self._running = True

        while True:
            with QMutexLocker(self._mutex):
                if not self._running:
                    break

            ret, frame = self.cap.read()

            if not ret:
                fail_counter += 1
                # Если 30 кадров подряд не прочитались — камера отключилась
                # или заблокирована настройками конфиденциальности Windows
                if fail_counter >= 30:
                    # Проверяем, открыта ли камера формально
                    if self.cap.isOpened():
                        self.privacy_block_detected.emit()
                    else:
                        self.error_occurred.emit(
                            "Камера была отключена во время работы.\n"
                            "Проверьте USB-подключение."
                        )
                    break
                self.msleep(10)
                continue

            fail_counter = 0
            self._process_and_emit_frame(frame)

        self._release_camera()

    def _process_and_emit_frame(self, frame):
        """Конвертация BGR -> RGB и отправка QImage в GUI."""
        # OpenCV читает в BGR, Qt ожидает RGB
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

        h, w, ch = rgb_frame.shape
        bytes_per_line = ch * w

        # Создаём QImage из сырых данных
        q_image = QImage(
            rgb_frame.data, w, h, bytes_per_line, QImage.Format.Format_RGB888
        ).copy()  # .copy() критичен, иначе данные могут быть перезаписаны

        self.frame_ready.emit(q_image)

    def stop(self):
        """Корректная остановка потока."""
        with QMutexLocker(self._mutex):
            self._running = False
        self.wait(2000)  # Ждём завершения потока максимум 2 секунды

    def _release_camera(self):
        """Освобождение ресурсов камеры. Важно для Windows!"""
        if self.cap is not None:
            self.cap.release()
            self.cap = None

    def change_camera(self, new_index: int):
        """Смена камеры на лету."""
        self.stop()
        self.camera_index = new_index
        self.start()