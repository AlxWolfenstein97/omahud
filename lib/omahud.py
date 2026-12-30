#!/usr/bin/env python3
"""OmaHud — Omarchy palettes → MangoHud colors (layout stays MangoHud's or yours).

Discovers every theme with a colors.toml. If no MangoHud.conf exists yet,
writes one Omarchy-style top-left config (GPU/CPU/VRAM/RAM/FPS + per-core
rows) and then repaints only its color keys. Existing hand-tuned confs keep
their layout, metrics and keybinds. Optional Appearance carousel mockups
show the tint before you apply.
"""

from __future__ import annotations

from typing import Any
import argparse
import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

import omakit
from omakit import (
    atomic_write,
    ensure_extender_parent,
    hex_to_rgb,
    input_token as _input_token,
    normalize_style_extender_menu_order,
    omarchy_path,
    parse_hex,
    pretty_name,
    preview_fresh as _preview_fresh,
    preview_meta_path as _preview_meta_path,
    prewarm_picker_cache as _prewarm_picker_cache,
    read_colors_toml,
    remove_marked,
    slugify,
    write_preview_meta as _write_preview_meta,
)


class _PilProxy:
    """Lazy PIL module stand-in — bare Image.foo works; clear needs no pillow."""

    __slots__ = ("_name", "_mod")

    def __init__(self, name: str):
        object.__setattr__(self, "_name", name)
        object.__setattr__(self, "_mod", None)

    def _load(self):
        mod = object.__getattribute__(self, "_mod")
        if mod is not None:
            return mod
        from PIL import Image as _Image, ImageDraw as _ImageDraw, ImageFont as _ImageFont

        mapping = {"Image": _Image, "ImageDraw": _ImageDraw, "ImageFont": _ImageFont}
        for key, value in mapping.items():
            object.__setattr__(globals()[key], "_mod", value)
        return object.__getattribute__(self, "_mod")

    def __getattr__(self, item: str):
        return getattr(self._load(), item)

    def __repr__(self) -> str:
        return f"<lazy PIL.{object.__getattribute__(self, '_name')}>"


Image = _PilProxy("Image")
ImageDraw = _PilProxy("ImageDraw")
ImageFont = _PilProxy("ImageFont")

PLUGIN_ID = "io.github.alxwolfenstein97.omahud"
MOCKUP_LAYOUT_VERSION = "17"
MOCKUP_SIZE = (1536, 864)
# Tint the field/cube from each palette so carousel tiles look like their
# own game instead of the same grey void with differently coloured HUD text.
MOCKUP_SCENE = "theme"
# omarchy-menu-images serves 1536×864 then crops ~8% sides into the Appearance tile —
# keep the HUD panel inside this inset or labels get chopped.
SAFE_X = 144
SAFE_Y = 64
# The mockup draws MangoHud's default top-left HUD, which is what a
# colors-only conf shows. Light themes keep more of the theme panel so dark ink stays readable
# (flat 0.55·bg+0.45·dark-field muddies Latte).
MOCKUP_BG_ALPHA = 0.5
MOCKUP_BG_ALPHA_LIGHT = 0.95
MOCKUP_LIGHT_LUMA = 160.0
# Pillow mockups lack MangoHud's AA + live outline; on *light* panels only, pull
# weak accents toward black until they clear ~AA contrast (apply colors untouched).
# Dark panels keep the raw palette — boosting them washed muted themes louder.
MOCKUP_MIN_CONTRAST = 4.5
# Keys we may retint. Multi-value keys use comma-separated RRGGBB lists.
# Existing confs only get their color keys rewritten — never inject metrics,
# layout or keybinds; keys a conf lacks go into OmaHud's marked block.
COLOR_KEYS_SINGLE = (
    "background_color",
    "text_color",
    "text_outline_color",
    "gpu_color",
    "vram_color",
    "cpu_color",
    "ram_color",
    "frametime_color",
    "engine_color",
    "wine_color",
    "media_player_color",
    "battery_color",
    "network_color",
    "io_color",
    "horizontal_separator_color",
    # How much of the game shows through the panel: part of its color, set
    # like Catppuccin's port.
    "background_alpha",
)
COLOR_KEYS_TRIPLE = (
    "gpu_load_color",
    "cpu_load_color",
    "fps_color",
    # Some presets keep fps_color_change as a bare flag + separate fps_color=…;
    # we only rewrite it when the existing line carries a value.
    "fps_color_change",
)
COLOR_KEYS = COLOR_KEYS_SINGLE + COLOR_KEYS_TRIPLE

MENU_START = "  // omahud:start"
MENU_END = "  // omahud:end"


def home() -> Path:
    return Path(os.environ.get("OMAHUD_HOME", Path.home())).expanduser()


def plugin_dir() -> Path:
    override = os.environ.get("OMAHUD_PLUGIN_DIR")
    if override:
        return Path(override).expanduser()
    return Path(__file__).resolve().parent.parent


def paths() -> dict[str, Path]:
    h = home()
    return {
        "user_themes": h / ".config/omarchy/themes",
        "stock_themes": omarchy_path() / "themes",
        "mangohud": Path(
            os.environ.get(
                "OMAHUD_MANGOHUD_CONF",
                h / ".config/MangoHud/MangoHud.conf",
            )
        ),
        "state": Path(os.environ.get("OMAHUD_STATE_DIR", h / ".local/state/omarchy/omahud")),
        "cache": Path(os.environ.get("OMAHUD_CACHE_DIR", h / ".cache/omarchy/omahud")),
        "menu": h / ".config/omarchy/extensions/omarchy-menu.jsonc",
        "hooks": h / ".config/omarchy/hooks/theme-set.d",
        "current_theme_name": h / ".local/state/omarchy/current/theme.name",
    }


def note(msg: str) -> None:
    print(f"omahud: {msg}", file=sys.stderr)


def strip_hex(value: str) -> str:
    """MangoHud wants RRGGBB without '#'."""
    return parse_hex(value, "#ffffff").lstrip("#").upper()


