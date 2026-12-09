# OmaHud

**Omarchy themes your desktop. OmaHud retints MangoHud and, when you have no
conf yet, writes an Omarchy-style top-left layout with per-core rows. Change
theme mid-match and the overlay follows; no game restart.**

![OmaHud — MangoHud top-left starter mockup](preview.png)

Stock Omarchy paints Hyprland, the terminal, and (with Chroma) your GTK apps.
MangoHud stayed on whatever palette you last saved — or got **smashed** when a
theme dropped a full `mangohud.conf.tpl` over the whole file (Asphalt-era
experiments, Catppuccin Mango packs). Your desktop wore Hackerman neon; the HUD
either ignored it or wiped your metrics layout on every switch.

OmaHud closes that gap the same way Appearance → Unlock works for Plymouth: a
labelled image picker, one mockup per installed theme, and an apply step that
writes a starter layout **only when no conf exists**, then only rewrites
`*_color` keys. Existing hand-tuned confs keep every metric, position and
keybind. Pick once, or let `omarchy theme set` keep the HUD in lockstep forever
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
| Starter, not straitjacket | With no conf, write the Omarchy top-left layout once (GPU/CPU/VRAM/RAM/FPS, CPU0…CPUn, frametime). With a conf, rewrite color keys only — never invent metrics. |
| Live reload | Patch the conf; MangoHud picks it up mid-session. No game restart to judge a tint. |
| Carousel-safe | Mockups are 1536×864 with an ~8% side inset so the Appearance tile crop does not chop the top-left panel. |
| Snappy pickers | Mockups warm in parallel across CPU cores and **skip tiles whose `colors.toml` (and layout version) haven’t changed** — reopen is near-instant. On par with Omarchy’s stock Appearance carousels. |

The applied conf *is* your real MangoHud file. With no conf, OmaHud creates the
top-left starter; with one, only the paint moves. Picker art draws that same
starter silhouette over a themed PasCube field (True Theme Vibe), same idea as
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
- **Mockups** — top-left panel with GPU/VRAM/CPU/RAM/FPS rows, CPU0…CPU7 core
  rows and a frametime graph, colored from that theme’s palette (carousel-safe
  inset).
- **Starter layout** — if `~/.config/MangoHud/MangoHud.conf` is missing, writes
  the Omarchy top-left config once: summary rows, per-core load, frametime and
  load/FPS ramps. Edit it freely afterwards.
- **Colors-only patch for existing confs** — existing `*_color` keys, including
  `gpu_load_color` / `cpu_load_color` / `fps_color` when those lines already
  have values. No new metrics, no position changes, no keybind edits.
- **Catppuccin-aligned slots** — where Catppuccin’s MangoHud port defines one:
  GPU green, CPU accent/blue, RAM pink, engine/wine red, frametime green, and
  load ramps text→orange→red. VRAM has no official slot, so it uses cyan to
  stay distinct from RAM.
- **Live in-game retint** — MangoHud re-reads the conf; no game restart.
- **theme-set hook** — `omarchy theme set …` keeps HUD colors in step.
- **Escape hatch** — `omahud clear` restores the pre-OmaHud color snapshot (for
  a generated starter, its neutral baseline; layout stays).
- **Stable Extender order** — install normalizes extender blocks under a shared
  flock (`Cursors` → `OBS` → `Boot` → `VT` → `TTY` → `HUD`) so quiet / itemised
  enables don’t race or shuffle the menu.

## Layout: starter or yours

OmaHud is a MangoHud plugin, not a Goverlay front-end. It never edits Goverlay’s
files and does not ask you to use its color pickers.

If `~/.config/MangoHud/MangoHud.conf` is missing, `omahud set` / `omahud sync`
writes a starter once:

- top-left position, `legacy_layout=0`, font size 20
- GPU / CPU / VRAM / RAM / FPS summary rows with load bars
- `core_load` + `core_bars` for CPU0…CPUn
- frametime graph, plus load and FPS color ramps

The file is ordinary MangoHud config after that: edit metrics, position,
keybinds, or delete rows freely. Later theme switches only rewrite its `*_color`
keys. `omahud clear` returns the starter to its neutral colors but keeps the
layout, so it is safe to use as a reset.

Already have a conf? OmaHud leaves the layout alone and patches only color keys
that are already present. It never adds metrics to a file you tuned.

