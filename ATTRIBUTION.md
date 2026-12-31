# 3D-модель

[PS5 Controller](https://sketchfab.com/3d-models/ps5-controller-b7bb9c5102a04cb0b1966c6d02bad7d6) — [Taohid Animation](https://sketchfab.com/taohidanimation), [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/).

Файл dualsense.glb взят из [DualSense Studio](https://github.com/SafaElmali/dualsense-studio/tree/main/controller) с [атрибуцией источника](https://github.com/SafaElmali/dualsense-studio/blob/main/controller/ATTRIBUTION.md). В этой версии геометрия разделена на именованные детали и сохранены преобразования узлов. Исходный GLB из этого проекта сохранён без изменений. В демонстрации для Ubuntu добавлены рассчитанные локально тени (occlusion.bin), новые материалы, разметка кнопок, динамическое освещение, текстура сенсорной панели и анимация деталей.

Это независимая демонстрация. Она не связана с Sony Interactive Entertainment и не содержит файлов игр.

## Оформление

Контуры букв TOUCH PAD и интервалы между ними отрисованы по предоставленному видео с учётом наклона экрана. Остальные буквы для пяти заголовков дорисованы в том же стиле. Форма букв хранится в `lettering.py`, градиент и свечение рисует `artwork.py`. Сам ролик не входит в приложение.

Подсказки, кнопки и русские заголовки используют [Roboto](https://github.com/google/fonts/tree/main/ofl/roboto) © 2011 The Roboto Project Authors. Лицензия SIL Open Font License 1.1 находится в [Roboto-OFL.txt](Roboto-OFL.txt). Файл загружается на время запуска приложения.

Лопасти, обод, шарики и все эффекты создаются программно. Цвета и длительность штриха подобраны по записи тачпада. Другие примеры движений можно увидеть в [ролике о датчиках движения](https://www.youtube.com/watch?v=lo4OV-SxZkA) и в [трейлере PlayStation](https://www.youtube.com/watch?v=33zqCAJ-qrE).

## Справочные материалы

- [Обзор возможностей контроллера от Team Asobi](https://blog.playstation.com/2020/11/11/unleash-the-power-of-the-dualsense-wireless-controller-with-astros-playroom/) и [последовательность этапов](https://www.youtube.com/watch?v=Qnoosq3USL8).
- Форматы ввода и вывода приведены в [hid-playstation](https://github.com/torvalds/linux/blob/master/drivers/hid/hid-playstation.c), [dualsensectl](https://github.com/nowrep/dualsensectl) и [заметках о протоколе](https://github.com/Lelisvaldo/godot-dualsense-native/blob/main/docs/PROTOCOL.md).
- Техническое описание звука по Bluetooth — [LinuxAudio4Dualsense5](https://github.com/GeorgLegato/LinuxAudio4Dualsense5) и [VIIPER](https://github.com/DualSenseClient/VIIPER/blob/master/docs/devices/dualsense.md).
- Обработка измерений и калибровки сопоставлена с [драйвером SDL](https://github.com/libsdl-org/SDL/blob/main/src/joystick/hidapi/SDL_hidapi_ps5.c). [Обсуждение поддержки микрофона Bluetooth в ядре Linux](https://lists.openwall.net/linux-kernel/2026/10/26/1943) описывает риск ложного ввода.