def theme_dir(slug: str) -> Path | None:
    return omakit.theme_dir(slug, paths()["user_themes"], paths()["stock_themes"])


def list_theme_slugs() -> list[str]:
    return omakit.list_theme_slugs(paths()["user_themes"], paths()["stock_themes"])


def current_omarchy_slug() -> str | None:
    return omakit.current_omarchy_slug(paths()["current_theme_name"])


def current_omahud_slug() -> str | None:
    current = paths()["state"] / "current"
    if current.is_file():
        return slugify(current.read_text(encoding="utf-8").strip())
    return None


def theme_mode(directory: Path, raw: dict[str, str], resolved: dict[str, str]) -> str:
    """light or dark, decided the way Omarchy decides it (omarchy-theme-color):
    the mode key, then a light.mode file, then the background's brightness."""
    mode = resolved.get("mode", "")
    if mode in ("light", "dark"):
        return mode
    mode = raw.get("mode", raw.get("theme_type", ""))
    if mode in ("light", "dark"):
        return mode
    if (directory / "light.mode").is_file():
        return "light"
    r, g, b = omakit.hex_to_rgb(parse_hex(raw.get("background", ""), "#1a1b26"))
    return "light" if r + g + b > 382 else "dark"


def palette_from_theme(slug: str) -> dict[str, str]:
    """Map colors.toml → MangoHud color slots (RRGGBB, no '#')."""
    directory = theme_dir(slug)
    if directory is None:
        raise FileNotFoundError(f"theme not found or missing colors.toml: {slug}")
    raw = read_colors_toml(directory / "colors.toml")
    resolved = omakit.resolved_colors(directory / "colors.toml")
    light = theme_mode(directory, raw, resolved) == "light"
    bg = parse_hex(raw.get("background", ""), "#1a1b26")
    fg = parse_hex(raw.get("bright_foreground", raw.get("foreground", "")), "#c0caf5")
    accent = parse_hex(raw.get("accent", raw.get("blue", "")), "#7aa2f7")
    green = parse_hex(raw.get("green", ""), "#9ece6a")
    yellow = parse_hex(raw.get("yellow", ""), "#e0af68")
    # Omarchy computes the shades a theme leaves out; use its value, never
    # another theme's.
    orange = parse_hex(raw.get("orange", "") or resolved.get("orange", ""), "#f6b6ab")
    red = parse_hex(raw.get("red", ""), "#f7768e")
    cyan = parse_hex(raw.get("cyan", ""), "#7dcfff")
    magenta = parse_hex(raw.get("magenta", ""), "#bb9af7")
    surface = raw.get("selection_background", raw.get("selection", "")) if light \
        else raw.get("lighter_background", "")
    outline = parse_hex(surface, omakit.mix(bg, fg, 0.12))
    # Slot semantics follow Catppuccin's MangoHud port where it has an opinion:
    # GPU green, CPU accent/blue, RAM pink, engine/wine red, frametime green,
    # and load ramps text → peach/orange → red. VRAM has no official slot, so
    # use cyan to stay distinct from RAM.
    return {
        "background_color": strip_hex(bg),
        "text_color": strip_hex(fg),
        "gpu_color": strip_hex(green),
        "vram_color": strip_hex(cyan),
        "cpu_color": strip_hex(accent),
        "ram_color": strip_hex(magenta),
        "frametime_color": strip_hex(green),
        "engine_color": strip_hex(red),
        "wine_color": strip_hex(red),
        "media_player_color": strip_hex(accent),
        "battery_color": strip_hex(green),
        "network_color": strip_hex(cyan),
        "io_color": strip_hex(yellow),
        "gpu_load_color": ",".join(strip_hex(c) for c in (fg, orange, red)),
        "cpu_load_color": ",".join(strip_hex(c) for c in (fg, orange, red)),
        # fps_color is low→high (red, yellow, green) in typical presets
        "fps_color": ",".join(strip_hex(c) for c in (red, yellow, green)),
        "fps_color_change": ",".join(strip_hex(c) for c in (red, yellow, green)),
        # Catppuccin's port outlines text in surface0: one surface step from
        # the background toward the text. Omarchy's role for that step is
        # lighter_background in dark themes and selection in light ones.
        "text_outline_color": strip_hex(outline),
        "horizontal_separator_color": strip_hex(magenta),
        # Catppuccin's port: 0.8 in every flavor.
        "background_alpha": "0.8",
        # mockup helpers (with #)
        "_bg": bg,
        "_fg": fg,
        "_accent": accent,
        "_green": green,
        "_yellow": yellow,
        "_red": red,
        "_cyan": cyan,
        "_magenta": magenta,
        "_darker": parse_hex(raw.get("darker_background", raw.get("dark_background", "")), "#11111b"),
        "_slug": slugify(slug),
        "_name": pretty_name(slug),
    }


# Colors the user's conf lacks go into one marked block at the end, so every
# conf (or none at all) gets the full palette without OmaHud adding layout:
# MangoHud keeps its own default layout or the user's. Keys the conf already
# has are rewritten in place instead.
BLOCK_START = "# >>> omahud: theme colors this conf did not set (managed, rewritten on theme switch) >>>"
BLOCK_END = "# <<< omahud <<<"
BLOCK_KEYS = COLOR_KEYS_SINGLE + ("gpu_load_color", "cpu_load_color", "fps_color")


def strip_block(text: str) -> str:
    pattern = re.escape(BLOCK_START) + r".*?" + re.escape(BLOCK_END) + r"\n?"
    return re.sub(r"\n*" + pattern, "\n", text, flags=re.S).rstrip("\n") + ("\n" if text.strip() else "")


def created_marker() -> Path:
    return paths()["state"] / "created-conf"


def mangohud_conf_path() -> Path:
    return paths()["mangohud"]


def mangohud_targets() -> list[Path]:
    """The live MangoHud conf. Goverlay is not touched."""
    return [mangohud_conf_path()]


