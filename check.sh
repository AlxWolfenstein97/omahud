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
real_omarchy="${OMARCHY_PATH:-/usr/share/omarchy}"
export OMARCHY_PATH="$tmp/omarchy"
mkdir -p "$tmp/MangoHud" "$tmp/.config/omarchy/themes/fixture" "$tmp/state" "$tmp/cache"
mkdir -p "$tmp/.config/omarchy/extensions"

# minimal theme
cat >"$tmp/.config/omarchy/themes/fixture/colors.toml" <<'EOF'
background = "#111111"
foreground = "#eeeeee"
bright_foreground = "#ffffff"
accent = "#4488ff"  # a note after the value
red = "#ff0000"
yellow = "#ffff00"
orange = "#ff8800"
green = "#00ff00"
cyan = "#00ffff"
magenta = "#ff00ff"
EOF

# layout-heavy conf — colors should change, metrics stay
mkdir -p "$tmp/MangoHud"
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

fail=0
pass() { printf 'ok  %s\n' "$1"; }
bad()  { printf 'FAIL %s\n' "$1"; fail=1; }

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
grep -q '^core_load' "$tmp/MangoHud/MangoHud.conf" \
  && bad "existing conf stays layout-only" || pass "existing conf stays layout-only"

"$here/bin/omahud" preview fixture >/dev/null
[[ -f $tmp/cache/previews/fixture.png ]] && pass "preview png" || bad "preview png"

"$here/bin/omahud" install-menu
menu="$tmp/.config/omarchy/extensions/omarchy-menu.jsonc"
grep -q 'appearance.extenders.mangohud' "$menu" && pass "menu" || bad "menu"
grep -q '"appearance.extenders"' "$menu" && pass "menu parent" || bad "menu parent"

"$here/bin/omahud" clear --quiet
grep -q 'background_color=000000' "$tmp/MangoHud/MangoHud.conf" && pass "clear restore" || bad "clear restore"
grep -q 'gpu_stats' "$tmp/MangoHud/MangoHud.conf" && pass "metrics after clear" || bad "metrics after clear"

# Hardware-only stock theme gate: Omarchy hides built-ins for other machines
# (anduril-bluechip is ARM-only). The pickers must not offer it on x86 while
# still keeping a user-installed theme that carries the same hardware file.
stock="${OMARCHY_PATH}/themes"
mkdir -p "$stock/stock-ok" "$stock/arm-only" "$tmp/.config/omarchy/themes/user-arm-only"
for theme_dir in "$stock/stock-ok" "$stock/arm-only" "$tmp/.config/omarchy/themes/user-arm-only"; do
  cp "$tmp/.config/omarchy/themes/fixture/colors.toml" "$theme_dir/colors.toml"
done
printf 'anduril,bluechip\n' >"$stock/arm-only/hardware"
printf 'anduril,bluechip\n' >"$tmp/.config/omarchy/themes/user-arm-only/hardware"
listed=$("$here/bin/omahud" list)
grep -qx 'stock-ok' <<<"$listed" && pass "stock theme listed" || bad "stock theme listed"
grep -qx 'user-arm-only' <<<"$listed" && pass "user hardware theme kept" || bad "user hardware theme kept"
grep -qx 'arm-only' <<<"$listed" && bad "stock hardware theme hidden" || pass "stock hardware theme hidden"

# An existing conf with only some color keys: those are rewritten in place,
# the rest land in OmaHud's marked block, and clear puts it all back.
grep -q '^# >>> omahud' "$tmp/MangoHud/MangoHud.conf" \
  && bad "block left after clear" || pass "clear removes the color block"

# No conf yet: OmaHud writes colors only, so MangoHud keeps its default
# layout. User edits survive theme switches; clear deletes a conf it made
# only when nothing of the user's is left in it.
export OMAHUD_MANGOHUD_CONF="$tmp/fresh/MangoHud.conf"
export OMAHUD_STATE_DIR="$tmp/fresh-state"
export OMAHUD_CACHE_DIR="$tmp/fresh-cache"
# MangoHud installed (a stand-in on PATH), its folder not made yet.
mkdir -p "$tmp/hudbin"; printf '#!/bin/sh\n' >"$tmp/hudbin/mangohud"; chmod +x "$tmp/hudbin/mangohud"
PATH="$tmp/hudbin:$PATH" "$here/bin/omahud" set fixture --quiet
conf="$tmp/fresh/MangoHud.conf"
[[ -f $conf ]] && pass "colors-only conf created" || bad "colors-only conf created"
grep -qvE '^(#|$)|_color=|^background_alpha=' "$conf" \
  && bad "colors-only conf holds layout ($(grep -vE '^(#|$)|_color=|^background_alpha=' "$conf" | head -1))" \
  || pass "colors-only conf has no layout"
