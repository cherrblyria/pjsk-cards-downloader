"""Optional Pillow-based dark/light classification and theme symlinks."""

import io
import os
from pathlib import Path

from .config import (
    DARK_MAX_LUMINANCE,
    LIGHT_MIN_LUMINANCE,
    THEME_DARK,
    THEME_LIGHT,
    THEME_ORDER,
    THEME_SAMPLE_SIZE,
)
from .util import log


def _rgba_stats(image):
    """Mean RGB and alpha range of an RGBA image."""
    data = image.tobytes()
    total = [0, 0, 0]
    lowest, highest = 255, 0
    for i in range(0, len(data), 4):
        total[0] += data[i]
        total[1] += data[i + 1]
        total[2] += data[i + 2]
        alpha = data[i + 3]
        if alpha < lowest:
            lowest = alpha
        if alpha > highest:
            highest = alpha
    count = max(1, len(data) // 4)
    return tuple(channel / count for channel in total), lowest, highest


def _luminance(rgb):
    return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]


def _themes_for_pillow_image(img):
    """Classify a Pillow image as {"Dark"} and/or {"Light"}."""
    from PIL import Image

    img = img.convert("RGBA")
    img.thumbnail((THEME_SAMPLE_SIZE, THEME_SAMPLE_SIZE))
    mean_rgb, low_alpha, high_alpha = _rgba_stats(img)

    if low_alpha == high_alpha == 255:
        # Opaque image: its own luminance decides outright.
        luminance = _luminance(mean_rgb)
        if luminance <= DARK_MAX_LUMINANCE:
            return {THEME_DARK}
        if luminance >= LIGHT_MIN_LUMINANCE:
            return {THEME_LIGHT}
        return set(THEME_ORDER)

    # Transparent images are judged against black and white wallpaper.
    on_black = Image.new("RGBA", img.size, (0, 0, 0, 255))
    on_black.alpha_composite(img)
    on_white = Image.new("RGBA", img.size, (255, 255, 255, 255))
    on_white.alpha_composite(img)
    dark_luminance = _luminance(_rgba_stats(on_black)[0])
    light_luminance = _luminance(_rgba_stats(on_white)[0])

    dark_ok = dark_luminance <= DARK_MAX_LUMINANCE
    light_ok = light_luminance >= LIGHT_MIN_LUMINANCE
    if dark_ok and light_ok:
        return set(THEME_ORDER)
    if dark_ok:
        return {THEME_DARK}
    if light_ok:
        return {THEME_LIGHT}
    # Neither background is a clear fit: treat it as borderline.
    return set(THEME_ORDER)


def classify_themes(data):
    """Classify image bytes as {"Dark"}, {"Light"} or both (borderline)."""
    from PIL import Image  # optional dependency, only needed for this feature

    with Image.open(io.BytesIO(data)) as img:
        return _themes_for_pillow_image(img)


def classify_themes_from_path(path):
    """Classify an existing local image file."""
    return classify_themes(path.read_bytes())


def theme_link_path(theme_base, theme, output_name, relative_path):
    """Where a theme symlink lives for one real asset."""
    return theme_base / theme / output_name / relative_path


def _relative_symlink_target(link, target):
    """Relative path that points from a symlink's directory to its target."""
    try:
        return target.resolve().relative_to(link.parent.resolve())
    except ValueError:
        return Path(os.path.relpath(target.resolve(), link.parent.resolve()))


def ensure_theme_symlink(link, target):
    """Create a relative symlink, leaving a correct one untouched.

    Returns "created", "linked" (already correct) or "conflict".
    """
    if link.is_symlink():
        try:
            if link.resolve() == target.resolve():
                return "linked"
        except OSError:
            pass
        log(f"[WARN] {link} already exists and does not point to {target}")
        return "conflict"
    if link.exists():
        log(f"[WARN] {link} already exists as a regular file; not linking")
        return "conflict"
    link.parent.mkdir(parents=True, exist_ok=True)
    link.symlink_to(_relative_symlink_target(link, target))
    return "created"


def ensure_theme_links(path, output_dir, themes, theme_base=None):
    """Create the requested theme symlinks for one real asset.

    Returns (created, linked, conflicts) counts.
    """
    if theme_base is None:
        theme_base = output_dir.resolve().parent
    output_name = output_dir.resolve().name
    try:
        relative_path = path.resolve().relative_to(output_dir.resolve())
    except ValueError:
        relative_path = Path(path.name)
    created = linked = conflicts = 0
    for theme in themes:
        link = theme_link_path(theme_base, theme, output_name, relative_path)
        status = ensure_theme_symlink(link, path)
        if status == "created":
            created += 1
        elif status == "linked":
            linked += 1
        else:
            conflicts += 1
    return created, linked, conflicts


def require_pillow(parser):
    """Exit with a helpful message when the theme feature needs Pillow."""
    try:
        import PIL  # noqa: F401
    except ImportError:
        parser.error(
            "--split-by-theme needs Pillow. Install it (e.g. `nix develop`, "
            "or `python3 -m pip install --user pillow`) and re-run."
        )


def _theme_label(themes):
    return "+".join(theme for theme in THEME_ORDER if theme in themes) or "?"
