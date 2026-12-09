#!/usr/bin/env python3
"""OmaHud — Omarchy palettes → MangoHud, with a starter top-left layout.

Discovers every theme with a colors.toml. If no MangoHud.conf exists yet,
writes one Omarchy-style top-left config (GPU/CPU/VRAM/RAM/FPS + per-core
rows) and then repaints only its color keys. Existing hand-tuned confs keep
their layout, metrics and keybinds. Optional Appearance carousel mockups
show the tint before you apply.
"""

from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import lru_cache
from pathlib import Path
from typing import Any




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
HEX_RE = re.compile(r"^#?[0-9A-Fa-f]{6}$")
MOCKUP_LAYOUT_VERSION = "10"
MOCKUP_SIZE = (1536, 864)
# Tint the PasCube field/cube from each palette so carousel tiles look like their
# own game instead of the same grey void with differently coloured HUD text.
MOCKUP_SCENE = "theme"
MOCKUP_CORE_LOADS = (12, 25, 38, 51, 17, 30, 43, 9)
# omarchy-menu-images serves 1536×864 then crops ~8% sides into the Appearance tile —
# keep the HUD panel inside this inset or labels get chopped.
SAFE_X = 144
SAFE_Y = 64
# Starter layout is a top-left panel with a frametime strip. The mockup uses the
# same silhouette so carousel tiles match the config OmaHud writes when none
# exists. Light themes keep more of the theme panel so dark ink stays readable
# (flat 0.55·bg+0.45·dark-field muddies Latte).
MOCKUP_BG_ALPHA = 0.6
MOCKUP_BG_ALPHA_LIGHT = 0.95
MOCKUP_LIGHT_LUMA = 160.0
# Pillow mockups lack MangoHud's AA + live outline; on *light* panels only, pull
# weak accents toward black until they clear ~AA contrast (apply colors untouched).
# Dark panels keep the raw palette — boosting them washed muted themes louder.
MOCKUP_MIN_CONTRAST = 4.5
# Keys we may retint. Multi-value keys use comma-separated RRGGBB lists.
# Existing confs only get their color keys rewritten — never inject metrics,
# layout or keybinds. The generated starter is the one exception, and only
# when there is no MangoHud.conf at all.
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
    "gpu_fan_color",
    "horizontal_separator_color",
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
STYLE_EXTENDER_BLOCKS = (
    "omacursor",
    "omaobs",
    "omaboot",
    "omavt",
    "omahud",
)


def home() -> Path:
    return Path(os.environ.get("OMAHUD_HOME", Path.home())).expanduser()


def omarchy_path() -> Path:
    return Path(os.environ.get("OMARCHY_PATH", "/usr/share/omarchy"))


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


def slugify(name: str) -> str:
    cleaned = re.sub(r"<[^>]+>", "", name or "")
    return cleaned.strip().lower().replace(" ", "-")


def pretty_name(slug: str) -> str:
    return re.sub(
        r"(^|-)([a-z])",
        lambda m: (" " if m.group(1) == "-" else "") + m.group(2).upper(),
        slugify(slug),
    )


def parse_hex(value: str, fallback: str) -> str:
    raw = (value or fallback).strip().strip('"').strip("'")
    if not HEX_RE.match(raw):
        raw = fallback
    if not raw.startswith("#"):
        raw = "#" + raw
    return raw.lower()


def hex_to_rgb(value: str) -> tuple[int, int, int]:
    h = parse_hex(value, "#000000").lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def strip_hex(value: str) -> str:
    """MangoHud wants RRGGBB without '#'."""
    return parse_hex(value, "#ffffff").lstrip("#").upper()


def atomic_write(path: Path, text: str, mode: int = 0o644) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp")
    try:
        os.fchmod(fd, mode)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def read_colors_toml(path: Path) -> dict[str, str]:
    data: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, _, value = stripped.partition("=")
        data[key.strip()] = value.strip().strip('"').strip("'")
    return data


def theme_dir(slug: str) -> Path | None:
    slug = slugify(slug)
    for root in (paths()["user_themes"], paths()["stock_themes"]):
        candidate = root / slug
        if (candidate / "colors.toml").is_file():
            return candidate
    return None


