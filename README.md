<h1 align="center">DualSense Panel</h1>
<p align="center">
  <strong>Заряд геймпада в панели GNOME и пять интерактивных 3D-сцен для Ubuntu</strong>
</p>
<p align="center">
  <a href="https://github.com/Fomkali/DualSense-Panel/actions/workflows/tests.yml"><img alt="Тесты на Ubuntu" src="https://github.com/Fomkali/DualSense-Panel/actions/workflows/tests.yml/badge.svg?branch=main"></a>
  <a href="#установка"><img alt="Ubuntu 26.04" src="https://img.shields.io/badge/Ubuntu-26.04-E95420?logo=ubuntu&amp;logoColor=white"></a>
  <a href="docs/guide.md#подключение"><img alt="USB и Bluetooth" src="https://img.shields.io/badge/USB_+_Bluetooth-2148ad?logo=bluetooth&amp;logoColor=white"></a>
</p>
<p align="center">
  <a href="#установка">Установка</a> ·
  <a href="#пять-сцен">Сцены</a> ·
  <a href="docs/guide.md">Управление и помощь</a> ·
  <a href="docs/development.md">Разработка</a> ·
  <a href="docs/README.en.md">English</a>
</p>

<p align="center">
  <a href="https://github.com/Fomkali/DualSense-Panel/releases/tag/demo-video">
    <picture>
      <source media="(prefers-reduced-motion: reduce)" srcset="preview-touch.png">
      <img width="100%" src="docs/showcase.webp" alt="Волна вибрации, струи под рукоятками, рисунок на тачпаде, наклоны геймпада и турбина">
    </picture>
  </a>
</p>
<p align="center">
  <b>Скачать видео</b> &nbsp;·&nbsp;
  <a href="https://github.com/Fomkali/DualSense-Panel/releases/download/demo-video/DualSense-preview.mp4">1080p / 60 FPS</a> &nbsp;·&nbsp;
  <a href="https://github.com/Fomkali/DualSense-Panel/releases/download/demo-video/DualSense-demo-720p.mp4">720p / 30 FPS</a>
  <br><sub>30 секунд без звука. Движения и сигнал микрофона в ролике смоделированы.</sub>
</p>

Подключи DualSense по USB или Bluetooth. Если драйвер сообщает заряд, в верхней панели появится процент. При разряде до **15%** придёт уведомление. В меню геймпада можно проверить вибрацию двумя короткими импульсами, открыть настройки Bluetooth или запустить 3D-демонстрацию.

## Установка

Для **Ubuntu 26.04 с GNOME** нужны Ubuntu AppIndicators и OpenGL 3.3. Установи зависимости и скачай последнюю версию проекта.

```bash
sudo apt update
sudo apt install git build-essential python3-gi python3-cairo python3-numpy \
  python3-moderngl python3-glcontext gir1.2-glib-2.0 gir1.2-gtk-4.0 \
  gir1.2-dbusmenu-glib-0.4 libfontconfig1 libgl1 libegl1 libopus0 pipewire-bin
git clone --depth 1 https://github.com/Fomkali/DualSense-Panel.git
cd DualSense-Panel
```

**Хочешь сначала попробовать?** Открой тачпад в окне и нарисуй что-нибудь мышью. Можно без геймпада и без установки службы.

```bash
/usr/bin/python3 -B showcase.py --windowed --stage 3
```

**Чтобы добавить индикатор в панель**, выполни в каталоге проекта от своего пользователя.

```bash
./install.sh
```

Установщик включает автозапуск для текущего пользователя. Нажми на значок геймпада → **Демонстрация DualSense**. [Проверить службу или отключить автозапуск →](docs/guide.md#служба)

## Пять сцен

| Выбор | Сцена | Что попробовать |
| :---: | --- | --- |
| **1** | Вибрация | Почувствуй волну в рукоятках. Нажми △, чтобы повторить. |
| **2** | Адаптивные курки | Плавно выжимай L2 и R2. У каждого двигателя своя тяга. |
| **3** | Тачпад | Рисуй двумя пальцами или мышью. Нажатие на панель сотрёт рисунок. |
| **4** | Движение | Перекатывай шарики наклоном геймпада. Нажми △ для калибровки. |
| **5** | Микрофон | Выбери вход кнопкой R1 и включи его кнопкой △. Удерживай R2 для проверки самой турбины. |

**✕** / `Enter` — дальше · **○** / `Backspace` — назад · **△** / `Пробел` — действие · `Esc` — выход

> [!NOTE]
> **Реакция микрофона на голос пока не подтверждена.** Шкала и турбина могут не реагировать на голос. При подключении по Bluetooth используется микрофон компьютера. [Как проверить вход и турбину](docs/guide.md#микрофон)

<p align="center">
  <a href="docs/screenshots/preview-triggers.jpg"><img src="docs/screenshots/preview-triggers.jpg" width="49%" alt="Адаптивные курки при одновременном нажатии L2 и R2"></a>
  <a href="docs/screenshots/preview-motion.jpg"><img src="docs/screenshots/preview-motion.jpg" width="49%" alt="Шарики и кольца при наклоне геймпада"></a>
</p>

[Все кнопки и клавиши](docs/guide.md#управление) · [Решение проблем](docs/guide.md#диагностика) · [Сообщить об ошибке](https://github.com/Fomkali/DualSense-Panel/issues/new/choose)

---

Независимый проект, вдохновлённый демонстрацией DualSense на PS5. Проект не связан с Sony Interactive Entertainment. [3D-модель, шрифт и источники](ATTRIBUTION.md)