OmaHud does not pull MangoHud. Omarchy 4.6 has the official path:
`omarchy-install-gaming-tools` installs `mangohud`, `gamescope` and `gamemode`
(`lib32-mangohud` on x86), adds you to the `gamemode` group, and prints the
launch options. Run that first, then come back for paint. If you use Goverlay to
shape metrics, that is fine — OmaHud owns the paint and repaints on the next
sync, but it no longer writes Goverlay’s `gameconfig` copies.

## Mockups: top-left over a themed PasCube field

MangoHud has no theme format to draw from — only a conf. We do not ask theme
authors for HUD screenshots. Pillow redraws the starter silhouette and the
PasCube field from every `colors.toml`, so each tile looks like that theme’s game
rather than the same grey frame with different ink.

1. Draw the top-left panel in `lib/omahud.py` (SAFE_X / SAFE_Y inset), with
   GPU/VRAM/CPU/RAM/FPS rows, CPU0…CPU7 core rows and a frametime strip.
2. Recolor the HUD from that theme’s MangoHud color map and tint the PasCube
   field/floor/cube from the theme background, foreground and accent.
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
   If there is no conf, it writes the starter layout first; otherwise it patches
   only the color keys already present.
3. `~/.config/omarchy/hooks/theme-set.d/omahud` runs `omahud-sync` after every
   desktop theme change.

Existing conf shape stays yours; if there is no conf, OmaHud gives you the
starter top-left layout once. Full-file MangoHud packs (layout + colors smashed
together) are a different tooling class. OmaHud keeps the split.

CLI:

```sh
omahud list
omahud show tokyo-night
omahud set tokyo-night      # pin HUD to that palette
omahud sync                 # follow current Omarchy theme
omahud clear                # restore pre-OmaHud colors
omahud preview              # warm all mockups
omahud switcher             # picker → prints slug
omahud current
```

## Disable vs remove

| Action | What happens |
|--------|----------------|
| `omarchy plugin disable …` | Shell service stops. **Theme-set hook still runs** — HUD colors keep syncing on every desktop theme flip. |
| `./uninstall.sh` then disable / remove | Runs `omahud clear` first (restores each modified MangoHud.conf from its own pre-OmaHud color snapshot — normal after any themed apply), then removes menu, hook, and cache/state. Full wipe / family wipe do the same clear. Only if you never applied (no bak) is there nothing to restore. Quiet Service only restores what was already armed — after wipe that’s nothing until a loud install. Optional TTY y/N for `pkg drop` of packages this install recorded pulling. A generated starter layout stays (clear only restores its neutral colors). |
| `omahud clear` | Restores each modified MangoHud.conf from its own first-apply snapshot (`state/color-backups/…`). For a generated starter this returns its neutral colors and keeps the layout. Uninstall / full wipe do this automatically when the backup is present. |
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

- **No conf yet** — OmaHud writes one starter top-left layout on the first
  `set` / `sync`. It does not pull MangoHud, so install the overlay through
  Omarchy’s gaming-tools installer first or afterwards.
- **Existing confs stay layout-only** — only color keys already present are
  rewritten. If you want the starter metrics, move your conf aside once and run
  `omahud set <theme>`.
- **Uninstall / clear / full wipe** — restore per-config color backups (snapshot
  taken once per file before the first retint). A generated starter keeps its
  layout; only the paint returns to the neutral baseline.
- **Not a MangoHud howto** — 32-bit libs, Steam / Lutris / gamescope / gamemode
  launch chains, etc. are assumed knowledge.
- **Mockups ≠ your layout** — tiles draw the starter top-left silhouette for
  *tint*; an existing conf keeps whatever metrics layout you already configured.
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
  [Chroma](https://github.com/AlxWolfenstein97/chroma).
- Theme that first proved the full-file `.tpl` was the wrong shape:
  [Asphalt Legends](https://github.com/AlxWolfenstein97/omarchy-asphalt-legends-theme)
  (now points here for MangoHud).
- [MangoHud](https://github.com/flightlessmango/MangoHud) — overlay and config
  format; we only write its layout once (when missing) and repaint colors.
- [Omarchy](https://omarchy.org/) — theme pipeline, Appearance menu image picker,
  and `theme-set` hooks this plugin hooks into.

## License

MIT — see [LICENSE](LICENSE).