def _theme_available(entry: Path, root: Path) -> bool:
    """Respect Omarchy's hardware-only gate for stock themes.

    A built-in theme for another machine ships a ``hardware`` file listing the
    device-tree compatible strings it targets (for example the ARM-only
    anduril-bluechip theme).  Omarchy's own ``omarchy theme list`` hides those;
    extenders scan the stock theme directory directly and must apply the same
    gate so they never offer a theme that cannot work here.  User themes are
    never gated: dropping one in ~/.config/omarchy/themes is an explicit choice.
    """
    hardware = entry / "hardware"
    if root != paths()["stock_themes"] or not hardware.is_file():
        return True
    try:
        wanted = {
            line.strip().lower()
            for line in hardware.read_text(encoding="utf-8").splitlines()
            if line.strip()
        }
    except OSError:
        return True
    if not wanted:
        return True
    for source in (
        Path("/proc/device-tree/compatible"),
        Path("/sys/firmware/devicetree/base/compatible"),
    ):
        try:
            data = source.read_bytes()
        except OSError:
            continue
        have = {
            item.decode("utf-8", "replace").strip().lower()
            for item in data.split(b"\0")
            if item.strip()
        }
        return bool(wanted & have)
    return False


def list_theme_slugs() -> list[str]:
    found: set[str] = set()
    for root in (paths()["user_themes"], paths()["stock_themes"]):
        if not root.is_dir():
            continue
        for entry in root.iterdir():
            if entry.is_dir() and (entry / "colors.toml").is_file() and _theme_available(entry, root):
                found.add(entry.name)
    return sorted(found)


def current_omarchy_slug() -> str | None:
    name_path = paths()["current_theme_name"]
    if name_path.is_file():
        return slugify(name_path.read_text(encoding="utf-8").strip())
    return None


def current_omahud_slug() -> str | None:
    current = paths()["state"] / "current"
    if current.is_file():
        return slugify(current.read_text(encoding="utf-8").strip())
    return None


def palette_from_theme(slug: str) -> dict[str, str]:
    """Map colors.toml → MangoHud color slots (RRGGBB, no '#')."""
    directory = theme_dir(slug)
    if directory is None:
        raise FileNotFoundError(f"theme not found or missing colors.toml: {slug}")
    raw = read_colors_toml(directory / "colors.toml")
    bg = parse_hex(raw.get("background", ""), "#1a1b26")
    fg = parse_hex(raw.get("bright_foreground", raw.get("foreground", "")), "#c0caf5")
    accent = parse_hex(raw.get("accent", raw.get("blue", "")), "#7aa2f7")
    green = parse_hex(raw.get("green", ""), "#9ece6a")
    yellow = parse_hex(raw.get("yellow", ""), "#e0af68")
    orange = parse_hex(raw.get("orange", ""), "#f6b6ab")
    red = parse_hex(raw.get("red", ""), "#f7768e")
    cyan = parse_hex(raw.get("cyan", ""), "#7dcfff")
    magenta = parse_hex(raw.get("magenta", ""), "#bb9af7")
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
        "gpu_fan_color": strip_hex(cyan),
        "gpu_load_color": ",".join(strip_hex(c) for c in (fg, orange, red)),
        "cpu_load_color": ",".join(strip_hex(c) for c in (fg, orange, red)),
        # fps_color is low→high (red, yellow, green) in typical presets
        "fps_color": ",".join(strip_hex(c) for c in (red, yellow, green)),
        "fps_color_change": ",".join(strip_hex(c) for c in (red, yellow, green)),
        "text_outline_color": strip_hex(parse_hex(raw.get("darker_background", raw.get("dark_background", "")), "#11111b")),
        "horizontal_separator_color": strip_hex(magenta),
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


