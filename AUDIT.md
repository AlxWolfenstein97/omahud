# OmaHud audit

The "trust nothing" pass reads each README claim against the code and tries
it on a real Omarchy 4.6 box; where they disagree, the code or the README is
fixed. `./check.sh` covers everything marked *(check.sh)*.

Last pass: 2026-12-18, OmaHud 1.2.14.

## What it touches

| Where | What |
|---|---|
| `~/.config/MangoHud/MangoHud.conf` | color keys only: existing ones in place, missing ones in a marked block |
| `~/.local/state/omarchy/omahud/color-backups/` | the colors from before the first retint |
| the Appearance menu entry, the theme-set hook | install |
| `~/.cache/omarchy/omahud/previews/` | the picker's pictures |

## Checked

- **Live in a running game.** `mangohud vkcube`, switching Catppuccin to
  Catppuccin Latte and back: the overlay recolored without a restart
  (screenshots).
- **No rewrite without a change.** `MangoHud.conf` is written only when its
  text would change (read in the code).
- **Without MangoHud.** Before 1.2.14, install made `~/.config/MangoHud/` and
  the first sync wrote a `MangoHud.conf` with MangoHud not installed. Now
  nothing of MangoHud's is written until it's there *(check.sh)*.
- **Menu names.** Every message names the row by its real label, "Game
  Overlay" *(check.sh)*.

## Open

- **Light themes over dark games.** MangoHud's default panel is 50%
  see-through, so Latte's light base over a dark game turns mid-gray and
  Latte's dark text reads at about 2.6:1. Opacity is a layout setting,
  which OmaHud promises not to write, so it's left to you
  (`background_alpha=` in `MangoHud.conf`).

## How to check again

1. `./check.sh`
2. `mangohud vkcube`, then switch Catppuccin ↔ Catppuccin Latte.
