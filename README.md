# Desktop Camera Viewer
Десктопное приложение для Windows, которое захватывает видеопоток с любого видеоисточника (веб-камера, карта захвата, виртуальная камера) и выводит его в окно приложения.
## Возможности
  * Автоматический поиск всех доступных камер
  * Многопоточная архитектура, интерфейс не зависает
  * Полноэкранный режим (кнопка или F11)
  * Автомасштабирование видео с сохранением пропорций
  * Тёмная тема интерфейса
  * Обработка блокировки камеры настройками конфиденциальности Windows
  * Использование DirectShow для стабильного захвата видео
  * Поддержка DPI для чёткого отображения на мониторах с высоким разрешением
## Стек технологий
  * Python 3.10+
  * PyQt6 — графический интерфейс
  * OpenCV — захват видео
  * DirectShow (cv2.CAP_DSHOW) — бэкенд для работы с камерами в Windows
  * PyInstaller — сборка в .exe
## Запуск из исходного кода
### Клонируйте репозиторий:
```python
git clone https://github.com/skobkaL/desktopcameraappnotforyou.git
cd desktopcameraappnotforyou
```
### Создайте виртуальное окружение:
```python
python -m venv venv
venv\Scripts\activate
```
### Установите зависимости:
```python
pip install -r requirements.txt
```
### Запустите приложение:
```
python main.py
```
### Можно скачать приложение: 
[тут](https://github.com/skobkaL/desktopcameraappnotforyou/releases/tag/v1.0.0 "https://github.com/skobkaL/desktopcameraappnotforyou/releases/tag/v1.0.0")
