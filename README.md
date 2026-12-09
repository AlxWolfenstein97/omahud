# OmaHud

**Omarchy themes your desktop. OmaHud retints MangoHud — colors only —
so Goverlay (or your hand-tuned conf) keeps owning metrics, layout, and
keybinds. Change theme mid-match and the overlay follows; no game restart.**

![OmaHud — MangoHud color mockup](preview.png)

Stock Omarchy paints Hyprland, the terminal, and (with Chroma) your GTK apps.
MangoHud stayed on whatever palette you last saved in Goverlay — or got
**smashed** when a theme dropped a full `mangohud.conf.tpl` over the whole file
(Asphalt-era experiments, Catppuccin Mango packs). Your desktop wore Hackerman
neon; the HUD either ignored it or wiped your metrics layout on every switch.

OmaHud closes that gap the same way Appearance → Unlock works for Plymouth: a labelled image
picker, one mockup per installed theme, and an apply step that only rewrites
existing `*_color` keys. Pick once, or let `omarchy theme set` keep the HUD in
lockstep forever after — **live, in-game**, with no restart. Layout stays yours;
only the paint follows the theme.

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
| Extreme compatibility | Stock + user + foreign themes all appear in the picker automatically. |
| Colors only | Rewrite existing `*_color` keys (including load / FPS triples if you turned those on). Never invent metrics or hotkeys. |
| Goverlay / traps | Not a how-to-HUD guide — skip color pickers, know what we paint. See below. |
| Live reload | Patch the conf; MangoHud picks it up mid-session. No game restart to judge a tint. |
| Carousel-safe | Mockups are 1536×864 with ~8% side inset so the Appearance tile crop does not chop labels. |
| Snappy pickers | Mockups warm in parallel across CPU cores and **skip tiles whose `colors.toml` (and layout version) haven’t changed** — reopen is near-instant. On par with Omarchy’s stock Appearance carousels. |

The applied conf *is* your real MangoHud file — only the paint moves. Picker art
traces a PasCube / middle-left metrics silhouette (True Theme Vibe), same idea as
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
  `~/.config/omarchy/themes` or `$OMARCHY_PATH/themes`.
- **Mockups** — middle-left 3-col metrics panel + frametime graph on a PasCube-ish
  field, colored from that theme’s palette (carousel-safe inset).
- **Colors-only patch** — existing `*_color` keys in the global conf (and
  Goverlay’s copies by default), including `gpu_load_color` / `cpu_load_color` /
  `fps_color` when those lines are already there. You decide how much color
  lives in the HUD by what Goverlay (or the conf) enables; we only repaint keys
  that exist. Layout stays yours — traps below.
- **Catppuccin-aligned slots** — where Catppuccin’s MangoHud port defines one:
  GPU green, CPU accent/blue, RAM pink, engine/wine red, frametime green, and
  load ramps text→orange→red. VRAM has no official slot, so it uses cyan to
  stay distinct from RAM.
- **Live in-game retint** — MangoHud re-reads the conf; no game restart.
- **theme-set hook** — `omarchy theme set …` keeps HUD colors in step.
- **Escape hatches** — `omahud clear`, or a Goverlay color preset (see traps).
- **Stable Extender order** — install normalizes extender blocks under a shared
  flock (`Cursors` → `OBS` → `Boot` → `VT` → `TTY` → `HUD`) so quiet / itemised
  enables don’t race or shuffle the menu.

## Goverlay / MangoHud: traps (not a how-to)

You are here because you already run the overlay and want it **looking** like
Omarchy — not because you need a “how do I HUD” tutorial. MangoHud is one of
those tools you should already know a bit: 32-bit bits when you need them,
loading it (often chained with gamemode / gamescope / other Steam launch
options), Lutris wiring outside Steam, and so on. That is why we **do not pull**
`mangohud` or `goverlay` (same idea as OmaOBS not pulling OBS). Optional if you
already run Mango; this plugin is the same deal.
OmaHud only pulls **Pillow** for the Appearance carousel. For the overlay itself,
Omarchy 4.6 already has the official path: `omarchy-install-gaming-tools`
installs `mangohud`, `gamescope` and `gamemode` (`lib32-mangohud` on x86), adds
you to the `gamemode` group, and prints the launch options. OmaHud does not
duplicate that installer; run it first, shape your layout in Goverlay if you
want, then use OmaHud for paint only.

