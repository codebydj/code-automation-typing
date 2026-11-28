"""
DeskPilot UI Vector Icon & Graphic Renderer
Generates crisp, anti-aliased 4x supersampled icons and glowing hero badges
using Pillow and wraps them in CustomTkinter CTkImage objects.
"""

from pathlib import Path
from typing import Dict, Optional, Tuple
from PIL import Image, ImageDraw, ImageFilter, ImageTk
import customtkinter as ctk

ASSETS_DIR = Path(__file__).resolve().parent / "assets"
DJ_ICON_PNG = ASSETS_DIR / "dj_icon.png"
DJ_ICON_ICO = ASSETS_DIR / "dj_icon.ico"

# Global cache of raw PIL RGBA images (Tk-root independent)
_PIL_CACHE: Dict[Tuple, Image.Image] = {}


def _get_or_render(key: Tuple, size: int, renderer) -> Image.Image:
    """Render at 4x resolution with LANCZOS downsampling and cache raw PIL Image."""
    if key in _PIL_CACHE:
        return _PIL_CACHE[key]
    scale = 4
    big = size * scale
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    renderer(img, draw, big, scale)
    down = img.resize((size, size), Image.Resampling.LANCZOS)
    _PIL_CACHE[key] = down
    return down


def _hex_rgba(hex_color: str, alpha: int = 255) -> Tuple[int, int, int, int]:
    h = hex_color.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), alpha)


class SafeCTkImage(ctk.CTkImage):
    """CTkImage bound to an explicit Tk root master so multi-root test suites never mismatch pyimages."""

    def __init__(self, *args, master=None, **kwargs):
        super().__init__(*args, **kwargs)
        self._tk_master = master

    def _get_scaled_light_photo_image(self, scaled_size: Tuple[int, int]) -> "ImageTk.PhotoImage":
        if scaled_size in self._scaled_light_photo_images:
            return self._scaled_light_photo_images[scaled_size]
        kw = {"master": self._tk_master} if self._tk_master is not None else {}
        self._scaled_light_photo_images[scaled_size] = ImageTk.PhotoImage(
            self._light_image.resize(scaled_size), **kw
        )
        return self._scaled_light_photo_images[scaled_size]

    def _get_scaled_dark_photo_image(self, scaled_size: Tuple[int, int]) -> "ImageTk.PhotoImage":
        if scaled_size in self._scaled_dark_photo_images:
            return self._scaled_dark_photo_images[scaled_size]
        kw = {"master": self._tk_master} if self._tk_master is not None else {}
        self._scaled_dark_photo_images[scaled_size] = ImageTk.PhotoImage(
            self._dark_image.resize(scaled_size), **kw
        )
        return self._scaled_dark_photo_images[scaled_size]


def _ctk_img(pil_img: Image.Image, display_size: Tuple[int, int], master=None) -> ctk.CTkImage:
    return SafeCTkImage(light_image=pil_img, dark_image=pil_img, size=display_size, master=master)


# =============================================================================
# BRAND & HERO GRAPHICS
# =============================================================================

def get_app_ico_path() -> Optional[str]:
    """Return filesystem path to bundled Windows .ico asset for taskbar & window icon."""
    if DJ_ICON_ICO.is_file():
        return str(DJ_ICON_ICO)
    return None


def get_app_logo_image(size: int = 30, master=None) -> ctk.CTkImage:
    """Return the custom circular DJ badge logo image, falling back to vector draw if missing."""
    key = ("app_logo_dj", size)
    if key not in _PIL_CACHE and DJ_ICON_PNG.is_file():
        try:
            raw = Image.open(DJ_ICON_PNG).convert("RGBA")
            _PIL_CACHE[key] = raw.resize((size * 2, size * 2), Image.Resampling.LANCZOS)
        except Exception:
            pass

    if key in _PIL_CACHE:
        return _ctk_img(_PIL_CACHE[key], (size, size), master=master)

    def _render(img, draw, big, s):
        pad = 2 * s
        r = 7 * s
        draw.rounded_rectangle(
            [pad, pad, big - pad, big - pad],
            radius=r,
            fill=(79, 140, 255, 255),
            outline=(120, 170, 255, 160),
            width=max(1, s)
        )
        pts = [
            (big * 0.24, big * 0.50),
            (big * 0.77, big * 0.24),
            (big * 0.57, big * 0.77),
            (big * 0.46, big * 0.56),
        ]
        draw.polygon(pts, fill=(255, 255, 255, 245))
        draw.line([(big * 0.46, big * 0.56), (big * 0.77, big * 0.24)], fill=(45, 95, 200, 220), width=max(1, int(1.3 * s)))

    pil_img = _get_or_render(("app_logo_blue", size), size * 2, _render)
    return _ctk_img(pil_img, (size, size), master=master)