# Omarchy top-left starter layout. Written only when ~/.config/MangoHud has no
# conf yet; after that the file belongs to the user and OmaHud is paint-only.
STARTER_MARKER = "omahud:starter-layout"
STARTER_BASELINE = {
    "background_color": "000000",
    "text_color": "FFFFFF",
    "text_outline_color": "000000",
    "gpu_color": "00FF00",
    "gpu_load_color": "FFFFFF,FFAA00,FF0000",
    "vram_color": "00FFFF",
    "cpu_color": "4488FF",
    "cpu_load_color": "FFFFFF,FFAA00,FF0000",
    "ram_color": "FF00FF",
    "frametime_color": "00FF00",
    "fps_color": "FF0000,FFFF00,00FF00",
}
STARTER_CONF = """# OmaHud starter layout — Omarchy top-left HUD
# Written once because MangoHud.conf was missing. Edit it freely; OmaHud
# only rewrites the *_color keys below on later theme switches.
legacy_layout=0
position=top-left
background_alpha=0.6
font_size=20
gpu_stats
gpu_temp
gpu_load_change
gpu_load_value=60,90
gpu_color={gpu_color}
gpu_load_color={gpu_load_color}
cpu_stats
cpu_temp
cpu_load_change
cpu_load_value=60,90
cpu_color={cpu_color}
cpu_load_color={cpu_load_color}
core_load
core_bars
vram
vram_color={vram_color}
ram
ram_color={ram_color}
fps
fps_color_change
fps_value=30,60
fps_color={fps_color}
frame_timing
frametime_color={frametime_color}
background_color={background_color}
text_color={text_color}
text_outline_color={text_outline_color}
"""


def starter_conf(colors: dict[str, str] | None = None) -> str:
    """Render the starter layout with the theme palette or neutral defaults."""
    values = STARTER_BASELINE if colors is None else colors
    return STARTER_CONF.format(**{key: values[key] for key in STARTER_BASELINE})


def conf_missing_or_empty(path: Path) -> bool:
    try:
        return not path.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return True
    except OSError:
        return False


def write_starter_conf(colors: dict[str, str]) -> bool:
    """Create the Omarchy top-left starter when no usable conf exists.

    The pre-OmaHud snapshot is seeded with the starter's neutral colors, so
    ``omahud clear`` restores that baseline instead of deleting the layout the
    user may have started editing.
    """
    path = mangohud_conf_path()
    if not conf_missing_or_empty(path):
        return False
    baseline = starter_conf()
    atomic_write(path, baseline)
    backup_colors_once(path, baseline)
    return True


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


def patch_mangohud_colors(conf: Path, colors: dict[str, str]) -> tuple[int, bool]:
    """Rewrite existing color keys only. Returns (replacements, changed)."""
    if not conf.is_file():
        raise FileNotFoundError(
            f"no MangoHud.conf at {conf} — write a config first, or rerun "
            "`omahud set` so the starter layout can be created"
        )
    original = conf.read_text(encoding="utf-8")
    backup_colors_once(conf, original)
    out: list[str] = []
    replaced = 0
    for line in original.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            key, _, _ = stripped.partition("=")
            key = key.strip()
            if key in COLOR_KEYS and key in colors:
                indent = line[: len(line) - len(line.lstrip())]
                out.append(f"{indent}{key}={colors[key]}")
                replaced += 1
                continue
        out.append(line)
    # Do not append missing color keys to an existing conf — that would invent
    # HUD chrome the user never asked for. The starter is written separately,
    # only when there is no conf at all.
    new_text = "\n".join(out)
    if original.endswith("\n") and not new_text.endswith("\n"):
        new_text += "\n"
    if new_text == original:
        return replaced, False
    atomic_write(conf, new_text)
    return replaced, True


def apply_theme(slug: str, *, quiet: bool = False) -> int:
    slug = slugify(slug)
    colors = palette_from_theme(slug)
    created = write_starter_conf(colors)
    targets = mangohud_targets()

    total = 0
    any_changed = False
    touched: list[str] = []
    for conf in targets:
        if not conf.is_file():
            continue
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
                note("starter MangoHud.conf created from the Omarchy top-left layout")
                note("edit it freely — later theme switches only retint its colors")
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

    any_bak = backups_dir.is_dir() and any(backups_dir.glob("*.bak"))
    if not any_bak and not legacy.is_file():
        note("no color backup yet (apply a theme once first)")
        return 1

    # Restore every backed-up config, including Goverlay copies painted by
    # older OmaHud versions, so a clear never strands old theme paint.
    to_restore: list[tuple[Path, Path]] = []
    if backups_dir.is_dir():
        for bak in sorted(backups_dir.glob("*.bak")):
            path_side = bak.with_suffix(".path")
            if not path_side.is_file():
                continue
            conf = Path(path_side.read_text(encoding="utf-8").strip())
            if not str(conf):
                continue
            to_restore.append((conf, bak))

    # Older backups without .path: match against all possible targets.
    if not to_restore:
        for conf in mangohud_targets():
            bak = color_backup_path(conf)
            if bak.is_file():
                to_restore.append((conf, bak))

    total = 0
    any_changed = False
    restored_files = 0
    for conf, bak in to_restore:
        if not conf.is_file():
            continue
        restored = _load_color_bak(bak)
        if not restored:
            continue
        n, changed = patch_mangohud_colors(conf, restored)
        total += n
        any_changed = any_changed or changed
        restored_files += 1

    current = state / "current"
    if current.is_file():
        current.unlink()
    if not quiet:
        if restored_files == 0:
            note("no per-config color backups matched live MangoHud.conf paths")
            return 1
        note(
            f"restored {total} color key(s) across {restored_files} file(s)"
            + (" (changed)" if any_changed else "")
        )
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