def color_backup_path(conf: Path) -> Path:
    """Stable per-config backup path under state/color-backups/."""
    state = paths()["state"]
    # Encode absolute path so primary + legacy Goverlay gameconfigs stay distinct.
    key = str(conf.resolve()).replace("/", "_").lstrip("_")
    return state / "color-backups" / f"{key}.bak"


def backup_colors_once(conf: Path, text: str) -> None:
    """Snapshot color keys for this conf once (before first OmaHud retint)."""
    bak = color_backup_path(conf)
    path_side = bak.with_suffix(".path")
    if bak.is_file():
        if not path_side.is_file():
            path_side.write_text(str(conf.resolve()) + "\n", encoding="utf-8")
        return
    # Migrate legacy single colors.bak onto the primary conf only.
    legacy = paths()["state"] / "colors.bak"
    primary = mangohud_conf_path()
    if legacy.is_file() and conf.resolve() == primary.resolve() and not bak.is_file():
        bak.parent.mkdir(parents=True, exist_ok=True)
        atomic_write(bak, legacy.read_text(encoding="utf-8"))
        path_side.write_text(str(conf.resolve()) + "\n", encoding="utf-8")
        return
    lines = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key = stripped.split("=", 1)[0].strip()
        if key in COLOR_KEYS:
            lines.append(stripped)
    if lines:
        bak.parent.mkdir(parents=True, exist_ok=True)
        atomic_write(bak, "\n".join(lines) + "\n")
        path_side.write_text(str(conf.resolve()) + "\n", encoding="utf-8")


def patch_mangohud_colors(
    conf: Path, colors: dict[str, str], *, fill_missing: bool = True
) -> tuple[int, bool]:
    """Rewrite color keys in place; put missing ones in OmaHud's block.

    Returns (keys written, changed). Nothing but color keys is ever added, so
    layout, metrics and keybinds stay MangoHud's or the user's.
    """
    original = conf.read_text(encoding="utf-8") if conf.is_file() else ""
    if not conf.is_file() and fill_missing:
        created_marker().parent.mkdir(parents=True, exist_ok=True)
        atomic_write(created_marker(), str(conf.resolve()) + "\n")
    if fill_missing:  # painting, not restoring; OmaHud's own block isn't yours
        backup_colors_once(conf, strip_block(original))
    out: list[str] = []
    present: set[str] = set()
    replaced = 0
    for line in strip_block(original).splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            key = stripped.partition("=")[0].strip()
            if key in COLOR_KEYS and key in colors:
                indent = line[: len(line) - len(line.lstrip())]
                out.append(f"{indent}{key}={colors[key]}")
                present.add(key)
                replaced += 1
                continue
        out.append(line)
    missing = [k for k in BLOCK_KEYS if k in colors and k not in present] if fill_missing else []
    if missing:
        while out and not out[-1].strip():
            out.pop()
        if out:
            out.append("")
        out.append(BLOCK_START)
        out.extend(f"{k}={colors[k]}" for k in missing)
        out.append(BLOCK_END)
    new_text = "\n".join(out) + ("\n" if out else "")
    if new_text == original:
        return replaced + len(missing), False
    conf.parent.mkdir(parents=True, exist_ok=True)
    atomic_write(conf, new_text)
    return replaced + len(missing), True


def mangohud_present() -> bool:
    """MangoHud is installed, or has a config folder of its own already."""
    return shutil.which("mangohud") is not None or mangohud_conf_path().parent.is_dir()


def apply_theme(slug: str, *, quiet: bool = False) -> int:
    slug = slugify(slug)
    if not mangohud_present():
        # No MangoHud: nothing of MangoHud's is written. Install it and the
        # next theme switch or login colors it.
        if not quiet:
            note("MangoHud isn't installed (Gaming Tools in Omarchy's Install menu); nothing to color yet")
        return 3
    colors = palette_from_theme(slug)
    created = not mangohud_conf_path().is_file()
    targets = mangohud_targets()

    total = 0
    any_changed = False
    touched: list[str] = []
    for conf in targets:
        n, changed = patch_mangohud_colors(conf, colors)
        total += n
        if changed:
            any_changed = True
            touched.append(str(conf))

    state = paths()["state"]
    state.mkdir(parents=True, exist_ok=True)
    atomic_write(state / "current", slug + "\n")
    if not quiet:
        label = pretty_name(slug)
        if any_changed:
            note(f"retinted {total} color key(s) ← {label}")
            for path in touched:
                note(f"  {path}")
            if created:
                note("MangoHud.conf created with colors only — MangoHud keeps its default layout")
            else:
                note("layout / metrics / keybinds untouched")
        else:
            note(f"already matching {label} ({total} color key(s) across {len(targets)} file(s))")
    return 0


def _load_color_bak(bak: Path) -> dict[str, str]:
    restored: dict[str, str] = {}
    for line in bak.read_text(encoding="utf-8").splitlines():
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        restored[key.strip()] = value.strip()
    return restored