def get_window_photo_icon(master=None) -> ImageTk.PhotoImage:
    """Return high-resolution Tkinter PhotoImage for root.iconphoto (DJ emblem)."""
    if DJ_ICON_PNG.is_file():
        try:
            pil_img = Image.open(DJ_ICON_PNG).convert("RGBA").resize((64, 64), Image.Resampling.LANCZOS)
            kw = {"master": master} if master is not None else {}
            return ImageTk.PhotoImage(pil_img, **kw)
        except Exception:
            pass
    pil_img = get_app_logo_image(32, master=master)._light_image
    kw = {"master": master} if master is not None else {}
    return ImageTk.PhotoImage(pil_img, **kw)


def get_hero_target_image(size: int = 44, master=None) -> ctk.CTkImage:
    """Clean slate/blue circular speedometer-target icon without heavy glow."""
    key = ("hero_target_slate", size)
    if key not in _PIL_CACHE:
        scale = 4
        big = size * 2 * scale
        img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        cx, cy = big // 2, big // 2
        orb_r = int(big * 0.40)
        draw.ellipse(
            [cx - orb_r, cy - orb_r, cx + orb_r, cy + orb_r],
            fill=(39, 45, 57, 255),
            outline=(79, 140, 255, 220),
            width=max(2, int(big * 0.035))
        )
        r2 = int(big * 0.24)
        draw.ellipse(
            [cx - r2, cy - r2, cx + r2, cy + r2],
            outline=(54, 207, 201, 220),
            width=max(2, int(big * 0.028))
        )
        tick = int(big * 0.31)
        gap = int(big * 0.11)
        lw = max(2, int(big * 0.025))
        draw.line([(cx - tick, cy), (cx - gap, cy)], fill=(232, 236, 244, 230), width=lw)
        draw.line([(cx + gap, cy), (cx + tick, cy)], fill=(232, 236, 244, 230), width=lw)
        draw.line([(cx, cy - tick), (cx, cy - gap)], fill=(232, 236, 244, 230), width=lw)
        draw.line([(cx, cy + gap), (cx, cy + tick)], fill=(232, 236, 244, 230), width=lw)
        dr = int(big * 0.06)
        draw.ellipse([cx - dr, cy - dr, cx + dr, cy + dr], fill=(79, 140, 255, 255))

        _PIL_CACHE[key] = img.resize((size * 2, size * 2), Image.Resampling.LANCZOS)

    return _ctk_img(_PIL_CACHE[key], (size, size), master=master)


# =============================================================================
# CRISP TOOLBAR, TAB & CARD ICONS
# =============================================================================

