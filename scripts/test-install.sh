#!/bin/bash
# Exercise the real installer without starting a service or writing to the user's home.
set -euo pipefail
cd "$(dirname "$0")/.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export PYTHONUSERBASE="${PYTHONUSERBASE:-$(/usr/bin/python3 -m site --user-base)}"
export HOME="$work/test home"
mkdir -p "$HOME" "$work/bin"
cat > "$work/bin/systemctl" <<'STUB'
#!/bin/bash
printf '%s\n' "$*" >> "$HOME/systemctl.log"
STUB
chmod +x "$work/bin/systemctl"
export PATH="$work/bin:$PATH"

./install.sh
diff -u - "$HOME/systemctl.log" <<'EXPECTED'
--user daemon-reload
--user enable dualsense-panel.service
--user restart dualsense-panel.service
EXPECTED

target="$HOME/.local/share/dualsense-panel"
cmp dualsense-panel.service "$HOME/.config/systemd/user/dualsense-panel.service"
grep -Fxq "Exec=/usr/bin/python3 -B \"$target/showcase.py\"" \
    "$HOME/.local/share/applications/local.dualsense.Showcase.desktop"
test -x "$target/pulse"
for asset in dualsense*.svg shaders/* controller.vert controller.frag dualsense.glb occlusion.bin Roboto.ttf; do
    cmp "$asset" "$target/$asset"
done
cd "$target"
/usr/bin/python3 -B -c 'import panel, showcase'