def restore_backup(*, quiet: bool = False) -> int:
    state = paths()["state"]
    backups_dir = state / "color-backups"
    legacy = state / "colors.bak"
    # Ensure legacy single bak is visible as the primary conf's backup.
    primary = mangohud_conf_path()
    if legacy.is_file():
        migrated = color_backup_path(primary)
        if not migrated.is_file():
            migrated.parent.mkdir(parents=True, exist_ok=True)
            atomic_write(migrated, legacy.read_text(encoding="utf-8"))
            migrated.with_suffix(".path").write_text(
                str(primary.resolve()) + "\n", encoding="utf-8"
            )

    # Every conf OmaHud may have painted: the live one plus any older target
    # (Goverlay copies from early versions) recorded next to its backup.
    confs: dict[Path, Path | None] = {primary: None}
    if backups_dir.is_dir():
        for bak in sorted(backups_dir.glob("*.bak")):
            path_side = bak.with_suffix(".path")
            if path_side.is_file():
                text = path_side.read_text(encoding="utf-8").strip()
                if text:
                    confs[Path(text)] = bak
    if confs[primary] is None and color_backup_path(primary).is_file():
        confs[primary] = color_backup_path(primary)

    total = 0
    any_changed = False
    for conf, bak in confs.items():
        if not conf.is_file():
            continue
        restored = _load_color_bak(bak) if bak else {}
        n, changed = patch_mangohud_colors(conf, restored, fill_missing=False)
        # Your colors are back in the conf; turning it on again saves them afresh.
        if bak:
            bak.unlink(missing_ok=True)
            bak.with_suffix(".path").unlink(missing_ok=True)
        if conf == primary:
            legacy.unlink(missing_ok=True)
        total += n
        any_changed = any_changed or changed

    # A conf OmaHud created holds nothing of the user's once the block is gone:
    # remove it so MangoHud is back to having no conf at all.
    marker = created_marker()
    removed = False
    if marker.is_file():
        made = Path(marker.read_text(encoding="utf-8").strip())
        try:
            leftover = [
                line for line in made.read_text(encoding="utf-8").splitlines()
                if line.strip() and not line.strip().startswith("#")
            ]
        except OSError:
            leftover = ["?"]
        if not leftover:
            made.unlink(missing_ok=True)
            removed = True
        marker.unlink(missing_ok=True)

    current = state / "current"
    if current.is_file():
        current.unlink()
    if not quiet:
        if removed:
            note("removed the colors-only MangoHud.conf OmaHud created")
        note(f"restored {total} color key(s)" + (" (changed)" if any_changed else ""))
    return 0


# --------------------------------------------------------------------------- mockups


@lru_cache(maxsize=None)
def try_ui_font(size: int) -> ImageFont.ImageFont:
    for path in (
        "/usr/share/fonts/TTF/DejaVuSansMono.ttf",
        "/usr/share/fonts/TTF/DejaVuSans.ttf",
        "/usr/share/fonts/noto/NotoSans-Regular.ttf",
    ):
        if Path(path).is_file():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def preview_path(slug: str) -> Path:
    return paths()["cache"] / "previews" / f"{slugify(slug)}.png"


def _preview_fingerprint(slug: str) -> str:
    directory = theme_dir(slug)
    colors = (directory / "colors.toml") if directory else None
    # Keyed on the layout read from MangoHud.conf, not the file itself: every
    # theme switch rewrites its colors, which must not redraw every picture.
    hud = json.dumps(read_hud_layout(), sort_keys=True)
    return (
        f"layout:{MOCKUP_LAYOUT_VERSION}|colors:{_input_token(colors)}|id:{slugify(slug)}"
        f"|hud:{hashlib.sha256(hud.encode()).hexdigest()[:16]}"
    )


# --------------------------------------------------------------- your layout
# The picker draws the overlay your MangoHud.conf asks for: which rows, in
# which order, in which corner. Only the parts OmaHud can draw are read; the
# rest of the file is ignored. Repo pictures use MangoHud's default
# (OMAHUD_DEFAULT_LAYOUT=1), so nobody's own layout ends up published.
HUD_ROWS = ("gpu_stats", "cpu_stats", "vram", "ram", "fps", "frametime", "frame_timing")
HUD_DEFAULT_ON = ("gpu_stats", "cpu_stats", "fps", "frametime", "frame_timing")
HUD_POSITIONS = (
    "top-left", "top-right", "middle-left", "middle-right",
    "bottom-left", "bottom-right", "top-center", "bottom-center",
)


def _default_layout_only() -> bool:
    return os.environ.get("OMAHUD_DEFAULT_LAYOUT") == "1"


def read_hud_layout(path: Path | None = None) -> dict[str, Any]:
    """Rows, temperatures and position from a MangoHud.conf.

    Without ``legacy_layout=0`` MangoHud keeps its defaults on (unless a
    line turns one off with ``=0``) and adds what the file asks, in its own
    order. With ``legacy_layout=0`` only the listed rows show, in file order.
    """
    layout: dict[str, Any] = {
        "rows": list(HUD_DEFAULT_ON), "gpu_temp": False, "cpu_temp": False,
        "position": "top-left", "custom": False,
    }
    if path is None:
        if _default_layout_only():
            return layout
        path = mangohud_conf_path()
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return layout
    values: dict[str, str] = {}
    order: list[str] = []
    for raw in lines:
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if key.endswith("_color") or key.endswith("_color_change"):
            continue
        if key not in values:
            order.append(key)
        values[key] = value
    on = lambda k: k in values and values[k] not in ("0", "false")  # noqa: E731
    known = [k for k in order if k in HUD_ROWS or k in ("gpu_temp", "cpu_temp", "position", "legacy_layout")]
    if not known:
        return layout
    layout["custom"] = True
    if values.get("legacy_layout") == "0":
        rows = [k for k in order if k in HUD_ROWS and on(k)]
    else:
        rows = [k for k in HUD_ROWS if (k in HUD_DEFAULT_ON and values.get(k) not in ("0", "false")) or on(k)]
    layout["rows"] = rows
    layout["gpu_temp"] = on("gpu_temp")
    layout["cpu_temp"] = on("cpu_temp")
    if values.get("position") in HUD_POSITIONS:
        layout["position"] = values["position"]
    return layout


def save_png_atomic(img: Image.Image, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{dest.name}.", suffix=".png", dir=dest.parent)
    try:
        os.close(fd)
        img.save(tmp, format="PNG", compress_level=3)
        os.replace(tmp, dest)
    finally:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass


def _rgb_strip(value: str) -> tuple[int, int, int]:
    return hex_to_rgb("#" + value.lstrip("#"))


def _luma(rgb: tuple[int, int, int]) -> float:
    return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]


def _rel_chan(c: int) -> float:
    s = c / 255.0
    return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4


def _rel_luma(rgb: tuple[int, int, int]) -> float:
    return 0.2126 * _rel_chan(rgb[0]) + 0.7152 * _rel_chan(rgb[1]) + 0.0722 * _rel_chan(rgb[2])


