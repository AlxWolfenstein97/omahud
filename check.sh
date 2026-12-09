#!/usr/bin/env bash
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export OMAHUD_PLUGIN_DIR="$here"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

export OMAHUD_HOME="$tmp"
export OMAHUD_STATE_DIR="$tmp/state"
export OMAHUD_CACHE_DIR="$tmp/cache"
export OMAHUD_MANGOHUD_CONF="$tmp/MangoHud/MangoHud.conf"
export OMAHUD_GOVERLAY_GAMECONFIG="$tmp/.local/share/goverlay/gameconfig"
mkdir -p "$tmp/MangoHud" "$tmp/.config/omarchy/themes/fixture" "$tmp/state" "$tmp/cache"
mkdir -p "$tmp/.config/omarchy/extensions"

# minimal theme
cat >"$tmp/.config/omarchy/themes/fixture/colors.toml" <<'EOF'
background = "#111111"
foreground = "#eeeeee"
bright_foreground = "#ffffff"
accent = "#4488ff"
red = "#ff0000"
yellow = "#ffff00"
orange = "#ff8800"
green = "#00ff00"
cyan = "#00ffff"
magenta = "#ff00ff"
EOF

# layout-heavy conf — colors should change, metrics stay
mkdir -p "$tmp/MangoHud" "$tmp/.local/share/goverlay/gameconfig/global"
cat >"$tmp/MangoHud/MangoHud.conf" <<'EOF'
legacy_layout=0
background_alpha=0.6
background_color=000000
text_color=AAAAAA
position=top-left
toggle_hud=Shift_R+F12
no_display
gpu_stats
gpu_color=FFFFFF
gpu_load_color=FFFFFF,FFFFFF,FFFFFF
cpu_stats
cpu_color=FFFFFF
cpu_load_color=FFFFFF,FFFFFF,FFFFFF
vram
vram_color=FFFFFF
ram
ram_color=FFFFFF
engine_color=FFFFFF
wine_color=FFFFFF
fps
fps_color=FF0000,FFFF00,00FF00
frame_timing
frametime_color=FFFFFF
EOF
cp "$tmp/MangoHud/MangoHud.conf" "$tmp/.local/share/goverlay/gameconfig/global/MangoHud.conf"

pass() { printf 'ok  %s\n' "$1"; }
bad() { printf 'FAIL %s\n' "$1"; exit 1; }

"$here/bin/omahud" list | grep -q fixture && pass "list fixture" || bad "list fixture"

"$here/bin/omahud" set fixture --quiet
grep -q 'background_color=111111' "$tmp/MangoHud/MangoHud.conf" && pass "bg retint" || bad "bg retint"
grep -q 'gpu_stats' "$tmp/MangoHud/MangoHud.conf" && pass "metrics kept" || bad "metrics kept"
grep -q 'toggle_hud=Shift_R+F12' "$tmp/MangoHud/MangoHud.conf" && pass "keybind kept" || bad "keybind kept"
grep -q 'position=top-left' "$tmp/MangoHud/MangoHud.conf" && pass "position kept" || bad "position kept"
grep -q 'gpu_color=00FF00' "$tmp/MangoHud/MangoHud.conf" && pass "gpu color" || bad "gpu color"
grep -q 'cpu_color=4488FF' "$tmp/MangoHud/MangoHud.conf" && pass "cpu color accent" || bad "cpu color accent"
grep -q 'ram_color=FF00FF' "$tmp/MangoHud/MangoHud.conf" && pass "ram color magenta" || bad "ram color magenta"
grep -q 'vram_color=00FFFF' "$tmp/MangoHud/MangoHud.conf" && pass "vram color cyan" || bad "vram color cyan"
grep -q 'engine_color=FF0000' "$tmp/MangoHud/MangoHud.conf" && pass "engine color red" || bad "engine color red"
grep -q 'wine_color=FF0000' "$tmp/MangoHud/MangoHud.conf" && pass "wine color red" || bad "wine color red"
grep -q 'gpu_load_color=FFFFFF,FF8800,FF0000' "$tmp/MangoHud/MangoHud.conf" \
  && pass "gpu load ramp" || bad "gpu load ramp"
grep -q 'cpu_load_color=FFFFFF,FF8800,FF0000' "$tmp/MangoHud/MangoHud.conf" \
  && pass "cpu load ramp" || bad "cpu load ramp"
grep -q 'gpu_color=00FF00' "$tmp/.local/share/goverlay/gameconfig/global/MangoHud.conf" \
  && pass "goverlay copy retint" || bad "goverlay copy retint"
grep -q 'gpu_stats' "$tmp/.local/share/goverlay/gameconfig/global/MangoHud.conf" \
  && pass "goverlay metrics kept" || bad "goverlay metrics kept"

"$here/bin/omahud" preview fixture >/dev/null
[[ -f $tmp/cache/previews/fixture.png ]] && pass "preview png" || bad "preview png"

"$here/bin/omahud" install-menu
menu="$tmp/.config/omarchy/extensions/omarchy-menu.jsonc"
grep -q 'appearance.extenders.mangohud' "$menu" && pass "menu" || bad "menu"
grep -q '"appearance.extenders"' "$menu" && pass "menu parent" || bad "menu parent"

"$here/bin/omahud" clear --quiet
grep -q 'background_color=000000' "$tmp/MangoHud/MangoHud.conf" && pass "clear restore" || bad "clear restore"
grep -q 'gpu_stats' "$tmp/MangoHud/MangoHud.conf" && pass "metrics after clear" || bad "metrics after clear"

omarchy plugin validate "$here" && pass "omarchy plugin validate" || bad "validate"

# Hook ownership: a foreign file named `omahud` must never be replaced or
# removed as if it were ours (HANCORE-linux #14121).
[[ $(grep -c 'omahud:managed-hook' "$here/omarchy/theme-set-hook") -eq 1 ]] \
  && pass "hook ownership marker" || bad "hook ownership marker missing"
grep -q 'hook_is_ours' "$here/install.sh" "$here/uninstall.sh" \
  && pass "hook ownership checks wired" || bad "hook ownership checks missing"
grep -q 'backed up foreign hook' "$here/install.sh" \
  && pass "foreign hook backup" || bad "foreign hook backup missing"

printf 'omahud check: all good\n'