[Goverlay](https://github.com/benjamimgois/goverlay) is still the sane place to
shape metrics/layout so you are not hand-editing the conf. This section is so
you do **not** waste time or walk into OmaHud-specific traps:

| Trap | Reality |
|------|---------|
| Fiddling Goverlay **color** pickers every theme change | Pointless for day-to-day theme matching — OmaHud owns paint from `colors.toml`. Use Goverlay for metrics, graphs, position, keybinds, and which **load / FPS color ramps** are even enabled. |
| Expecting a flat one-color HUD | If you turned on `gpu_load_change` / `cpu_load_change` / `fps_color_change` (or left a preset that did), we retint those status ramps too: load runs text→orange→red, FPS runs red→yellow→green. Same keys land in Goverlay’s copies when you reopen the GUI. |
| Expecting OmaHud to install or teach MangoHud | No. Bring your own overlay; we only retint an existing conf. |
| Assuming every per-game conf gets painted | We touch `~/.config/MangoHud/MangoHud.conf` and, by default, Goverlay’s `gameconfig/*/MangoHud.conf` (so its GUI pickers match). Hand-rolled paths / launch-option confs **outside** that tree are on you. |
| Saving a Goverlay color preset then wondering why theme paint vanished | Intentional escape: Stock / Simple White / Afterburner / GOverlay puts non-theme colors back (layout kept). Next sync / Appearance pick restores Omarchy paint. Prefer `omahud clear` for the pre-OmaHud snapshot. |
| Expecting Goverlay’s *app* chrome to theme | Out of scope (same stop-line as Chroma leftovers). Only MangoHud `*_color` keys move. |

Opt out of the Goverlay `gameconfig` retint with
`touch ~/.local/state/omarchy/omahud/no-goverlay-sync` (or `OMAHUD_SYNC_GOVERLAY=0`)
if you only want the global conf touched.

## Mockups: True Theme Vibe (PasCube silhouette)

MangoHud has no theme format to draw from — only a conf. We do not ask theme
authors for HUD screenshots. One live PasCube capture locks the metrics
silhouette; Pillow recolors that panel from every `colors.toml`.

**How it was done**

1. Capture live `mangohud pascube` with the user’s middle-left Goverlay layout
   (**Hackerman** colors).
2. Trace that chrome in `lib/omahud.py` (SAFE_X / SAFE_Y inset), then recolor
   from each theme’s MangoHud color map.
3. Light themes get a near-opaque panel + contrast boost on the **tile only** so
   Latte pastels stay readable in the carousel; dark themes keep the raw palette.
   Apply always uses the raw `colors.toml` map.

**Compare — live PasCube vs generated mockup (same silhouette):**

| Real HUD (PasCube) | OmaHud mockup |
| --- | --- |
| ![Real MangoHud on PasCube — middle-left layout](reference-mangohud-pascube.png) | ![OmaHud mockup — middle-left 3-col panel from colors.toml map](preview.png) |

Hero above is the live-shaped mockup on Hackerman. Picker tiles are the drawn
mockups. (`MANGOHUD_CONFIGFILE` + conf with `no_display` stripped for shots —
bare `MANGOHUD_CONFIG=…` alone falls back to stock top-left chrome.)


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
else still needs it — e.g. you installed Goverlay after we pulled Pillow — that’s fine):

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
2. On selection, `bin/omahud-set` maps `colors.toml` → MangoHud color keys and
   patches them in place (live conf **and** Goverlay’s GUI copies by default).
3. `~/.config/omarchy/hooks/theme-set.d/omahud` runs `omahud-sync` after every
   desktop theme change.

Shape stays with your conf / Goverlay; paint stays with OmaHud — traps above.
Full-file MangoHud packs (layout + colors smashed together) are a different
tooling class. OmaHud keeps the split.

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

## Fresh VM smoke test

```sh
omarchy plugin add https://github.com/AlxWolfenstein97/omahud.git --enable
# Appearance → Extenders → MangoHud appears without a shell restart; carousel tiles warm (needs python-pillow)
# Pick a loud theme; confirm the surface updates (MangoHud colors sync; goverlay optional)
# plugin add alone + reboot → quiet restores wiring only; run install.sh / arm-all for deps/hooks
# Parallel install.sh: shared Pillow flock; siblings only ask for their own missing pkgs
# ./uninstall.sh → this TTY: omahud clear (color snapshot) + optional pkg drop
# Skip pkg prompts (n) + disable → reinstall → uninstall again → answer y if you want drops
# With mangohud/goverlay kept, Pillow drop may fail — fine; clear/uninstall still work without Pillow
```

## Disable vs remove