def _input_token(path: Path | None) -> str:
    if path is None:
        return "none"
    try:
        st = path.stat()
    except OSError:
        return "missing"
    return f"{st.st_mtime_ns}:{st.st_size}"


def preview_path(slug: str) -> Path:
    return paths()["cache"] / "previews" / f"{slugify(slug)}.png"


def _preview_meta_path(dest: Path) -> Path:
    return Path(str(dest) + ".meta")


def _preview_fresh(dest: Path, fingerprint: str) -> bool:
    if not dest.is_file():
        return False
    try:
        return _preview_meta_path(dest).read_text(encoding="utf-8").strip() == fingerprint
    except OSError:
        return False


def _write_preview_meta(dest: Path, fingerprint: str) -> None:
    try:
        _preview_meta_path(dest).write_text(fingerprint + "\n", encoding="utf-8")
    except OSError:
        pass


def _preview_fingerprint(slug: str) -> str:
    directory = theme_dir(slug)
    colors = (directory / "colors.toml") if directory else None
    return f"layout:{MOCKUP_LAYOUT_VERSION}|colors:{_input_token(colors)}|id:{slugify(slug)}"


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


def bust_image_picker_cache(preview_root: Path) -> None:
    try:
        os.utime(preview_root, None)
    except OSError:
        pass
    cache_home = home() / ".cache"
    for pattern in ("omarchy-menu-images*", "menu-images*"):
        for path in cache_home.glob(pattern):
            if path.is_file():
                path.unlink(missing_ok=True)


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
    """Neutral PasCube-grey field, or the same scene tinted from the theme.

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


def _hud_bar(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    fraction: float,
    fill: tuple[int, int, int],
    track: tuple[int, int, int],
) -> None:
    """Flat MangoHud-style meter: track plus a filled fraction."""
    x0, y0, x1, y1 = box
    draw.rectangle((x0, y0, x1, y1), fill=track)
    right = x0 + int((x1 - x0) * max(0.0, min(1.0, fraction)))
    if right > x0:
        draw.rectangle((x0, y0, right, y1), fill=fill)


def render_mockup(
    palette: dict[str, str],
    dest: Path,
    size: tuple[int, int] = MOCKUP_SIZE,
    *,
    scene: str = MOCKUP_SCENE,
) -> Path:
    """Custom top-left HUD over a themed PasCube field.

    This is the plugin's own layout, not a trace of Goverlay: five summary rows
    (GPU, VRAM, CPU, RAM, FPS) with load bars, then CPU0…CPU7 core rows and a
    frametime strip — the same silhouette as the starter MangoHud.conf. The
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
    # floor plane + faint grid
    horizon = int(h * 0.58)
    draw.rectangle((0, horizon, w, h), fill=floor)
    for i in range(0, w, 48):
        draw.line((i, horizon, i + (i - w // 2) // 8, h), fill=colors["grid"])
    for j in range(horizon, h, 36):
        draw.line((0, j, w, j), fill=colors["grid"])
    # Cube sits right of the HUD cluster, not underneath it.
    cx, cy = w - 420, int(h * 0.53)
    cube = [(cx - 90, cy), (cx, cy - 55), (cx + 90, cy), (cx, cy + 55)]
    draw.polygon(cube, fill=colors["cube_top"], outline=colors["cube_edge"])
    draw.polygon(
        [(cx - 90, cy), (cx, cy + 55), (cx, cy + 95), (cx - 90, cy + 40)],
        fill=colors["cube_left"],
    )
    draw.polygon(
        [(cx + 90, cy), (cx, cy + 55), (cx, cy + 95), (cx + 90, cy + 40)],
        fill=colors["cube_right"],
    )
    title_font = try_ui_font(22)
    draw.text((cx - 95, SAFE_Y), "PasCube Benchmark", font=title_font, fill=colors["title"])

    panel_bg = _rgb_strip(palette["background_color"])
    light_panel = _luma(panel_bg) >= MOCKUP_LIGHT_LUMA
    alpha = MOCKUP_BG_ALPHA_LIGHT if light_panel else MOCKUP_BG_ALPHA
    panel_fill = _blend(panel_bg, field, alpha)

    def ink(c: tuple[int, int, int]) -> tuple[int, int, int]:
        return _mockup_ink(c, panel_fill, light_panel=light_panel)

    text = ink(_rgb_strip(palette["text_color"]))
    gpu = ink(_rgb_strip(palette["gpu_color"]))
    cpu = ink(_rgb_strip(palette["cpu_color"]))
    vram = ink(_rgb_strip(palette["vram_color"]))
    ram = ink(_rgb_strip(palette["ram_color"]))
    ft = ink(_rgb_strip(palette["frametime_color"]))
    fps_hi = ink(_triple_rgbs(palette["fps_color"])[2])
    load_mid = ink(_triple_rgbs(palette["gpu_load_color"])[1])

    # Top-left cluster inside the carousel safe inset.
    panel_w, panel_h = 600, 628
    panel_x, panel_y = SAFE_X, SAFE_Y
    draw.rectangle(
        (panel_x, panel_y, panel_x + panel_w, panel_y + panel_h),
        fill=panel_fill,
    )

    font = try_ui_font(20)
    font_sm = try_ui_font(16)
    col_label = panel_x + 20
    col_value = panel_x + 130
    col_extra = panel_x + 330
    bar_x0 = panel_x + 20
    bar_x1 = panel_x + panel_w - 20
    bar_h = 4
    track = _blend(panel_fill, (0, 0, 0), 0.45)
    y = panel_y + 16
    row_h = 44

    rows: list[
        tuple[
            str,
            tuple[int, int, int],
            str,
            tuple[int, int, int],
            str,
            tuple[int, int, int],
            float,
            tuple[int, int, int],
        ]
    ] = [
        ("GPU", gpu, "34%", load_mid, "42°C", text, 0.34, gpu),
        ("VRAM", vram, "1.6 GiB", text, "", text, 0.42, vram),
        ("CPU", cpu, "23%", text, "43°C", text, 0.23, cpu),
        ("RAM", ram, "5.9 GiB", text, "", text, 0.48, ram),
        ("FPS", fps_hi, "144", fps_hi, "6.9 ms", text, 0.86, fps_hi),
    ]
    for label, label_c, value, value_c, extra, extra_c, fraction, bar_c in rows:
        _draw_hud_text(
            draw, (col_label, y), label, font=font, fill=label_c,
            panel=panel_fill, heavy_outline=light_panel,
        )
        _draw_hud_text(
            draw, (col_value, y), value, font=font, fill=value_c,
            panel=panel_fill, heavy_outline=light_panel,
        )
        if extra:
            _draw_hud_text(
                draw, (col_extra, y), extra, font=font, fill=extra_c,
                panel=panel_fill, heavy_outline=light_panel,
            )
        _hud_bar(draw, (bar_x0, y + 27, bar_x1, y + 27 + bar_h), fraction, bar_c, track)
        y += row_h

    y += 6
    draw.line((bar_x0, y, bar_x1, y), fill=track)
    y += 12
    _draw_hud_text(
        draw, (col_label, y), "CPU CORES", font=font_sm, fill=text,
        panel=panel_fill, heavy_outline=light_panel,
    )
    _draw_hud_text(
        draw, (col_extra, y), f"{len(MOCKUP_CORE_LOADS)} threads", font=font_sm,
        fill=text, panel=panel_fill, heavy_outline=light_panel,
    )
    y += 22

    core_row_h = 25
    core_bar_x = panel_x + 260
    for index, load in enumerate(MOCKUP_CORE_LOADS):
        ghz = 3.20 - index * 0.05
        _draw_hud_text(
            draw, (col_label, y - 2), f"CPU{index}", font=font_sm, fill=cpu,
            panel=panel_fill, heavy_outline=light_panel,
        )
        _draw_hud_text(
            draw, (panel_x + 110, y - 2), f"{load}%   {ghz:.2f} GHz",
            font=font_sm, fill=text, panel=panel_fill,
            heavy_outline=light_panel,
        )
        _hud_bar(
            draw,
            (core_bar_x, y + 7, bar_x1, y + 7 + bar_h),
            load / 100.0,
            cpu,
            track,
        )
        y += core_row_h

    y += 8
    graph_top = y
    graph_bot = panel_y + panel_h - 40
    draw.rectangle((bar_x0, graph_top, bar_x1, graph_bot), fill=track)
    gy = (graph_top + graph_bot) // 2
    draw.line((bar_x0, gy, bar_x1, gy), fill=ft, width=2)
    _draw_hud_text(
        draw,
        (bar_x0, graph_bot + 8),
        "Frametime  min: 16.6 ms   max: 16.8 ms",
        font=font_sm,
        fill=text,
        panel=panel_fill,
        heavy_outline=light_panel,
    )

    # Badge sits under the panel on the floor — pick ink that survives both
    # dark and light scans.
    badge = f"{palette['_name']} · MangoHud · Omarchy top layout"
    badge_y = panel_y + panel_h + 14
    if _luma(floor) > 140:
        badge_ink, badge_edge = (24, 24, 28), (236, 236, 240)
    else:
        badge_ink, badge_edge = (230, 230, 232), (20, 20, 22)
    _draw_hud_text(
        draw,
        (SAFE_X, badge_y),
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
    try:
        ctx = mp.get_context("fork")
    except ValueError:
        ctx = mp.get_context()
    with ProcessPoolExecutor(max_workers=workers, mp_context=ctx) as pool:
        futures = {pool.submit(_warm_one, s): s for s in dirty}
        for fut in as_completed(futures):
            try:
                out.append(fut.result())
            except Exception as exc:  # noqa: BLE001
                note(f"preview failed for {futures[fut]}: {exc}")
    bust_image_picker_cache(root)
    return out


# --------------------------------------------------------------------------- menu


def remove_marked(content: str, start: str, end: str) -> str:
    pattern = re.compile(re.escape(start) + r".*?" + re.escape(end) + r"\n?", re.S)
    return pattern.sub("", content)


def normalize_style_extender_menu_order(menu_path: Path) -> None:
    if not menu_path.is_file():
        return
    text = menu_path.read_text(encoding="utf-8")
    found: dict[str, str] = {}
    for name in STYLE_EXTENDER_BLOCKS:
        start, end = f"  // {name}:start", f"  // {name}:end"
        pattern = re.compile(re.escape(start) + r".*?" + re.escape(end), re.S)
        match = pattern.search(text)
        if not match:
            continue
        found[name] = match.group(0).strip("\n")
        text = pattern.sub("", text)
    if not found:
        return
    text = re.sub(r"\n{3,}", "\n\n", text)
    blocks = "\n\n".join(found[name] for name in STYLE_EXTENDER_BLOCKS if name in found)
    idx = text.rfind("}")
    if idx < 0:
        return
    head, tail = text[:idx].rstrip(), text[idx:]
    if head and not head.endswith("\n"):
        head += "\n"
    new = head + "\n" + blocks + "\n" + tail
    if not new.endswith("\n"):
        new += "\n"
    try:
        old = menu_path.read_text(encoding="utf-8")
    except OSError:
        old = ""
    if new != old:
        atomic_write(menu_path, new)


def menu_action() -> str:
    plug = str(plugin_dir())
    return (
        f'theme="$({plug}/bin/omahud-switcher)"; '
        f'[[ -n $theme ]] && {plug}/bin/omahud-set "$theme"'
    )


EXTENDER_PARENT = '  "appearance.extenders": {"icon": "\U000f03d8", "label": "Extenders"},'


def ensure_extender_parent(content: str) -> str:
    """Define the shared Appearance → Extenders row once, before its children."""
    if re.search(r'^[ \t]*"appearance\.extenders"[ \t]*:', content, re.M):
        return content
    brace = content.find("{")
    if brace < 0:
        raise RuntimeError("menu config has no root object")
    return content[: brace + 1] + "\n" + EXTENDER_PARENT + content[brace + 1 :]


def prune_extender_parent(content: str) -> str:
    """Drop the shared parent once the last extender child is gone."""
    if re.search(r'"appearance\.extenders\.[^"]+"', content):
        return content
    return re.sub(
        r'^[ \t]*"appearance\.extenders"[ \t]*:[ \t]*\{[^\n]*\},[ \t]*\n?',
        "",
        content,
        flags=re.M,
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
                "label": "MangoHud",
                "aliases": ["hud", "mangohud", "fps"],
                "description": "Retint MangoHud from any Omarchy palette; writes the Omarchy top-left starter only when no conf exists",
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
    path = paths()["menu"]
    if not path.is_file():
        return
    content = path.read_text(encoding="utf-8")
    if MENU_START in content:
        content = remove_marked(content, MENU_START, MENU_END)
        atomic_write(path, prune_extender_parent(content))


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


def cmd_set(args: argparse.Namespace) -> int:
    return apply_theme(args.theme, quiet=bool(args.quiet))


def cmd_sync(args: argparse.Namespace) -> int:
    slug = current_omarchy_slug()
    if not slug:
        note("no current Omarchy theme")
        return 1
    return apply_theme(slug, quiet=bool(args.quiet))


def cmd_clear(args: argparse.Namespace) -> int:
    return restore_backup(quiet=bool(args.quiet))


def _prewarm_picker_cache(preview_root: Path) -> None:
    """Warm omarchy-menu-images' thumbnail cache in the background.

    Otherwise the first real open spends ~100 ms turning our already
    1536x864 tiles into the picker's JPEG cache. --cache-only does that and
    exits, so run it detached and at low priority: install stays quick and
    the picker opens from a warm cache.
    """
    if not preview_root.is_dir():
        return
    command = [
        "timeout",
        "120",
        "nice",
        "-n",
        "10",
        "ionice",
        "-c",
        "3",
        "omarchy-menu-images",
        "--cache-only",
        str(preview_root),
    ]
    try:
        subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError:
        # A trimmed system may lack nice/ionice; the picker still works.
        try:
            subprocess.Popen(
                ["omarchy-menu-images", "--cache-only", str(preview_root)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        except OSError:
            pass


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
    parser = argparse.ArgumentParser(prog="omahud", description="OmaHud — MangoHud paint + starter top-left layout")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="List themes with colors.toml").set_defaults(func=cmd_list)
    sub.add_parser("current", help="Print last applied HUD theme slug").set_defaults(func=cmd_current)

    show = sub.add_parser("show", help="Print color keys for a theme")
    show.add_argument("theme")
    show.set_defaults(func=cmd_show)

    setter = sub.add_parser("set", help="Retint MangoHud from a theme (starter layout if no conf)")
    setter.add_argument("theme")
    setter.add_argument("--quiet", action="store_true")
    setter.set_defaults(func=cmd_set)

    sync = sub.add_parser("sync", help="Retint from the current Omarchy desktop theme")
    sync.add_argument("--quiet", action="store_true")
    sync.set_defaults(func=cmd_sync)

    clear = sub.add_parser("clear", help="Restore colors from the pre-OmaHud backup")
    clear.add_argument("--quiet", action="store_true")
    clear.set_defaults(func=cmd_clear)

    preview = sub.add_parser("preview", help="Warm Appearance mockups")
    preview.add_argument("theme", nargs="?")
    preview.set_defaults(func=cmd_preview)

    sub.add_parser("switcher", help="Open image picker; print chosen theme slug").set_defaults(
        func=cmd_switcher
    )
    sub.add_parser("install-menu", help="Add Appearance → Extenders → MangoHud").set_defaults(func=cmd_install_menu)
    sub.add_parser("uninstall-menu", help="Remove Appearance → Extenders → MangoHud").set_defaults(
        func=cmd_uninstall_menu
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except FileNotFoundError as exc:
        note(str(exc))
        return 1
    except Exception as exc:  # noqa: BLE001
        note(str(exc))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