def get_icon(name: str, color: str = "#c4c9e0", size: int = 14, master=None) -> ctk.CTkImage:
    """Return a crisp anti-aliased CTkImage icon by name and hex color."""
    key = ("icon", name, color, size)

    def _render(img, draw, big, s):
        fg = _hex_rgba(color, 255)
        lw = max(2, int(big * 0.085))
        m = big * 0.16

        if name == "new_file":
            draw.rounded_rectangle([m, m * 0.8, big - m * 1.1, big - m * 0.8], radius=big * 0.1, outline=fg, width=lw)
            cx, cy = big * 0.56, big * 0.58
            d = big * 0.15
            draw.line([(cx - d, cy), (cx + d, cy)], fill=fg, width=lw)
            draw.line([(cx, cy - d), (cx, cy + d)], fill=fg, width=lw)

        elif name == "open_file":
            draw.polygon(
                [(m, big * 0.25), (big * 0.44, big * 0.25), (big * 0.52, big * 0.35), (big - m, big * 0.35),
                 (big - m, big * 0.80), (m, big * 0.80)],
                outline=fg, width=lw
            )
            draw.line([(m, big * 0.44), (big - m, big * 0.44)], fill=fg, width=lw)

        elif name == "save_file":
            draw.rounded_rectangle([m, m, big - m, big - m], radius=big * 0.1, outline=fg, width=lw)
            draw.rectangle([big * 0.30, m, big * 0.68, big * 0.40], outline=fg, width=lw)
            draw.rectangle([big * 0.30, big * 0.58, big * 0.70, big - m], outline=fg, width=lw)

        elif name == "checkpoint_ok":
            draw.ellipse([m, m, big - m, big - m], fill=_hex_rgba(color, 45), outline=fg, width=lw)
            draw.line([(big * 0.31, big * 0.52), (big * 0.45, big * 0.66), (big * 0.70, big * 0.36)], fill=fg, width=int(lw * 1.15))

        elif name == "clock" or name == "timer":
            draw.ellipse([m, m, big - m, big - m], outline=fg, width=lw)
            cx, cy = big * 0.50, big * 0.52
            draw.line([(cx, cy), (cx, big * 0.30)], fill=fg, width=lw)
            draw.line([(cx, cy), (big * 0.67, cy + big * 0.08)], fill=fg, width=lw)

        elif name == "settings":
            cx, cy = big * 0.5, big * 0.5
            r_out = big * 0.30
            r_in = big * 0.13
            draw.ellipse([cx - r_out, cy - r_out, cx + r_out, cy + r_out], outline=fg, width=lw)
            draw.ellipse([cx - r_in, cy - r_in, cx + r_in, cy + r_in], outline=fg, width=lw)
            import math
            for deg in range(0, 360, 45):
                rad = math.radians(deg)
                x1 = cx + math.cos(rad) * (r_out - lw * 0.3)
                y1 = cy + math.sin(rad) * (r_out - lw * 0.3)
                x2 = cx + math.cos(rad) * (r_out + big * 0.09)
                y2 = cy + math.sin(rad) * (r_out + big * 0.09)
                draw.line([(x1, y1), (x2, y2)], fill=fg, width=lw)

        elif name == "bolt":
            pts = [
                (big * 0.56, big * 0.14),
                (big * 0.25, big * 0.54),
                (big * 0.49, big * 0.54),
                (big * 0.42, big * 0.86),
                (big * 0.75, big * 0.45),
                (big * 0.51, big * 0.45),
            ]
            draw.polygon(pts, fill=fg)

        elif name == "keyboard":
            draw.rounded_rectangle([m * 0.7, big * 0.26, big - m * 0.7, big * 0.74], radius=big * 0.1, outline=fg, width=lw)
            for rx in (0.28, 0.43, 0.58, 0.72):
                draw.line([(big * rx, big * 0.42), (big * (rx + 0.04), big * 0.42)], fill=fg, width=lw)
            draw.line([(big * 0.32, big * 0.60), (big * 0.68, big * 0.60)], fill=fg, width=lw)

        elif name == "mouse":
            draw.rounded_rectangle([big * 0.30, big * 0.16, big * 0.70, big * 0.84], radius=big * 0.20, outline=fg, width=lw)
            draw.line([(big * 0.50, big * 0.28), (big * 0.50, big * 0.44)], fill=fg, width=int(lw * 1.1))

        elif name == "coffee":
            draw.rounded_rectangle([big * 0.20, big * 0.36, big * 0.68, big * 0.80], radius=big * 0.1, outline=fg, width=lw)
            draw.arc([big * 0.60, big * 0.42, big * 0.84, big * 0.68], start=270, end=90, fill=fg, width=lw)
            draw.line([(big * 0.34, big * 0.18), (big * 0.34, big * 0.28)], fill=fg, width=lw)
            draw.line([(big * 0.50, big * 0.16), (big * 0.50, big * 0.28)], fill=fg, width=lw)

        elif name == "activity":
            draw.line([(big * 0.24, big * 0.78), (big * 0.24, big * 0.52)], fill=fg, width=int(lw * 1.25))
            draw.line([(big * 0.48, big * 0.78), (big * 0.48, big * 0.24)], fill=fg, width=int(lw * 1.25))
            draw.line([(big * 0.72, big * 0.78), (big * 0.72, big * 0.40)], fill=fg, width=int(lw * 1.25))

        elif name == "human":
            draw.ellipse([big * 0.36, big * 0.20, big * 0.64, big * 0.48], outline=fg, width=lw)
            draw.arc([big * 0.20, big * 0.52, big * 0.80, big * 0.96], start=180, end=360, fill=fg, width=lw)

        elif name == "copy":
            draw.rounded_rectangle([big * 0.34, big * 0.32, big * 0.82, big * 0.82], radius=big * 0.08, outline=fg, width=lw)
            draw.line([(big * 0.66, big * 0.24), (big * 0.66, big * 0.18), (big * 0.18, big * 0.18),
                       (big * 0.18, big * 0.66), (big * 0.26, big * 0.66)], fill=fg, width=lw)

        elif name == "expand":
            # Two opposite corner arrows
            draw.line([(big * 0.58, big * 0.20), (big * 0.80, big * 0.20), (big * 0.80, big * 0.42)], fill=fg, width=lw)
            draw.line([(big * 0.80, big * 0.20), (big * 0.56, big * 0.44)], fill=fg, width=lw)
            draw.line([(big * 0.42, big * 0.80), (big * 0.20, big * 0.80), (big * 0.20, big * 0.58)], fill=fg, width=lw)
            draw.line([(big * 0.20, big * 0.80), (big * 0.44, big * 0.56)], fill=fg, width=lw)

        elif name == "play":
            draw.polygon([(big * 0.28, big * 0.20), (big * 0.82, big * 0.50), (big * 0.28, big * 0.80)], fill=fg)

        elif name == "pause":
            w = max(2, int(big * 0.14))
            draw.rounded_rectangle([big * 0.26, big * 0.22, big * 0.26 + w, big * 0.78], radius=2, fill=fg)
            draw.rounded_rectangle([big * 0.58, big * 0.22, big * 0.58 + w, big * 0.78], radius=2, fill=fg)

        elif name == "resume":
            draw.polygon([(big * 0.22, big * 0.22), (big * 0.60, big * 0.50), (big * 0.22, big * 0.78)], fill=fg)
            draw.rounded_rectangle([big * 0.66, big * 0.24, big * 0.78, big * 0.76], radius=2, fill=fg)

        elif name == "stop":
            draw.rounded_rectangle([big * 0.24, big * 0.24, big * 0.76, big * 0.76], radius=big * 0.1, fill=fg)

        elif name == "code_file":
            draw.rounded_rectangle([m, m * 0.8, big - m, big - m * 0.8], radius=big * 0.1, outline=fg, width=lw)
            draw.line([(big * 0.36, big * 0.42), (big * 0.28, big * 0.52), (big * 0.36, big * 0.62)], fill=fg, width=lw)
            draw.line([(big * 0.64, big * 0.42), (big * 0.72, big * 0.52), (big * 0.64, big * 0.62)], fill=fg, width=lw)

        elif name == "dot":
            r = big * 0.30
            cx, cy = big * 0.5, big * 0.5
            draw.ellipse([cx - r * 1.3, cy - r * 1.3, cx + r * 1.3, cy + r * 1.3], fill=_hex_rgba(color, 70))
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=fg)

        elif name == "shield":
            pts = [
                (big * 0.50, big * 0.15),
                (big * 0.80, big * 0.27),
                (big * 0.76, big * 0.62),
                (big * 0.50, big * 0.85),
                (big * 0.24, big * 0.62),
                (big * 0.20, big * 0.27),
            ]
            draw.polygon(pts, outline=fg, width=lw)

        elif name == "reset":
            draw.arc([big * 0.20, big * 0.20, big * 0.80, big * 0.80], start=45, end=330, fill=fg, width=lw)
            draw.polygon([(big * 0.76, big * 0.18), (big * 0.84, big * 0.42), (big * 0.60, big * 0.36)], fill=fg)

        elif name == "history":
            draw.arc([big * 0.18, big * 0.18, big * 0.82, big * 0.82], start=35, end=315, fill=fg, width=lw)
            draw.polygon([(big * 0.14, big * 0.28), (big * 0.36, big * 0.22), (big * 0.22, big * 0.46)], fill=fg)
            cx, cy = big * 0.50, big * 0.50
            draw.line([(cx, cy), (cx, big * 0.32)], fill=fg, width=lw)
            draw.line([(cx, cy), (big * 0.66, big * 0.58)], fill=fg, width=lw)

        elif name == "help":
            draw.ellipse([big * 0.16, big * 0.16, big * 0.84, big * 0.84], outline=fg, width=lw)
            draw.arc([big * 0.35, big * 0.28, big * 0.65, big * 0.52], start=180, end=20, fill=fg, width=lw)
            draw.line([(big * 0.50, big * 0.50), (big * 0.50, big * 0.60)], fill=fg, width=lw)
            r_dot = max(2, int(lw * 0.65))
            draw.ellipse([big * 0.50 - r_dot, big * 0.69 - r_dot, big * 0.50 + r_dot, big * 0.69 + r_dot], fill=fg)

        elif name == "continue":
            draw.rounded_rectangle([big * 0.20, big * 0.24, big * 0.30, big * 0.76], radius=2, fill=fg)
            draw.polygon([(big * 0.40, big * 0.22), (big * 0.82, big * 0.50), (big * 0.40, big * 0.78)], fill=fg)

    pil_img = _get_or_render(key, size * 2, _render)
    return _ctk_img(pil_img, (size, size), master=master)


def get_lang_badge_icon(language: str, size: int = 14, master=None) -> ctk.CTkImage:
    """Crisp colored language dot/badge icon for editor footer."""
    colors = {
        "Python": "#facc15",
        "JavaScript": "#f59e0b",
        "HTML": "#f97316",
        "CSS": "#38bdf8",
        "SQL": "#22C55E",
        "Plain Text": "#A4ADBD",
    }
    c = colors.get(language, "#4F8CFF")
    return get_icon("code_file", color=c, size=size, master=master)
