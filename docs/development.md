[← DualSense Panel](../README.md) · [Руководство](guide.md) · [GitHub Actions](https://github.com/Fomkali/DualSense-Panel/actions/workflows/tests.yml)

# Разработка

Команды выполняются из корня репозитория после установки [зависимостей Ubuntu](../README.md#установка). Запускать службу для разработки не нужно.

## Тесты

Для запуска без графического сеанса установи D-Bus и программный рендерер Mesa.

```bash
sudo apt install dbus-daemon libegl-mesa0 libgl1-mesa-dri
GIO_USE_VFS=local LIBGL_ALWAYS_SOFTWARE=1 dbus-run-session -- /usr/bin/python3 -B -m unittest -v
./scripts/test-install.sh
```

Тесты создают отдельный сеанс D-Bus и рисуют сцены через EGL. Геймпад и микрофон не нужны. Скрипт проверки установки компилирует `pulse.c`, сверяет ресурсы, проверяет ярлык и импорт модулей во временном домашнем каталоге. Вызовы `systemctl` заменены записью команд в файл.

[Рабочий процесс](../.github/workflows/tests.yml) повторяет проверки в контейнере Ubuntu 26.04 при изменениях в `main` и в запросах на слияние. Физическую отдачу, слышимость динамика и реальный микрофон нужно проверять отдельно.

## Где искать код

| Задача | Файлы |
| --- | --- |
| Обнаружение устройств и индикатор GNOME | [controller.py](../controller.py), [panel.py](../panel.py), [notifier.py](../notifier.py) |
| Протокол DualSense, звук и захват сигнала | [sense.py](../sense.py), [effects.py](../effects.py), [microphone.py](../microphone.py) |
| Окно GTK, сцены и физика | [showcase.py](../showcase.py), [demo.py](../demo.py), [kinetics.py](../kinetics.py) |
| Модель, отрисовка и шейдеры | [model.py](../model.py), [render.py](../render.py), [controller.frag](../controller.frag), [shaders](../shaders) |
| Интерфейс и заголовки | [ui.py](../ui.py), [artwork.py](../artwork.py), [lettering.py](../lettering.py) |

## Экспорт кадров и видео

[preview_demo.py](../preview_demo.py) воспроизводит заранее заданные движения и синтезирует тестовый сигнал микрофона в памяти. Для PNG нужен Pillow. Для MP4 нужен также FFmpeg с libx264.

```bash
sudo apt install python3-pil ffmpeg
/usr/bin/python3 -B preview_demo.py --out preview
```

Для 30-секундного видео без звука с частотой 60 кадров/с выполни следующую команду. Она также сохраняет кадры сцен.

```bash
/usr/bin/python3 -B preview_demo.py --video --width 1920 --out preview
```

Результат появится в `preview/DualSense-preview.mp4`. Доступные значения ширины — 1280, 1600 и 1920 пикселей. [Готовые видео и контрольные суммы](https://github.com/Fomkali/DualSense-Panel/releases/tag/demo-video)
