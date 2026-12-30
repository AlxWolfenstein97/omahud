# OmaHud

**MangoHud, the in-game overlay that shows FPS and temperatures, wears your
Omarchy theme. Switch themes in the middle of a match and the overlay follows,
with no game restart. Only the colors change: the layout stays MangoHud's own,
or yours.**

Catppuccin-inspired: the colors follow [Catppuccin's MangoHud port](https://github.com/catppuccin/mangohud), and it works with every Omarchy theme.

![OmaHud: MangoHud's default overlay in Hackerman colors](preview.png)

## Install

OmaHud colors MangoHud, so install MangoHud first: pick **Install > Gaming >
Gaming Tools** in the Omarchy menu. It installs
MangoHud, Gamescope and GameMode and shows you the Steam launch options to use.

Then add OmaHud by pasting this into a terminal:

```bash
omarchy plugin add https://github.com/AlxWolfenstein97/omahud.git --enable
~/.config/omarchy/plugins/io.github.alxwolfenstein97.omahud/install.sh
```

The second line asks before it adds a Game Overlay entry to your Appearance menu
and keeps the overlay in step with theme switches. If Pillow (`python-pillow`,
which draws the picker's pictures) isn't installed yet, it offers to install
that too. Add `--yes` to answer yes to everything.

## Use it

- **Switch themes as usual.** The overlay picks up the new colors on its own,
  even while a game is running.
- **Pick a look by hand** in **Appearance > Extenders > Game Overlay**. It's the
  same image picker as Theme and Background, with one picture per installed
  theme.
- **Mix themes.** Pick a different theme there than your desktop's, and the
  overlay keeps it when you change the desktop theme. A light overlay can read
  better over a bright game while your desktop stays dark. Pick your desktop's own
  theme again to follow it once more.

## Your own layout

With no MangoHud settings of your own, you get MangoHud's default overlay in
the top-left corner. To choose what it shows and where, write the settings
into `~/.config/MangoHud/MangoHud.conf`, one per line. OmaHud paints whatever
you set up there and never touches anything but colors.

Here's the layout OmaHud started with in September 2026: GPU and VRAM, CPU
and RAM, then FPS, frame time and the frametime graph, on the middle of the
left edge. Paste it at the top of
`~/.config/MangoHud/MangoHud.conf`, above OmaHud's block, as a starting point:

```ini
legacy_layout=0
position=middle-left
gpu_stats
gpu_temp
gpu_load_change
vram
cpu_stats
cpu_temp
cpu_load_change
ram
fps
fps_color_change
frametime
frame_timing
```

The picker draws whatever layout you set up, so after pasting this, every
picture in **Appearance > Extenders > Game Overlay** looks like this one, in
its own theme's colors:

![OmaHud's picture of that layout in Hackerman: GPU, VRAM, CPU, RAM, the engine row and the graph on the left, the panel trimmed to leave the cube room](preview-layout.png)

`legacy_layout=0` makes MangoHud show the rows in the order they're written.
Leave it out and VRAM and RAM move below CPU. Every setting MangoHud knows is
listed, one per line with a short note, in
`/usr/share/doc/mangohud/MangoHud.conf.example`.

### Build one with checkboxes

FixGamerHub's [MangoHud Config Generator](https://www.fixgamerhub.com/tools/mangohud-config-designer)
does this in the browser: tick the stats you want, pick a corner, watch a
sample overlay change, then copy or download the file.

Remember when Goverlay was basically this? If you're new: Goverlay started as
a small window of checkboxes that saved these same MangoHud lines. It has
since grown into a big all-in-one tool that also sets up vkBasalt's
post-processing filters, OptiScaler's upscaling and frame generation, and
more. That's great if you want all of it. If, like me, you mostly used it to
make a MangoHud config, this page does that part with nothing to install.

It's a good starting point with a few gaps, tested with the layout above
against MangoHud 0.8.4:

- **Its corner list stops at six.** `middle-left` and `middle-right` aren't
  offered. Type them into **Import .conf** instead: it flags them but keeps
  them.
- **It keeps lines it doesn't know**, such as `legacy_layout` and the
  `*_load_change` color switches, and moves them to the end of the file.
- **It sorts the stats its own way**, FPS first. With `legacy_layout=0` that
  order is what you see, so move the lines back by hand if you want them in
  the order above. Without `legacy_layout=0`, MangoHud uses its own order and
  the sorting doesn't matter.
- **Its color settings don't matter here**: OmaHud repaints the file from your
  theme anyway.

Save what it gives you as `~/.config/MangoHud/MangoHud.conf`, above OmaHud's
block if there is one, then start a game to see it.

## Turn it off or remove it

| You want to | Do this |
|-------------|---------|
| Put back the colors you had before OmaHud | `omahud clear`. It stays that way through theme switches |
| Turn OmaHud back on | `omahud follow`, or pick a theme in the picker |
| Remove OmaHud completely | `~/.config/omarchy/plugins/io.github.alxwolfenstein97.omahud/uninstall.sh --yes` |

Removing it puts your old colors back first, and deletes the settings file
again if OmaHud made it and nothing of yours is in it. MangoHud stays
installed: OmaHud never installed it.

## Good to know

- **Updating:** `omarchy update` doesn't update plugins; `omarchy plugin
  update` does. So none slips by, the end of `omarchy update` tells you
  (in the terminal and as a notification) when OmaHud or my other plugins
  have a newer version. It only looks, from a post-update hook at
  `~/.config/omarchy/hooks/post-update.d/io.github.alxwolfenstein97.omahud-update-notice`.
  `install.sh` asks first (`--yes` counts as yes); the quiet start-up never
  turns it on by itself, and it leaves alone any hook of that name it didn't
  write.
  After updating there's nothing to run: the next theme switch uses the new
  version, and the menu entry and hook refresh at your next login.
- **The pictures show your own layout.** OmaHud reads which rows your
  `MangoHud.conf` turns on (GPU and CPU with or without temperatures, VRAM,
  RAM, FPS, frame time, the frametime graph) and in which corner, and draws
  those, labeled "your layout". Anything else in the file, it skips. With no
  layout in the file, you see MangoHud's default. The numbers are made up.
- **Light themes** look a little bolder in the pictures so pale colors stay
  readable. The real overlay uses the theme's colors as they are.
- **Running games** aren't covered here: launch options, Gamescope and 32-bit
  libraries are in Omarchy's [gaming manual](https://omarchy.org/manual/gaming/).

## Siblings

Same idea for other parts of the desktop, one plugin each:
[Chroma](https://github.com/AlxWolfenstein97/chroma) (GTK apps, matched to
Qt), [OmaBoot](https://github.com/AlxWolfenstein97/omaboot) (the Limine boot
menu), [OmaVT](https://github.com/AlxWolfenstein97/omavt) (the text console),
[OmaOBS](https://github.com/AlxWolfenstein97/omaobs) (OBS Studio),
[OmaOffice](https://github.com/AlxWolfenstein97/omaoffice) (LibreOffice),
[OmaCursor](https://github.com/AlxWolfenstein97/omacursor) (the mouse
pointer), [OmaWeb](https://github.com/AlxWolfenstein97/omaweb) (websites),
[OmaSteam](https://github.com/AlxWolfenstein97/omasteam) (Steam) and
[OmaChat](https://github.com/AlxWolfenstein97/omachat) (Discord).
[OmaMenu](https://github.com/AlxWolfenstein97/omamenu) makes long names in the
Omarchy menu scroll. None of them needs another. [Chroma's
README](https://github.com/AlxWolfenstein97/chroma#why-these-plugins-exist-no-reason-left-for-gray)
tells the longer story.

<details>
<summary><strong>How it works</strong> (for marketplace review and the curious)</summary>

### What it writes

- **A link to `omahud`** in `~/.local/bin`, so the commands below work as
  written. Uninstall removes it.
- **Your `MangoHud.conf`:** color keys it already has are rewritten in place.
  The ones it lacks go into one marked block at the end
  (`# >>> omahud` … `# <<< omahud`). Metrics, position, font size and
  keybinds are never written. How see-through the panel is counts as color,
  set to 0.8 like Catppuccin's port, so light themes stay readable over a
  dark game too. With no file at all, OmaHud creates one holding
  only that block, but only once MangoHud is installed: before that nothing
  of MangoHud's is written, and the next theme switch or login colors it.
- **A color backup per file**, taken before the first retint (and again
  when you turn it back on after `omahud clear`), under
  `~/.local/state/omarchy/omahud/color-backups/`. `omahud clear`, uninstall
  and the family wipe restore from it.
- **The Appearance menu entry**, between `// omahud:start` markers. Install
  keeps the Extenders in one order (`Boot Menu`, `Console`, `OBS Studio`, `Office`, `Game Overlay`,
  `Pointer`; [Chroma's README](https://github.com/AlxWolfenstein97/chroma#the-extenders-menu) says why) under a shared lock, and removes leftover rows of siblings
  whose folder was deleted without their uninstaller.
- **A theme-set hook** at `~/.config/omarchy/hooks/theme-set.d/omahud`,
  marked `# omahud:managed-hook v1`. A same-named hook from someone else is
  backed up to `omahud.pre-omahud.<timestamp>` before it's replaced, and left
  alone on uninstall.
- **Picker pictures** in `~/.cache/omarchy/omahud/previews/`.

### Colors

Slots follow Catppuccin's MangoHud port where it defines one: GPU green, CPU
accent, RAM pink, engine and Wine red, frame time green, load ramps text to
orange to red, FPS red to yellow to green. VRAM has no official slot, so it
takes cyan to stay apart from RAM. Every key written is one MangoHud 0.8
accepts.

### Pictures

MangoHud has no theme format to draw from, and theme authors aren't asked
for screenshots. Pillow draws the overlay (in the proportions of a real 0.8
capture) over a cube scene tinted from each `colors.toml`, inside an 8% inset
so the Appearance crop doesn't cut it.

Which rows it draws comes from `read_hud_layout`. Without `legacy_layout=0`,
MangoHud keeps its default rows (GPU, CPU, the engine row with FPS and frame
time, the frametime graph) unless a line turns one off with `=0`, and adds
`vram`, `ram`, `gpu_temp` and `cpu_temp` when asked. With `legacy_layout=0`,
only the listed rows show, in file order. `position` places the panel. Color
lines are ignored. The cube always stays centered side to side, so the picker's
side stripes show it. An overlay that would reach it gets trimmed: a panel on
the left or right stops short of the cube, with the frametime caption in its
short form ("6.8–7.1 ms"). A panel in the top or bottom center can't get
narrower, so the cube moves below or above it (the theme label counts as
part of the panel), shrinking a little if the space is tight, and the floor
moves with it so the cube never floats. That covers all eight positions
MangoHud offers.

Pictures render in parallel and skip themes whose `colors.toml` and layout
haven't changed. The cache keys on the layout read from the file, not the file
itself, since every theme switch rewrites its colors. Reopening with nothing
changed takes about 60 ms, against about 10 ms for Omarchy's own theme picker.

The repo's `preview.png` is drawn with `OMAHUD_DEFAULT_LAYOUT=1`, which skips
your file, so a published picture never shows anyone's own layout.

### Setup, consent and removal

`omarchy plugin add` only copies the code. The menu entry and the hook change
your Omarchy config, so `install.sh` asks first; `--yes` answers yes to both.
When the shell starts, OmaHud's service only restores what you already agreed
to. Family shortcuts live in Chroma:
`chroma/tools/arm-all-family.sh` sets up every installed sibling, and
`chroma/tools/wipe-all-family.sh` runs each one's `uninstall.sh --yes`.

`uninstall.sh --yes` runs `omahud clear`, removes the menu entry, hook, cache
and state, removes Pillow only if this install pulled it in and nothing else
needs it, then removes the plugin. Without `--yes` it asks about the package
in the terminal. It leaves a small note at
`~/.local/state/omarchy/omahud/uninstalled` that the next install reads and
deletes; `wipe-all-family.sh --purge-tombstones` removes the notes too.
Three tiny files the Extenders plugins share to take turns on the menu
(`~/.local/state/omarchy/style-extenders/`) stay as well.

`omarchy plugin disable` stops the shell service only: the theme-set hook
keeps syncing colors until you uninstall.

### Command line

```sh
omahud list                 # themes with a colors.toml
omahud show tokyo-night     # the color keys a theme maps to
omahud set tokyo-night      # pin the overlay to that theme
omahud follow               # stop pinning, follow the desktop (and on again)
omahud sync                 # apply the pin, or the desktop's theme
omahud clear                # off: your own colors back, until follow or a pick
omahud preview              # draw every picture
omahud switcher             # open the picker, print the chosen theme
omahud current              # the theme last applied
bash ~/.config/omarchy/plugins/io.github.alxwolfenstein97.omahud/check.sh
```

A weekly job also compares the Catppuccin files those checks use with Catppuccin's current MangoHud port (`tests/upstream.txt`), so a change on their side shows up on its own. It also watches MangoHud itself: when a new MangoHud release adds or drops one of its color options (`tests/app-watch.txt`), the job fails so somebody looks.

### Credits

- [MangoHud](https://github.com/flightlessmango/MangoHud): the overlay and its
  settings format.
- [Omarchy](https://omarchy.org/): the theme pipeline, image picker and
  `theme-set` hooks.

</details>

## License

MIT, see [LICENSE](LICENSE).
