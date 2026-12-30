#!/usr/bin/env bash
#
# Menu, theme-set hook, cache/state. Restores MangoHud color backup via
# `omahud clear` while colors.bak still exists. Optional pkg drop in this TTY
# (this TTY). Uninstall never touches metrics or layout
# beyond the color restore.
#
set -euo pipefail

assume_yes=0
for arg in "$@"; do
  case $arg in --yes|-y) assume_yes=1 ;; esac
done

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
"$here/bin/oma-update-notice" --disarm io.github.alxwolfenstein97.omahud >/dev/null 2>&1 || true
[[ $(readlink "$HOME/.local/bin/omahud" 2>/dev/null) == "$here/bin/omahud" ]] && rm -f "$HOME/.local/bin/omahud"
plugin_id="io.github.alxwolfenstein97.omahud"
hooks="$HOME/.config/omarchy/hooks/theme-set.d"
state="$HOME/.local/state/omarchy/omahud"
cache="$HOME/.cache/omarchy/omahud"
menu_lock="$HOME/.local/state/omarchy/style-extenders/menu.lock"

note() { printf 'omahud: %s\n' "$1"; }

# A theme-set hook is ours only when it carries our marker (or the signature of
# a pre-marker release). Same-named files from other projects are left alone.
hook_is_ours() {
  local f="$1"
  [[ -f $f ]] || return 1
  grep -qF 'omahud:managed-hook' "$f" 2>/dev/null && return 0
  grep -qE 'OMAHUD_PLUGIN_DIR|omahud-sync' "$f" 2>/dev/null
}

try_pkg_drop() {
  # Best-effort: drop packages we may have pulled. If something else still
  # needs them, pacman refuses and we leave them — that is fine.
  local pkg
  for pkg in "$@"; do
    pacman -Q "$pkg" &>/dev/null || continue
    if command -v omarchy >/dev/null 2>&1 && omarchy pkg drop "$pkg"; then
      note "dropped $pkg"
    else
      note "kept $pkg (still required elsewhere or drop failed — fine)"
    fi
  done
}

ask_pkg_drop() {
  # Interactive — prompts in this terminal (this TTY).
  local -a have=()
  local pkg a req
  for pkg in "$@"; do
    pacman -Q "$pkg" &>/dev/null && have+=("$pkg")
  done
  ((${#have[@]})) || return 0
  note "optional package drops — n / Enter keeps; pacman may refuse if still required"
  for pkg in "${have[@]}"; do
    case $pkg in
      python-pillow)
        note "python-pillow — Appearance carousel mockups (shared); another app may still need it"
        req=$(pacman -Qi python-pillow 2>/dev/null | awk -F': ' '/^Required By/{print $2}')
        note "  pacman Required By: ${req:-none}"
        ;;
      python-numpy)
        note "python-numpy — OmaCursor Adwaita remaps"
        req=$(pacman -Qi python-numpy 2>/dev/null | awk -F': ' '/^Required By/{print $2}')
        note "  pacman Required By: ${req:-none}"
        ;;
      adw-gtk-theme)
        note "adw-gtk-theme — GTK theme Chroma paints over"
        ;;
      *)
        note "package: $pkg"
        ;;
    esac
    read -r -p "Drop $pkg? [y/N] " a || a=
    case $a in
      [yY]|[yY][eE][sS]) try_pkg_drop "$pkg" ;;
      *) note "kept $pkg" ;;
    esac
  done
}



export OMAHUD_PLUGIN_DIR="$here"

# Tombstone + disable first so Service --quiet cannot resurrect the Extender row.
mkdir -p "$state"
touch "$state/uninstalled"
if command -v omarchy >/dev/null 2>&1; then
  omarchy plugin disable "$plugin_id" >/dev/null 2>&1 || true
fi

# Restore pre-OmaHud colors while per-config backups still exist (before state wipe).
if [[ -d $state/color-backups || -f $state/colors.bak || -f $state/current || -f $state/created-conf ]]; then
  "$here/bin/omahud" clear --quiet 2>/dev/null || true
  note "took OmaHud's colors out of MangoHud.conf and put yours back"
fi

mkdir -p "$(dirname "$menu_lock")"
(
  flock 9
  "$here/bin/omahud" uninstall-menu 2>/dev/null || true
) 9>"$menu_lock"
if hook_is_ours "$hooks/omahud"; then
  rm -f "$hooks/omahud"
  note "removed theme-set hook"
elif [[ -f $hooks/omahud ]]; then
  note "keeping $hooks/omahud (not an OmaHud hook)"
fi
rm -f "$state/armed-theme-hook" "$state/armed-style-menu" "$state/pin"

# Remember packages *this* install pulled before wiping state.
mapfile -t pkgs_we_pulled < <(grep -v '^[[:space:]]*$' "$state/pkgs-installed" 2>/dev/null || true)

rm -rf "$cache"
find "$state" -mindepth 1 ! -name uninstalled -delete 2>/dev/null || true
touch "$state/uninstalled"
note "cleared state/cache (tombstone left so quiet install cannot resurrect)"

omarchy-shell -q omarchy.menu refresh >/dev/null 2>&1 || true
omarchy-shell -q shell rescanPlugins >/dev/null 2>&1 || true

if ((${#pkgs_we_pulled[@]} == 0)); then
  note "no package ledger — skipping pkg drop (nothing this install recorded pulling)"
elif (( ! assume_yes )); then
  ask_pkg_drop "${pkgs_we_pulled[@]}"
else
  note "full wipe (--yes): dropping only packages this install recorded pulling"
  try_pkg_drop "${pkgs_we_pulled[@]}"
fi

note "done — no omahud menu/hook left; color backup restored when present"
note "if colors still look themed: no pre-OmaHud per-config backup existed (paint stays)"
if (( assume_yes )); then
  note "full wipe (--yes): removing plugin $plugin_id"
  if command -v omarchy >/dev/null 2>&1; then
    # Leave the tree before Omarchy deletes it out from under us.
    cd "${HOME:-/}" || cd /
    omarchy plugin remove "$plugin_id" --yes \
      || note "plugin remove failed — try: omarchy plugin remove $plugin_id --yes"
  else
    note "omarchy CLI missing — delete by hand: $here"
  fi
else
  note "plugin files remain at $here until you omit/remove the plugin"
  note "  omarchy plugin remove $plugin_id"
fi

exit 0