def _contrast_ratio(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
    la, lb = _rel_luma(a), _rel_luma(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def _blend(fg: tuple[int, int, int], bg: tuple[int, int, int], alpha: float) -> tuple[int, int, int]:
    a = max(0.0, min(1.0, alpha))
    return tuple(int(round(fg[i] * a + bg[i] * (1.0 - a))) for i in range(3))


def _mockup_ink(
    fill: tuple[int, int, int],
    panel: tuple[int, int, int],
    *,
    light_panel: bool,
) -> tuple[int, int, int]:
    """Darken weak accents on light mock panels only.

    Latte pastels fail AA on cream; dark themes already read and must stay on
    the raw palette or muted greens/reds get lifted toward neon.
    """
    if not light_panel or _contrast_ratio(fill, panel) >= MOCKUP_MIN_CONTRAST:
        return fill
    target = (12, 12, 14)
    best = fill
    for step in range(1, 21):
        t = step / 20.0
        cand = tuple(int(round(fill[i] * (1.0 - t) + target[i] * t)) for i in range(3))
        best = cand
        if _contrast_ratio(cand, panel) >= MOCKUP_MIN_CONTRAST:
            return cand
    return best


def _outline_ink(fill: tuple[int, int, int], panel: tuple[int, int, int] | None = None) -> tuple[int, int, int]:
    """Edge color that thickens glyphs against the panel (not against the fill).

    Light outline around Latte's dark ink washed #4c4f69 into gray on cream;
    dark panels still get a light edge around neon labels.
    """
    if panel is not None:
        return (16, 16, 18) if _rel_luma(panel) >= 0.5 else (245, 245, 248)
    return (16, 16, 18) if _luma(fill) >= 140 else (245, 245, 248)


def _draw_hud_text(
    draw: ImageDraw.ImageDraw,
    xy: tuple[int, int],
    text: str,
    *,
    font: ImageFont.ImageFont,
    fill: tuple[int, int, int],
    outline: tuple[int, int, int] | None = None,
    panel: tuple[int, int, int] | None = None,
    heavy_outline: bool = False,
) -> None:
    """Glyph + outline. Full 8-neighbour on light panels; cardinal-only on dark."""
    edge = outline if outline is not None else _outline_ink(fill, panel)
    x, y = xy
    if edge != fill:
        offsets = (
            ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1))
            if heavy_outline
            else ((-1, 0), (1, 0), (0, -1), (0, 1))
        )
        for dx, dy in offsets:
            draw.text((x + dx, y + dy), text, font=font, fill=edge)
    draw.text(xy, text, font=font, fill=fill)


def _triple_rgbs(value: str) -> tuple[tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]]:
    parts = [p.strip() for p in value.split(",") if p.strip()]
    while len(parts) < 3:
        parts.append(parts[-1] if parts else "FFFFFF")
    return _rgb_strip(parts[0]), _rgb_strip(parts[1]), _rgb_strip(parts[2])


def _scene_colors(palette: dict[str, str], themed: bool) -> dict[str, tuple[int, int, int]]:
    """Neutral grey field, or the same scene tinted from the theme.

    Themed keeps the cube silhouette but lights it from the palette: a darker
    field, a floor between background and field, and an accent-rimmed cube. It
    gives each carousel tile its own game backdrop without turning the HUD into
    the only colored thing on a grey field.
    """
    if not themed:
        return {
            "field": (55, 55, 58),
            "floor": (48, 48, 50),
            "grid": (42, 42, 44),
            "cube_top": (210, 210, 212),
            "cube_left": (150, 150, 152),
            "cube_right": (120, 120, 122),
            "cube_edge": (170, 170, 172),
            "title": (220, 220, 220),
        }
    bg = _rgb_strip(palette["_bg"])
    darker = _rgb_strip(palette["_darker"])
    fg = _rgb_strip(palette["_fg"])
    accent = _rgb_strip(palette["_accent"])
    field = _blend((0, 0, 0), darker, 0.18)
    floor = _blend(bg, field, 0.45)
    return {
        "field": field,
        "floor": floor,
        "grid": _blend(floor, fg, 0.10),
        "cube_top": _blend(fg, accent, 0.35),
        "cube_left": _blend(bg, fg, 0.12),
        "cube_right": _blend(darker, bg, 0.35),
        "cube_edge": _blend(accent, field, 0.15),
        "title": fg,
    }