| Action | What happens |
|--------|----------------|
| `omarchy plugin disable …` | Shell service stops. **Theme-set hook still runs** — HUD colors keep syncing on every desktop theme flip. |
| `./uninstall.sh` then disable / remove | Runs `omahud clear` first (restores each modified MangoHud.conf from its own pre-OmaHud color snapshot — normal after any themed apply), then removes menu, hook, and cache/state. Full wipe / family wipe do the same clear. Only if you never applied (no bak) is there nothing to restore. Quiet Service only restores what was already armed — after wipe that’s nothing until a loud install. Optional TTY y/N for `pkg drop` of packages this install recorded pulling. Hardened contrast / goverlay sync kept — not reverted. |
| `omahud clear` | Restores each modified MangoHud.conf from its own first-apply snapshot (`state/color-backups/…`). Uninstall / full wipe do this automatically when the backup is present. |
| `omarchy pkg drop python-pillow` | Optional — only if this install recorded pulling it; may fail/stay if something else still requires it. TTY prompts show why + `pacman Required By`. |

Quiet Service install (`--quiet`): restores already-armed wiring only. Deps + menu consent come from interactive `install.sh`, `--yes`, or
family `arm-all-family.sh`. Menu written only if `// omahud:start` markers are
missing; also scrubs orphan Extender rows for siblings removed without `uninstall.sh`.

Theme-set hooks are ownership-marked (`# omahud:managed-hook v1`). A same-named
hook from another project is never mistaken for ours: the installer backs it up
to `omahud.pre-omahud.<timestamp>` before replacing it, and uninstall leaves it
in place. Only a marked hook (or a pre-marker OmaHud hook) is replaced or
removed.

**Full wipe** — one shot (`--yes` skips pkg Y/n, ledger-only drops of packages this install recorded pulling (may fail and stay if something else still needs them — e.g. Goverlay after Pillow), and removes the plugin).
MangoHud / Goverlay stay — we never pulled them:

```sh
~/.config/omarchy/plugins/io.github.alxwolfenstein97.omahud/uninstall.sh --yes
```

## Limits, honestly

- **No conf yet** — we never pull MangoHud; sync is a no-op until
  `~/.config/MangoHud/MangoHud.conf` exists.
- **Uninstall / clear / full wipe** — restore per-config color backups (snapshot taken once per file
  before the first retint). That is the paint teardown. Only if bak was never
  written (never applied) is there nothing to put back.
- **Not a MangoHud howto** — 32-bit libs, Steam / Lutris / gamescope / gamemode
  launch chains, etc. are assumed knowledge. See **Goverlay / MangoHud: traps**.
- **Color pickers in Goverlay** — don’t use them for theme matching; saving a
  preset is only an escape hatch until the next sync.
- **Game-specific confs** — global + Goverlay `gameconfig/*` by default; custom
  paths outside that are on you.
- **Goverlay’s own chrome** — not themed. Only MangoHud `*_color` keys move.
- **Mockups ≠ live layout** — tiles trace a PasCube middle-left silhouette for
  *tint*; your real metrics layout is whatever you already configured.
- **Light-theme tiles** — carousel art may darken weak pastels for readability;
  the live overlay still uses the raw `colors.toml` map.

## Check

```sh
bash ~/.config/omarchy/plugins/io.github.alxwolfenstein97.omahud/check.sh
```

## Credits

- **Layout reference:** [`reference-mangohud-pascube.png`](reference-mangohud-pascube.png)
  — live `mangohud pascube` with the user’s middle-left metrics layout
  (**Hackerman** colors). Mockups trace that 3-col panel + frametime graph.
- Sibling extenders: [OmaOBS](https://github.com/AlxWolfenstein97/omaobs),
  [OmaCursor](https://github.com/AlxWolfenstein97/omacursor),
  [OmaBoot](https://github.com/AlxWolfenstein97/omaboot),
  [OmaVT](https://github.com/AlxWolfenstein97/omavt),
  [OmaTTY](https://github.com/AlxWolfenstein97/omatty),
  [Chroma](https://github.com/AlxWolfenstein97/chroma).
- Theme that first proved the full-file `.tpl` was the wrong shape:
  [Asphalt Legends](https://github.com/AlxWolfenstein97/omarchy-asphalt-legends-theme)
  (now points here for MangoHud).
- [MangoHud](https://github.com/flightlessmango/MangoHud) +
  [Goverlay](https://github.com/benjamimgois/goverlay) — metrics UI; we only
  touch the paint.
- [Omarchy](https://omarchy.org/) — theme pipeline, Appearance menu image picker, and
  `theme-set` hooks this plugin hooks into.

## License

MIT — see [LICENSE](LICENSE).