grep -q '^gpu_color=00FF00' "$conf" && pass "fresh conf themed" || bad "fresh conf themed"
"$here/bin/omahud" set fixture --quiet
[[ $(grep -c '^# >>> omahud' "$conf") -eq 1 ]] && pass "one block after re-apply" || bad "one block after re-apply"
"$here/bin/omahud" clear --quiet
[[ ! -e $conf ]] && pass "clear removes the conf it created" || bad "clear removes the conf it created"
"$here/bin/omahud" set fixture --quiet
printf 'position=top-right\n' >>"$conf"
"$here/bin/omahud" set fixture --quiet
grep -q '^position=top-right' "$conf" && pass "user edit kept" || bad "user edit kept"
"$here/bin/omahud" clear --quiet
[[ -f $conf ]] && grep -q '^position=top-right' "$conf" && ! grep -q '_color=' "$conf" \
  && pass "clear keeps user edits, drops colors" || bad "clear keeps user edits, drops colors"

# Catppuccin calibration: Omarchy's Catppuccin and Catppuccin Latte must give
# what Catppuccin's own MangoHud port ships (tests/catppuccin-mangohud), key
# for key. One known difference: the port's load ramps pass through peach,
# which Omarchy's palette doesn't have; its orange stands in.
if [[ -f $real_omarchy/themes/catppuccin/colors.toml ]]; then
  for pair in catppuccin:mocha catppuccin-latte:latte; do
    got=$(OMARCHY_PATH="$real_omarchy" "$here/bin/omahud" show "${pair%%:*}" 2>/dev/null)
    while IFS='=' read -r key want; do
      [[ $key =~ ^[a-z_]+$ && -n $want ]] || continue
      [[ $key == *_color || $key == background_alpha ]] || continue
      have=$(grep -i "^$key=" <<<"$got" | head -1 | cut -d= -f2)
      if [[ $key == gpu_load_color || $key == cpu_load_color ]]; then
        [[ ${have%%,*} == "${want%%,*}" && ${have##*,} == "${want##*,}" ]] \
          && pass "${pair##*:} $key (ends)" || bad "${pair##*:} $key: port $want, ours $have"
      else
        [[ ${have^^} == "${want^^}" ]] && pass "${pair##*:} $key" || bad "${pair##*:} $key: port $want, ours $have"
      fi
    done <"$here/tests/catppuccin-mangohud/${pair##*:}.conf"
  done
fi

omarchy plugin validate "$here" && pass "omarchy plugin validate" || bad "validate"

# Hook ownership: a foreign file named `omahud` must never be replaced or
# removed as if it were ours (HANCORE-linux #14121).
[[ $(grep -c 'omahud:managed-hook' "$here/omarchy/theme-set-hook") -eq 1 ]] \
  && pass "hook ownership marker" || bad "hook ownership marker missing"
grep -q 'hook_is_ours' "$here/install.sh" "$here/uninstall.sh" \
  && pass "hook ownership checks wired" || bad "hook ownership checks missing"
grep -q 'backed up foreign hook' "$here/install.sh" \
  && pass "foreign hook backup" || bad "foreign hook backup missing"

# Theme mixing: a different theme pins; the desktop's own theme or `follow` unpins.
export OMAHUD_STATE_DIR="$tmp/state"
mkdir -p "$tmp/.local/state/omarchy/current" "$tmp/.config/omarchy/themes/second"
printf 'fixture\n' >"$tmp/.local/state/omarchy/current/theme.name"
sed 's/^accent = .*/accent = "#33CC66"/' "$tmp/.config/omarchy/themes/fixture/colors.toml" >"$tmp/.config/omarchy/themes/second/colors.toml"
"$here/bin/omahud" set second --quiet
[[ $(cat "$tmp/state/pin" 2>/dev/null) == second ]] && pass "picking another theme pins it" || bad "picking another theme pins it"
"$here/bin/omahud" sync --quiet
[[ $("$here/bin/omahud" current) == second ]] && pass "desktop sync keeps the pin" || bad "desktop sync keeps the pin"
"$here/bin/omahud" set fixture --quiet
[[ ! -e $tmp/state/pin ]] && pass "picking the desktop theme unpins" || bad "picking the desktop theme unpins"
"$here/bin/omahud" set second --quiet
"$here/bin/omahud" follow --quiet
[[ ! -e $tmp/state/pin && $("$here/bin/omahud" current) == fixture ]] && pass "follow unpins and catches up" || bad "follow unpins and catches up"
# `clear` is off: it holds through theme switches, until a pick or `follow`.
hud_conf=$OMAHUD_MANGOHUD_CONF
mkdir -p "${hud_conf%/*}"; printf 'gpu_stats\nbackground_color=000000\n' >"$hud_conf"
"$here/bin/omahud" sync --quiet
"$here/bin/omahud" clear --quiet
cleared=$(cat "$hud_conf" 2>/dev/null)
"$here/bin/omahud-sync" --quiet
[[ $(cat "$hud_conf" 2>/dev/null) == "$cleared" ]] && pass "clear holds through a theme switch" || bad "a theme switch undid clear"
printf 'gpu_stats\nbackground_color=123456\n' >"$hud_conf"
"$here/bin/omahud" clear --quiet
grep -q 'background_color=123456' "$hud_conf" && pass "a second clear keeps colors you set since" || bad "a second clear overwrote newer colors"
"$here/bin/omahud" follow --quiet
[[ $("$here/bin/omahud" current) == fixture ]] && ! grep -q 'background_color=123456' "$hud_conf" && pass "follow turns it on again" || bad "follow left it off"
"$here/bin/omahud" clear --quiet
grep -q 'background_color=123456' "$hud_conf" && pass "clear puts back the colors you had last" || bad "clear put back old colors"
# Theme switches landing in the middle of a clear: the colors you had survive.
raced=0
for _ in {1..12}; do
  "$here/bin/omahud" follow --quiet
  "$here/bin/omahud" clear --quiet & "$here/bin/omahud-sync" --quiet & "$here/bin/omahud-sync" --quiet & "$here/bin/omahud" clear --quiet & "$here/bin/omahud-sync" --quiet &
  wait
  "$here/bin/omahud" clear --quiet
  grep -q 'background_color=123456' "$hud_conf" && ! grep -q '>>> omahud' "$hud_conf" || { raced=1; break; }
done
(( raced )) && bad "a theme switch during clear lost your colors" || pass "theme switches during clear never cost your colors"
flock "$OMAHUD_STATE_DIR/colors.lock" sleep 1 & sleep .2; t0=$(date +%s%N); "$here/bin/omahud-sync" --quiet; (( $(date +%s%N) - t0 > 500000000 )) \
  && pass "a theme switch waits its turn" || bad "a theme switch doesn't wait its turn"
wait
printf 'gpu_stats\nbackground_color=123456\n' >"$hud_conf"
"$here/bin/omahud" set nosuchtheme --quiet 2>/dev/null || true
"$here/bin/omahud-sync" --quiet
grep -q 'background_color=123456' "$hud_conf" && pass "a failed pick leaves it off" || bad "a failed pick turned it on"
"$here/bin/omahud" set second --quiet
"$here/bin/omahud-sync" --quiet
[[ $("$here/bin/omahud" current) == second ]] && pass "a pick turns it on again" || bad "a pick left it off"
rm -r "$tmp/.config/omarchy/themes/second"
"$here/bin/omahud" sync --quiet
[[ ! -e $tmp/state/pin && $("$here/bin/omahud" current) == fixture ]] && pass "a removed pinned theme falls back to the desktop" || bad "a removed pinned theme falls back to the desktop"
"$here/bin/omahud" set second --quiet 2>/dev/null || true
[[ ! -e $tmp/state/pin ]] && pass "a failed set does not pin" || bad "a failed set does not pin"

# Uninstall after a single paint of a conf that set no colors: nothing stays.
uh="$tmp/unhome"; mkdir -p "$uh/bin" "$uh/.config/MangoHud"
for c in omarchy omarchy-shell; do printf '#!/bin/sh\nexit 0\n' >"$uh/bin/$c"; chmod +x "$uh/bin/$c"; done
printf 'gpu_stats\n' >"$uh/.config/MangoHud/MangoHud.conf"
un() { env -u OMAHUD_MANGOHUD_CONF -u OMAHUD_HOME -u OMAHUD_STATE_DIR -u OMAHUD_CACHE_DIR -u XDG_CONFIG_HOME -u XDG_STATE_HOME -u XDG_CACHE_HOME \
  HOME="$uh" XDG_RUNTIME_DIR="$uh/run" PATH="$uh/bin:$PATH" "$@" </dev/null >/dev/null 2>&1; }
mkdir -p "$uh/run" "$uh/.config/omarchy/themes"; cp -r "$tmp/.config/omarchy/themes/fixture" "$uh/.config/omarchy/themes/"
un "$here/bin/omahud" set fixture; grep -q 'omahud' "$uh/.config/MangoHud/MangoHud.conf" || bad "uninstall test never painted"
un bash "$here/uninstall.sh" --yes || true
[[ $(cat "$uh/.config/MangoHud/MangoHud.conf") == gpu_stats ]] && pass "uninstall leaves no colors behind" || bad "uninstall left colors behind"

# Your layout: the picker reads which rows MangoHud.conf turns on, and where.
layout_out=$(python3 - "$here/lib" <<'PY'
import sys, tempfile, pathlib
sys.path.insert(0, sys.argv[1])
import omahud as o
d = pathlib.Path(tempfile.mkdtemp())
(d / "a.conf").write_text("legacy_layout=0\nfps\nram\nposition=bottom-right\ngpu_color=FF0000\n")
(d / "b.conf").write_text("cpu_stats=0\ncpu_temp\nvram\n")
(d / "c.conf").write_text("gpu_color=FF0000\n")
a, b, c = (o.read_hud_layout(d / n) for n in ("a.conf", "b.conf", "c.conf"))
print(a["rows"] == ["fps", "ram"] and a["position"] == "bottom-right" and a["custom"])
print("cpu_stats" not in b["rows"] and "vram" in b["rows"] and b["cpu_temp"])
print(c["rows"] == list(o.HUD_DEFAULT_ON) and not c["custom"])
PY
)
[[ $layout_out == $'True\nTrue\nTrue' ]] && pass "reads your MangoHud layout" || bad "reads your MangoHud layout"


# Every message names the menu row by its real label.
label=$(grep -oE '"label": "[^"]+"' "$here/lib/omahud.py" | grep -v Extenders | head -1 | cut -d'"' -f4)
stale=$(grep -rhoE 'Extenders (→|>) [A-Za-z]+( [A-Z][a-z]+)?' "$here" --include=*.sh --include=*.md --include=*.py --include=*.qml \
  | sed -E 's/Extenders (→|>) //' | sort -u | grep -vxF "$label" || true)
[[ -n $label && -z $stale ]] && pass "messages name the menu row \"$label\"" || bad "messages name the menu row \"$label\", not: ${stale//$'\n'/, }"

# Without MangoHud nothing of MangoHud's is written.
hud_out=$(env -u OMAHUD_MANGOHUD_CONF -u OMAHUD_HOME -u OMAHUD_STATE_DIR -u OMAHUD_CACHE_DIR HOME="$tmp/hudhome" python3 - "$here" <<'PY'
import sys, os, shutil
sys.path.insert(0, sys.argv[1] + "/lib")
import omahud as o
from pathlib import Path
real = shutil.which
o.shutil.which = lambda n: None if n == "mangohud" else real(n)
rc = o.apply_theme("x", quiet=True)
print("none" if rc == 3 and not (Path(os.environ["HOME"]) / ".config/MangoHud").exists() else f"wrote rc={rc}")
PY
)
[[ $hud_out == none ]] && pass "no MangoHud, nothing of MangoHud's written" || bad "no MangoHud, but its files written ($hud_out)"

# Installed before MangoHud is: the first sync says "not yet" (exit 3), and the
# installer still has to finish, down to the command on your PATH.
ih="$(mktemp -d)"; mkdir -p "$ih/plugin" "$ih/home" "$ih/bin" "$ih/run"
cp -r "$here/." "$ih/plugin/"
printf '#!/bin/sh\nexit 3\n' >"$ih/plugin/bin/omahud-sync"; chmod +x "$ih/plugin/bin/omahud-sync"
printf '#!/bin/sh\nexit 0\n' | tee "$ih/bin/omarchy" "$ih/bin/omarchy-shell" "$ih/bin/omarchy-notification-send" "$ih/bin/sudo" "$ih/bin/systemctl" >/dev/null
chmod +x "$ih"/bin/*
mkdir -p "$ih/home/.local/state/omarchy/omahud"; touch "$ih/home/.local/state/omarchy/omahud/armed-theme-hook"
rc=0; env -i HOME="$ih/home" USER=tester PATH="$ih/bin:/usr/bin:/bin" XDG_RUNTIME_DIR="$ih/run" \
  bash "$ih/plugin/install.sh" --quiet </dev/null >"$ih/log" 2>&1 || rc=$?
[[ $rc == 0 && -L $ih/home/.local/bin/omahud ]] && pass "installs fully before MangoHud is there" || bad "install stopped early without MangoHud (exit $rc)"
rm -rf "$ih"

if (( fail )); then
  echo "omahud check: FAILED"
  exit 1
fi
echo "omahud check: all good"
exit 0