def render_mockup(
    palette: dict[str, str],
    dest: Path,
    size: tuple[int, int] = MOCKUP_SIZE,
    *,
    scene: str = MOCKUP_SCENE,
    layout: dict[str, Any] | None = None,
) -> Path:
    """MangoHud's default top-left HUD over a themed cube field.

    GPU, CPU and the engine row (FPS, frame time) plus the frametime graph:
    what a colors-only conf shows in a real game. The
    panel sits inside SAFE_X/SAFE_Y so the Appearance carousel crop cannot eat
    its labels. Colors come from colors.toml via the same MangoHud key map as
    apply_theme; light panels get contrast-boosted ink for the tile only.
    """
    w, h = size
    colors = _scene_colors(palette, themed=(scene == "theme"))
    field = colors["field"]
    floor = colors["floor"]
    img = Image.new("RGB", (w, h), field)
    draw = ImageDraw.Draw(img)
    panel_bg = _rgb_strip(palette["background_color"])
    light_panel = _luma(panel_bg) >= MOCKUP_LIGHT_LUMA
    alpha = MOCKUP_BG_ALPHA_LIGHT if light_panel else MOCKUP_BG_ALPHA
    panel_fill = _blend(panel_bg, field, alpha)

    def ink(c: tuple[int, int, int]) -> tuple[int, int, int]:
        return _mockup_ink(c, panel_fill, light_panel=light_panel)

    text = ink(_rgb_strip(palette["text_color"]))
    gpu = ink(_rgb_strip(palette["gpu_color"]))
    cpu = ink(_rgb_strip(palette["cpu_color"]))
    ft = ink(_rgb_strip(palette["frametime_color"]))
    fps_hi = ink(_triple_rgbs(palette["fps_color"])[2])

    # MangoHud's own default layout (what a colors-only conf shows): GPU and CPU
    # load, the engine row with FPS and frame time, then the frametime graph.
    # Proportions follow a real MangoHud 0.8 capture, scaled to the tile.
    engine = ink(_rgb_strip(palette["engine_color"]))
    font = try_ui_font(40)
    font_sup = try_ui_font(20)
    font_sm = try_ui_font(22)
    hud_layout = layout or read_hud_layout()
    rows = list(hud_layout["rows"])
    # fps and frametime share MangoHud's engine row.
    lines_out: list[str] = []
    for r in rows:
        key = "engine" if r in ("fps", "frametime") else r
        if key not in lines_out:
            lines_out.append(key)
    row_h = 46
    # Same measures as MangoHud's default in earlier releases: 6 px top, 46 px
    # rows, and the graph block (12 gap, 34 label, 100 graph) ending the panel.
    height = 6
    for key in lines_out:
        height += (12 + 34 + 100) if key == "frame_timing" else row_h
    if lines_out and lines_out[-1] != "frame_timing":
        height += 10
    panel_h = max(row_h + 12, height)
    pos = hud_layout["position"]
    # Text stays out of the picker's side stripes (about x 604-932 of 1536)
    # and inside the slanted card (x 128-1406), except for centered layouts,
    # which are drawn where MangoHud puts them.
    if pos.endswith("right"):
        panel_w = 470
        panel_x = w - SAFE_X - panel_w
    elif pos.endswith("center"):
        panel_w = 470
        panel_x = (w - panel_w) // 2
    else:
        panel_w = 600
        panel_x = SAFE_X
    if pos.startswith("middle"):
        panel_y = (h - panel_h) // 2
    elif pos.startswith("bottom"):
        panel_y = h - SAFE_Y - panel_h - 48
    else:
        panel_y = SAFE_Y
    # The cube stays centered, so the picker's side stripes always show it.
    # An overlay that would reach it is trimmed instead: a side panel stops
    # short of the cube (the frametime caption switches to its short form),
    # and for a centered panel the cube steps down or up out of its way.
    hw_c, hd_c, tall_c = 160, 96, 150
    gap = 28
    cube_cx, cube_cy = w // 2, int(h * 0.56)
    short_caption = False

    # For a centered panel the theme label (under a top panel, over a bottom
    # one) counts too: it sits right where the cube would be.
    label_up = 44 if pos == "bottom-center" else 0
    label_down = 44 if pos == "top-center" else 0

    def touches(cy: int) -> bool:
        return (panel_y - label_up < cy + hd_c + tall_c + gap
                and panel_y + panel_h + label_down + gap > cy - hd_c
                and panel_x < cube_cx + hw_c + gap and panel_x + panel_w + gap > cube_cx - hw_c)

    if touches(cube_cy):
        if pos.endswith("left"):
            panel_w = min(panel_w, cube_cx - hw_c - gap - panel_x)
            short_caption = True
        elif pos.endswith("right"):
            right = panel_x + panel_w
            panel_x = max(panel_x, cube_cx + hw_c + gap)
            panel_w = right - panel_x
            short_caption = True
        # A centered panel can't narrow, so the cube moves into the space
        # above or below it (the theme label counts as part of the panel),
        # shrinking if that space is tight. The floor moves with it.
        else:
            if pos.startswith("top"):
                free_top, free_bot = panel_y + panel_h + 44 + gap, h - 16
            else:
                free_top, free_bot = 24, panel_y - 44 - gap
            scale = max(0.6, min(1.0, (free_bot - free_top) / (2 * hd_c + tall_c)))
            hw_c, hd_c, tall_c = int(hw_c * scale), int(hd_c * scale), int(tall_c * scale)
            if pos.startswith("top"):
                cube_cy = free_top + hd_c
            else:
                cube_cy = free_bot - hd_c - tall_c
    # The floor meets the cube's base the way it does in the default scene.
    horizon = int(h * 0.58) if cube_cy == int(h * 0.56) else cube_cy + tall_c - hd_c - 37 * hd_c // 96
    # floor plane + faint grid
    draw.rectangle((0, horizon, w, h), fill=floor)
    for i in range(0, w, 48):
        draw.line((i, horizon, i + (i - w // 2) // 8, h), fill=colors["grid"])
    for j in range(horizon, h, 36):
        draw.line((0, j, w, j), fill=colors["grid"])

    # Cube sits dead center: the Appearance picker shows the middle seventh of
    # each tile as a stripe, so the theme's cube colors show there too.
    cx, cy = cube_cx, cube_cy
    hw, hd, tall = hw_c, hd_c, tall_c  # half width, half depth, side height
    top = [(cx - hw, cy), (cx, cy - hd), (cx + hw, cy), (cx, cy + hd)]
    draw.polygon(
        [(cx - hw, cy), (cx, cy + hd), (cx, cy + hd + tall), (cx - hw, cy + tall)],
        fill=colors["cube_left"],
    )
    draw.polygon(
        [(cx + hw, cy), (cx, cy + hd), (cx, cy + hd + tall), (cx + hw, cy + tall)],
        fill=colors["cube_right"],
    )
    draw.polygon(top, fill=colors["cube_top"], outline=colors["cube_edge"])

    draw.rectangle((panel_x, panel_y, panel_x + panel_w, panel_y + panel_h), fill=panel_fill)
    col_label = panel_x + 10
    col_value = panel_x + 230
    col_ms = panel_x + 336
    y = panel_y + 6

    def hud(xy, label, fill, f=font):
        _draw_hud_text(draw, xy, label, font=f, fill=fill, panel=panel_fill, heavy_outline=light_panel)

    def pal(key, fallback):
        value = palette.get(key)
        return ink(_rgb_strip(value)) if value else fallback

    for key in lines_out:
        if key == "gpu_stats":
            hud((col_label, y), "GPU", gpu)
            hud((col_value, y), "34%", text)
            if hud_layout["gpu_temp"]:
                hud((col_ms, y), "61°C", text)
            y += row_h
        elif key == "cpu_stats":
            hud((col_label, y), "CPU", cpu)
            hud((col_value, y), "23%", text)
            if hud_layout["cpu_temp"]:
                hud((col_ms, y), "58°C", text)
            y += row_h
        elif key == "vram":
            hud((col_label, y), "VRAM", pal("vram_color", text))
            hud((col_value, y), "3.1", text)
            hud((col_value + 64, y - 2), "GiB", text, font_sup)
            y += row_h
        elif key == "ram":
            hud((col_label, y), "RAM", pal("ram_color", text))
            hud((col_value, y), "9.8", text)
            hud((col_value + 64, y - 2), "GiB", text, font_sup)
            y += row_h
        elif key == "engine":
            hud((col_label, y), "VULKAN", engine)
            if "fps" in rows:
                hud((col_value - 30, y), "144", fps_hi)
                hud((col_value + 42, y - 2), "FPS", text, font_sup)
            if "frametime" in rows:
                hud((col_ms, y), "6.9", text)
                hud((col_ms + 62, y - 2), "ms", text, font_sup)
            y += row_h
        elif key == "frame_timing":
            y += 12
            hud((col_label, y), "Frametime", engine, font_sm)
            hud((col_value - 30, y), "6.8–7.1 ms" if short_caption else "min: 6.8ms, max: 7.1ms", text, font_sm)
            y += 34
            gy = y + 43
            draw.line((col_label + 16, gy, panel_x + panel_w - 30, gy), fill=ft, width=3)
            y += 100

    # Badge sits under the panel on the floor — pick ink that survives both
    # dark and light scans.
    badge = f"{palette['_name']} · MangoHud" + (" · your layout" if hud_layout["custom"] else "")
    badge_y = panel_y + panel_h + 14 if not pos.startswith("bottom") else panel_y - 40
    if _luma(floor) > 140:
        badge_ink, badge_edge = (24, 24, 28), (236, 236, 240)
    else:
        badge_ink, badge_edge = (230, 230, 232), (20, 20, 22)
    _draw_hud_text(
        draw,
        (panel_x, badge_y),
        badge,
        font=font_sm,
        fill=badge_ink,
        outline=badge_edge,
        heavy_outline=False,
    )

    save_png_atomic(img, dest)
    return dest


def generate_preview(slug: str, *, force: bool = False) -> Path:
    dest = preview_path(slug)
    fp = _preview_fingerprint(slug)
    if not force and _preview_fresh(dest, fp):
        return dest
    render_mockup(palette_from_theme(slug), dest)
    _write_preview_meta(dest, fp)
    return dest


def _warm_one(slug: str) -> Path:
    return generate_preview(slug, force=True)


def _preload_render() -> None:
    """Import Pillow before forking so every worker inherits it."""
    Image._load()


def generate_all_previews() -> list[Path]:
    out: list[Path] = []
    root = paths()["cache"] / "previews"
    root.mkdir(parents=True, exist_ok=True)
    wanted = set(list_theme_slugs())
    for existing in root.glob("*.png"):
        if existing.stem not in wanted:
            existing.unlink(missing_ok=True)
            _preview_meta_path(existing).unlink(missing_ok=True)
    dirty = [s for s in wanted if not _preview_fresh(preview_path(s), _preview_fingerprint(s))]
    if not dirty:
        return out
    _preload_render()
    # Respect CPU affinity (containers, taskset); fall back on older Pythons.
    cpus = getattr(os, "process_cpu_count", os.cpu_count)() or 2
    workers = max(1, min(len(dirty), cpus))
    from concurrent.futures import as_completed  # only when rendering
    with omakit.preview_pool(workers) as pool:
        futures = {pool.submit(_warm_one, s): s for s in dirty}
        for fut in as_completed(futures):
            try:
                out.append(fut.result())
            except Exception as exc:  # noqa: BLE001
                note(f"preview failed for {futures[fut]}: {exc}")
    return out


# --------------------------------------------------------------------------- menu


def menu_action() -> str:
    plug = str(plugin_dir())
    return (
        f'theme="$({plug}/bin/omahud-switcher)"; '
        f'[[ -n $theme ]] && {plug}/bin/omahud-set "$theme"'
    )


def install_menu_entry() -> None:
    path = paths()["menu"]
    content = path.read_text(encoding="utf-8") if path.is_file() else "{\n}\n"
    content = remove_marked(content, MENU_START, MENU_END)
    entries = [
        (
            "appearance.extenders.mangohud",
            {
                "icon": "󰡦",
                "label": "Game Overlay",
                "aliases": ["game overlay", "hud", "mangohud", "fps", "overlay"],
                "description": "Color MangoHud's in-game overlay from any Omarchy theme; your layout stays",
                "action": menu_action(),
            },
        )
    ]
    brace = content.find("{")
    if brace < 0:
        raise RuntimeError(f"menu config has no root object: {path}")
    body = [MENU_START]
    for key, value in entries:
        body.append(f"  {json.dumps(key)}: {json.dumps(value, ensure_ascii=False)},")
    body.append(MENU_END)
    insertion = "\n".join(body) + "\n"
    updated = content[: brace + 1] + "\n" + insertion + content[brace + 1 :]
    atomic_write(path, ensure_extender_parent(updated))
    normalize_style_extender_menu_order(path)
    note(f"menu entry → {path}")


def uninstall_menu_entry() -> None:
    omakit.uninstall_menu_entry(paths()["menu"], MENU_START, MENU_END)


# --------------------------------------------------------------------------- commands


def cmd_list(_: argparse.Namespace) -> int:
    for slug in list_theme_slugs():
        print(slug)
    return 0


def cmd_current(_: argparse.Namespace) -> int:
    slug = current_omahud_slug()
    if slug:
        print(slug)
        return 0
    note("no HUD theme applied yet")
    return 1


def cmd_show(args: argparse.Namespace) -> int:
    colors = palette_from_theme(args.theme)
    for key in COLOR_KEYS:
        if key in colors:
            print(f"{key}={colors[key]}")
    return 0


def off_note() -> Path:
    """`omahud clear` holds through theme switches, until a theme is picked or
    `omahud follow`."""
    return paths()["state"] / "off"


def cmd_set(args: argparse.Namespace) -> int:
    rc = apply_theme(args.theme, quiet=bool(args.quiet))
    if rc == 0:
        off_note().unlink(missing_ok=True)
        pinned = omakit.record_pick(paths()["state"], slugify(args.theme), current_omarchy_slug())
        if not args.quiet:
            note(f"pinned to {slugify(args.theme)}; `omahud follow` follows the desktop again"
                 if pinned else "following the desktop theme")
    return rc


def cmd_sync(args: argparse.Namespace) -> int:
    if (paths()["state"] / "uninstalled").is_file():
        return 0  # a theme switch that was waiting while OmaHud was uninstalled
    if off_note().is_file():
        if not args.quiet:
            note("off since `omahud clear`; `omahud follow` turns it on")
        return 0
    slug = omakit.sync_slug(paths()["state"], current_omarchy_slug(), lambda s: theme_dir(s) is not None)
    if not slug:
        note("no current Omarchy theme")
        return 1
    return apply_theme(slug, quiet=bool(args.quiet))


def cmd_follow(args: argparse.Namespace) -> int:
    off_note().unlink(missing_ok=True)
    omakit.clear_pin(paths()["state"])
    if not args.quiet:
        note("following the desktop theme")
    return cmd_sync(args)


def cmd_clear(args: argparse.Namespace) -> int:
    omakit.clear_pin(paths()["state"])
    atomic_write(off_note(), "")
    return restore_backup(quiet=bool(args.quiet))


def cmd_preview(args: argparse.Namespace) -> int:
    if args.theme:
        path = generate_preview(args.theme, force=True)
        _prewarm_picker_cache(path.parent)
        print(path)
        return 0
    paths_out = generate_all_previews()
    _prewarm_picker_cache(paths()["cache"] / "previews")
    print(len(paths_out))
    return 0


def cmd_switcher(_: argparse.Namespace) -> int:
    generate_all_previews()
    preview_dir = paths()["cache"] / "previews"
    if not any(preview_dir.glob("*.png")):
        note("no previews — install python-pillow and ensure themes have colors.toml")
        return 1
    current = current_omahud_slug() or current_omarchy_slug()
    selected = None
    if current and (preview_dir / f"{current}.png").is_file():
        selected = str(preview_dir / f"{current}.png")
    cmd = [
        "omarchy-menu-images",
        # Our tiles are already 1536×864. Let the picker draw them immediately
        # and warm omarchy-menu-images' JPEG cache in the background instead of
        # blocking the open on a thumbnail pass.
        "--lazy-thumbnails",
        "--show-labels",
        "--filterable",
        "--print-name",
    ]
    if selected:
        cmd.extend(["--selected", selected])
    cmd.append(str(preview_dir))
    try:
        result = subprocess.run(cmd, check=False, capture_output=True, text=True)
    except FileNotFoundError:
        note("omarchy-menu-images not found")
        return 1
    choice = (result.stdout or "").strip()
    if not choice:
        return 0
    # menu-images may print a path or a stem
    stem = Path(choice).stem if choice.endswith(".png") else choice
    print(stem)
    return 0


def cmd_install_menu(_: argparse.Namespace) -> int:
    install_menu_entry()
    return 0


def cmd_uninstall_menu(_: argparse.Namespace) -> int:
    uninstall_menu_entry()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="omahud", description="OmaHud: MangoHud in your Omarchy theme's colors.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="List themes with colors.toml").set_defaults(func=cmd_list)
    sub.add_parser("current", help="Print last applied HUD theme slug").set_defaults(func=cmd_current)

    show = sub.add_parser("show", help="Print color keys for a theme")
    show.add_argument("theme")
    show.set_defaults(func=cmd_show)

    setter = sub.add_parser("set", help="Retint MangoHud from a theme (colors only)")
    setter.add_argument("theme")
    setter.add_argument("--quiet", action="store_true")
    setter.set_defaults(func=cmd_set)

    sync = sub.add_parser("sync", help="Retint from the pinned theme, or the desktop theme when nothing is pinned")
    sync.add_argument("--quiet", action="store_true")
    sync.set_defaults(func=cmd_sync)

    follow = sub.add_parser("follow", help="Stop pinning a theme and follow the desktop again")
    follow.add_argument("--quiet", action="store_true")
    follow.set_defaults(func=cmd_follow)

    clear = sub.add_parser("clear", help="Restore colors from the pre-OmaHud backup")
    clear.add_argument("--quiet", action="store_true")
    clear.set_defaults(func=cmd_clear)

    preview = sub.add_parser("preview", help="Warm Appearance mockups")
    preview.add_argument("theme", nargs="?")
    preview.set_defaults(func=cmd_preview)

    sub.add_parser("switcher", help="Open image picker; print chosen theme slug").set_defaults(
        func=cmd_switcher
    )
    sub.add_parser("install-menu", help="Add Appearance → Extenders → Game Overlay").set_defaults(func=cmd_install_menu)
    sub.add_parser("uninstall-menu", help="Remove Appearance → Extenders → Game Overlay").set_defaults(
        func=cmd_uninstall_menu
    )
    return parser


WRITERS = (cmd_set, cmd_sync, cmd_follow, cmd_clear)


def take_turns(func, args: argparse.Namespace) -> int:
    """One backup, paint or restore at a time: a theme switch waits for a running command
    and sees what it left, never a half-done one."""
    state = paths()["state"]
    state.mkdir(parents=True, exist_ok=True)
    with open(state / "colors.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return int(func(args))


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.func in WRITERS:
            return take_turns(args.func, args)
        return int(args.func(args))
    except FileNotFoundError as exc:
        note(str(exc))
        return 1
    except Exception as exc:  # noqa: BLE001
        note(str(exc))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
