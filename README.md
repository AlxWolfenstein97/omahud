# OmaHud

**Omarchy themes your desktop. OmaHud retints MangoHud from any Omarchy theme
and leaves the layout alone: MangoHud's own default, or yours. Change theme
mid-match and the overlay follows; no game restart.**

![OmaHud — MangoHud default layout mockup](preview.png)

Stock Omarchy paints Hyprland, the terminal, and (with Chroma) your GTK apps.
MangoHud stayed on whatever palette you last saved — or got **smashed** when a
theme dropped a full `mangohud.conf.tpl` over the whole file (Asphalt-era
experiments, Catppuccin Mango packs). Your desktop wore Hackerman neon; the HUD
either ignored it or wiped your metrics layout on every switch.

OmaHud closes that gap the same way Appearance → Unlock works for Plymouth: a
labelled image picker, one mockup per installed theme, and an apply step that
only ever writes `*_color` keys. Existing hand-tuned confs keep every metric,
position and keybind. Pick once, or let `omarchy theme set` keep the HUD in lockstep forever
after — **live, in-game**, with no restart.

## Goals (and honest limits)

These plugins extend Omarchy’s theme system **without requiring theme
authors — or you — to ship anything extra**. Official themes, your forks, and
third-party installs all work as long as they have a `colors.toml`. That
“every theme” contract is intentional: once the desktop can follow farther,
making *another* theme is more worth it. Longer origin story, stop-line, and
marketplace notes live in [Chroma](https://github.com/AlxWolfenstein97/chroma).

| Goal | What that means here |
|------|----------------------|
| Zero extra assets | No per-theme HUD screenshots. Colors come from `colors.toml` alone. |
| Extreme compatibility | Stock + user + foreign themes all appear in the picker automatically. Stock themes built for other hardware stay hidden, matching `omarchy theme list`. |
| Paint, not layout | Only color keys are written. With no conf, MangoHud keeps its own default layout; with yours, every metric stays. |
| Live reload | Patch the conf; MangoHud picks it up mid-session. No game restart to judge a tint. |
| Carousel-safe | Mockups are 1536×864 with an ~8% side inset so the Appearance tile crop does not chop the top-left panel. |
| Snappy pickers | Mockups warm in parallel across CPU cores and **skip tiles whose `colors.toml` (and layout version) haven’t changed**. Reopening with nothing changed takes about 60 ms, against about 10 ms for Omarchy’s own theme picker; both stay under the tenth of a second where a wait starts to show. |

The applied conf *is* your real MangoHud file; only the paint moves. Picker art
draws MangoHud's default layout over a themed cube field (True Theme Vibe), same idea as
[OmaOBS](https://github.com/AlxWolfenstein97/omaobs) / [OmaBoot](https://github.com/AlxWolfenstein97/omaboot).

### Why a picker if `theme-set` already syncs?

Chroma can stay silent — it rewrites toolkit CSS for the whole desktop. MangoHud
is one surface with a conf people already tuned. The Appearance carousel is still
worth it: skim how the HUD would look across **every** installed theme faster
than applying and eyeballing each one in a game. Pick once (or never — the hook
keeps pace after that). Same idea as OmaOBS / OmaCursor / OmaBoot.

## What you get

- **Appearance → Extenders → MangoHud** in the Omarchy menu — same carousel picker as Unlock /
  Theme / OBS / Cursors / Boot.
- **Live theme discovery** — every Omarchy theme with a `colors.toml` under
  `~/.config/omarchy/themes` or `$OMARCHY_PATH/themes`. Stock themes built for
  other hardware are hidden, matching `omarchy theme list`.
- **Mockups** — MangoHud's default top-left HUD (GPU, CPU, the engine row with
  FPS and frame time, and the frametime graph), colored from that theme’s
  palette (carousel-safe inset).
- **Colors only** — color keys your conf already has are rewritten in place;
  the ones it lacks go into one marked `# >>> omahud` block at the end. No new
  metrics, no position changes, no keybind edits. With no conf at all, OmaHud
  writes a conf holding just that block, so MangoHud shows its default layout.
- **Catppuccin-aligned slots** — where Catppuccin’s MangoHud port defines one:
  GPU green, CPU accent/blue, RAM pink, engine/wine red, frametime green, and
  load ramps text→orange→red. VRAM has no official slot, so it uses cyan to
  stay distinct from RAM.
- **Live in-game retint** — MangoHud re-reads the conf; no game restart.
- **theme-set hook** — `omarchy theme set …` keeps HUD colors in step.
- **Theme mixing** — pick a different theme than the desktop's and the HUD
  keeps it through desktop theme switches. Pick the desktop's own theme, or
  run `omahud follow`, and it follows the desktop again.
- **Escape hatch** — `omahud clear` puts back the colors your conf had before
  OmaHud and removes its block. A conf OmaHud created is deleted again once
  nothing of yours is left in it.
- **Stable Extender order** — install normalizes extender blocks under a shared
  flock (`Cursors` → `OBS` → `Boot` → `VT` → `HUD`) so quiet / itemised
  enables don’t race or shuffle the menu.

## Layout: MangoHud's or yours

OmaHud only paints. It never writes metrics, position, font size or keybinds,
so the layout is always MangoHud's default (when you have no conf) or the one
you tuned.

OmaHud does not pull MangoHud. Omarchy 4.6 has the official path:
`omarchy-install-gaming-tools` installs `mangohud`, `gamescope` and `gamemode`
(`lib32-mangohud` on x86), adds you to the `gamemode` group, and prints the
launch options. Run that first, then come back for paint. No Goverlay needed;
if you use it anyway, OmaHud repaints on the next sync.

## Mockups: MangoHud's default HUD over a themed field

MangoHud has no theme format to draw from — only a conf. We do not ask theme
authors for HUD screenshots. Pillow redraws MangoHud's default HUD over a cube
field tinted from every `colors.toml`, so each tile looks like that theme’s game
rather than the same grey frame with different ink.

1. Draw the default top-left HUD in `lib/omahud.py` (SAFE_X / SAFE_Y inset):
   GPU, CPU, the engine row with FPS and frame time, and the frametime graph,
   in the proportions of a real MangoHud 0.8 capture.
2. Recolor it from that theme’s MangoHud color map and tint the field, floor
   and cube from the theme background, foreground and accent.
3. Light themes get a near-opaque panel + contrast boost on the **tile only** so
   Latte pastels stay readable in the carousel; dark themes keep the raw palette.
   Apply always uses the raw `colors.toml` map.

Hero above is the drawn mockup on Hackerman. Picker tiles are the same art.

## Marketplace consent (hooks & Appearance menu)

Installing the plugin only drops the code. Appearance menu rows and theme-set hooks
edit your Omarchy config, so they stay **opt-in**.

**Fast path (no prompts)** — from your home folder:

```sh
~/.config/omarchy/plugins/io.github.alxwolfenstein97.omahud/install.sh --yes
```

`--yes` means: I consent — arm everything this plugin supports, skip Y/n. Interactive `./install.sh` (no `--yes`) still asks — Workshop-safe; `--yes` / arm-all are optional shortcuts.
Same for the small helpers: `./tools/install-style-menu.sh --yes` /
`./tools/install-theme-hook.sh --yes`.

**Arm the whole family in one shot** (arms only what’s already installed — omit any `plugin add` you don’t want):

```sh
~/.config/omarchy/plugins/io.github.alxwolfenstein97.chroma/tools/arm-all-family.sh
```

**Full wipe (this plugin)** — same ease as `install.sh --yes`
(full teardown + `plugin remove`; ledger-only `pkg drop` — only packages this install
recorded pulling; pre-existing deps stay; drop may fail and the package stays if something
else still needs it — e.g. another app still uses Pillow — that’s fine):

```sh
~/.config/omarchy/plugins/io.github.alxwolfenstein97.omahud/uninstall.sh --yes
```

**Wipe the whole family** (runs each plugin’s `uninstall.sh --yes` — same full
teardown as a single-plugin wipe; ledger-only pkg drops, no blanket shared-dep sweep —
drop may fail and stay if something else still requires the package):

```sh
~/.config/omarchy/plugins/io.github.alxwolfenstein97.chroma/tools/wipe-all-family.sh
# optional OCD: add --purge-tombstones (see Tombstones below)
```

### Tombstones (after wipe)

Harmless sticky note at `~/.local/state/omarchy/<plugin>/uninstalled`. The next
install (quiet or loud) uses it to clear same-session `/run` package-prompt
stamps / shared Pillow claims, then deletes the note. Logout/reboot clears those
stamps anyway. The menu entry stays off after wipe because armed state is gone — not
because of the stone. Normal boom-out → loud boom-in (arm-all) does **not** need
`--purge-tombstones`.

Optional OCD wipe of the notes themselves:

```sh
~/.config/omarchy/plugins/io.github.alxwolfenstein97.chroma/tools/wipe-all-family.sh --purge-tombstones
```


Interactive `./install.sh` still asks [Y/n] if you prefer. Quiet shell restarts
only restore what you already armed. `./uninstall.sh --yes` is a full wipe for
that plugin (same teardown family wipe runs); without `--yes` you get TTY
prompts for optional package drops.



## Install

Workshop-style one paste (enable + integrate; installer asks [Y/n]):

```bash
omarchy plugin add https://github.com/AlxWolfenstein97/omahud.git --enable
~/.config/omarchy/plugins/io.github.alxwolfenstein97.omahud/install.sh
```

That clones into `~/.config/omarchy/plugins/io.github.alxwolfenstein97.omahud` and arms hooks and the Appearance menu after you
confirm. Skip prompts: `~/.config/omarchy/plugins/io.github.alxwolfenstein97.omahud/install.sh --yes`.

Or from an existing checkout:

```bash
~/.config/omarchy/plugins/io.github.alxwolfenstein97.omahud/install.sh
omarchy plugin enable io.github.alxwolfenstein97.omahud
```


## How it works

1. `bin/omahud-switcher` renders PNG mockups into
   `~/.cache/omarchy/omahud/previews/`, then opens `omarchy-menu-images`.
2. On selection, `bin/omahud-set` maps `colors.toml` → MangoHud color keys.
   Keys your conf has are rewritten in place; missing ones go into OmaHud's
   marked block (a conf with only that block if you had none).
3. `~/.config/omarchy/hooks/theme-set.d/omahud` runs `omahud-sync` after every
   desktop theme change.

Conf shape stays yours (or MangoHud's default). Full-file MangoHud packs
(layout + colors smashed together) are a different tooling class. OmaHud keeps
the split.

CLI:

```sh
omahud list
omahud show tokyo-night
omahud set tokyo-night      # pin HUD to that palette (the desktop's own theme unpins)
omahud follow               # stop pinning, follow the desktop
omahud sync                 # apply the pin, or the desktop's theme
omahud clear                # restore pre-OmaHud colors, unpinned
omahud preview              # warm all mockups
omahud switcher             # picker → prints slug
omahud current
```

## Disable vs remove

| Action | What happens |
|--------|----------------|
| `omarchy plugin disable …` | Shell service stops. **Theme-set hook still runs** — HUD colors keep syncing on every desktop theme flip. |
| `./uninstall.sh` then disable / remove | Runs `omahud clear` first (restores each modified MangoHud.conf from its own pre-OmaHud color snapshot — normal after any themed apply), then removes menu, hook, and cache/state. Full wipe / family wipe do the same clear. Only if you never applied (no bak) is there nothing to restore. Quiet Service only restores what was already armed — after wipe that’s nothing until a loud install. Optional TTY y/N for `pkg drop` of packages this install recorded pulling. A conf OmaHud created is deleted once nothing of yours is left in it. |
| `omahud clear` | Restores the colors each MangoHud.conf had before OmaHud (`state/color-backups/…`) and removes OmaHud's block. Uninstall / full wipe do this automatically. |
| `omarchy pkg drop python-pillow` | Optional — only if this install recorded pulling it; may fail/stay if something else still requires it. TTY prompts show why + `pacman Required By`. |

Quiet Service install (`--quiet`): restores already-armed wiring only. Deps + menu consent come from interactive `install.sh`, `--yes`, or
family `arm-all-family.sh`. Menu written only if `// omahud:start` markers are
missing; also scrubs orphan Extender rows for siblings removed without `uninstall.sh`.

Theme-set hooks are ownership-marked (`# omahud:managed-hook v1`). A same-named
hook from another project is never mistaken for ours: the installer backs it up
to `omahud.pre-omahud.<timestamp>` before replacing it, and uninstall leaves it
in place. Only a marked hook (or a pre-marker OmaHud hook) is replaced or
removed.

**Full wipe** — one shot (`--yes` skips pkg Y/n, ledger-only drops of packages this install recorded pulling (may fail and stay if something else still needs them — e.g. another app still uses Pillow), and removes the plugin).
MangoHud stays — we never pulled it:

```sh
~/.config/omarchy/plugins/io.github.alxwolfenstein97.omahud/uninstall.sh --yes
```

## Limits, honestly

- **No conf yet** — OmaHud writes a colors-only conf on the first `set` /
  `sync`, so MangoHud keeps its default layout. It does not pull MangoHud, so
  install the overlay through Omarchy’s gaming-tools installer first or
  afterwards.
- **Uninstall / clear / full wipe** — restore per-config color backups (snapshot
  taken once per file before the first retint) and remove OmaHud's block.
- **Not a MangoHud howto** — 32-bit libs, Steam / Lutris / gamescope / gamemode
  launch chains, etc. are assumed knowledge.
- **Mockups ≠ your layout** — tiles draw MangoHud's default layout for *tint*;
  an existing conf keeps whatever metrics layout you already configured.
- **Light-theme tiles** — carousel art may darken weak pastels for readability;
  the live overlay still uses the raw `colors.toml` map.

## Check

```sh
bash ~/.config/omarchy/plugins/io.github.alxwolfenstein97.omahud/check.sh
```

## Credits

- Sibling extenders: [OmaOBS](https://github.com/AlxWolfenstein97/omaobs),
  [OmaCursor](https://github.com/AlxWolfenstein97/omacursor),
  [OmaBoot](https://github.com/AlxWolfenstein97/omaboot),
  [OmaVT](https://github.com/AlxWolfenstein97/omavt),
  [Chroma](https://github.com/AlxWolfenstein97/chroma),
  [OmaOffice](https://github.com/AlxWolfenstein97/omaoffice).
- Theme that first proved the full-file `.tpl` was the wrong shape:
  [Asphalt Legends](https://github.com/AlxWolfenstein97/omarchy-asphalt-legends-theme)
  (now points here for MangoHud).
- [MangoHud](https://github.com/flightlessmango/MangoHud) — overlay and config
  format; we only write its layout once (when missing) and repaint colors.
- [Omarchy](https://omarchy.org/) — theme pipeline, Appearance menu image picker,
  and `theme-set` hooks this plugin hooks into.

## License

MIT — see [LICENSE](LICENSE).
