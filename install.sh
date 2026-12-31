#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
target="$HOME/.local/share/dualsense-panel"
units="$HOME/.config/systemd/user"
apps="$HOME/.local/share/applications"
/usr/bin/python3 -B -c 'import showcase, model; assert len(model.read_mesh()[0]) == (model.HERE/"occlusion.bin").stat().st_size'
mkdir -p "$target/shaders" "$units" "$apps"
cc -std=gnu17 -Wall -Wextra -Werror -O2 -o "$target/pulse.new" pulse.c
mv "$target/pulse.new" "$target/pulse"
install -m 644 controller.py notifier.py panel.py dualsense*-symbolic.svg "$target/"
install -m 644 shaders/*.vert shaders/*.frag "$target/shaders/"
install -m 644 kinetics.py geometry.py microphone.py lettering.py Roboto.ttf Roboto-OFL.txt \
    showcase.py demo.py ui.py artwork.py effects.py sense.py render.py model.py \
    controller.vert controller.frag dualsense.glb occlusion.bin ATTRIBUTION.md README.md "$target/"
(cd "$target" && /usr/bin/python3 -B -c 'import showcase, artwork; assert artwork.typesetter() == "Roboto"')
install -m 644 dualsense-panel.service "$units/"
sed "s|@DIR@|$target|g" local.dualsense.Showcase.desktop > "$apps/local.dualsense.Showcase.desktop"
systemctl --user daemon-reload
systemctl --user enable dualsense-panel.service
systemctl --user restart dualsense-panel.service
