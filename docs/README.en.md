# DualSense Panel

[Русский](../README.md) · [Download 1080p / 60 FPS](https://github.com/Fomkali/DualSense-Panel/releases/download/demo-video/DualSense-preview.mp4) · [Download 720p / 30 FPS](https://github.com/Fomkali/DualSense-Panel/releases/download/demo-video/DualSense-demo-720p.mp4)

See your DualSense battery level in the GNOME top bar and get a warning at 15%. Open the controller menu to test rumble, jump to Bluetooth settings or start a five-scene 3D demo. The panel and most on-screen prompts are in Russian.

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="../preview-touch.png">
  <img src="showcase.webp" width="100%" alt="Rumble waves, thrusters, two-finger drawing, motion controls and a microphone turbine">
</picture>

## Quick start

Use Ubuntu 26.04 with GNOME, Ubuntu AppIndicators and OpenGL 3.3. Connect via USB or Bluetooth. You can also try drawing with a mouse without a controller.

```bash
sudo apt update
sudo apt install git build-essential python3-gi python3-cairo python3-numpy \
  python3-moderngl python3-glcontext gir1.2-glib-2.0 gir1.2-gtk-4.0 \
  gir1.2-dbusmenu-glib-0.4 libfontconfig1 libgl1 libegl1 libopus0 pipewire-bin
git clone --depth 1 https://github.com/Fomkali/DualSense-Panel.git
cd DualSense-Panel
/usr/bin/python3 -B showcase.py --windowed --stage 3
```

To install the indicator and enable autostart, run `./install.sh` as your regular user. Choose **Демонстрация DualSense** in the controller menu to open the demo. To disable the indicator and autostart, run `systemctl --user disable --now dualsense-panel.service`.

## Controls

| Key | Scene | Try it |
| --- | --- | --- |
| 1 | Vibration | Press △ to replay the rumble wave. |
| 2 | Adaptive triggers | Squeeze L2 and R2 independently or hold Q and E. |
| 3 | Touch pad | Draw with two fingers or drag the mouse. Press the pad to clear. |
| 4 | Motion | Tilt the controller to roll the marbles. Hold still and press △ to recenter. |
| 5 | Microphone | Select an input with R1 or M. Press △ or Space to start or stop capture. |

Use ✕ / Enter to advance, ○ / Backspace to go back, △ / Space for the scene action and □ / S to cycle audio modes. F1 shows hints, F11 toggles fullscreen and Esc exits.

> [!NOTE]
> Live microphone input may fail to register. Bluetooth uses the computer's microphone. To try the controller microphone, connect over USB and select its PipeWire input if available. Hold R2 or E to test the turbine independently. The preview uses simulated input and audio.

Independent project, unaffiliated with Sony Interactive Entertainment. [Model, font and credits](../ATTRIBUTION.md)
