"""
DeskPilot UI Flat Vector Icon & Brand Graphic Renderer
Generates crisp, studio-grade 8x supersampled flat icons using Pillow
and wraps them cleanly in SafeCTkImage objects bound to their Tk root.
"""

import math
from pathlib import Path
from typing import Dict, Optional, Tuple
from PIL import Image, ImageDraw, ImageTk
import customtkinter as ctk

ASSETS_DIR = Path(__file__).resolve().parent / "assets"
DJ_ICON_PNG = ASSETS_DIR / "dj_icon.png"
DJ_ICON_ICO = ASSETS_DIR / "photos.ico"

# Global cache of raw PIL RGBA images (Tk-root independent)
_PIL_CACHE: Dict[Tuple, Image.Image] = {}


def _get_or_render(key: Tuple, render_size: int, renderer) -> Image.Image:
    """Render at 8x supersampling with LANCZOS downsampling for razor-sharp flat icons."""
    if key in _PIL_CACHE:
        return _PIL_CACHE[key]
    scale = 8
    big = render_size * scale
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    renderer(img, draw, big, scale)
    down = img.resize((render_size, render_size), Image.Resampling.LANCZOS)
    _PIL_CACHE[key] = down
    return down


def _hex_rgba(hex_color: str, alpha: int = 255) -> Tuple[int, int, int, int]:
    h = hex_color.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), alpha)


def _cap_line(draw: ImageDraw.ImageDraw, p1: Tuple[float, float], p2: Tuple[float, float], fill, width: int):
    """Draw an anti-aliased line with smooth rounded endcaps."""
    draw.line([p1, p2], fill=fill, width=width)
    r = width / 2.0
    for px, py in (p1, p2):
        draw.ellipse([px - r, py - r, px + r, py + r], fill=fill)


def _cap_polyline(draw: ImageDraw.ImageDraw, pts, fill, width: int):
    """Draw a smooth connected path with rounded caps and joints."""
    r = width / 2.0
    for i in range(len(pts) - 1):
        draw.line([pts[i], pts[i + 1]], fill=fill, width=width)
    for px, py in pts:
        draw.ellipse([px - r, py - r, px + r, py + r], fill=fill)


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
# BRAND & WINDOW ICON ASSETS
# =============================================================================

def get_app_ico_path() -> Optional[str]:
    """Return filesystem path to bundled Windows .ico asset (photos.ico)."""
    if DJ_ICON_ICO.is_file():
        return str(DJ_ICON_ICO)
    return None


def get_app_logo_image(size: int = 30, master=None) -> ctk.CTkImage:
    """Return the custom circular DJ badge logo image (dj_icon.png), falling back to vector draw if missing."""
    key = ("app_logo_dj", size)
    if key not in _PIL_CACHE and DJ_ICON_PNG.is_file():
        try:
            with Image.open(DJ_ICON_PNG) as raw:
                _PIL_CACHE[key] = raw.convert("RGBA").resize((size * 2, size * 2), Image.Resampling.LANCZOS)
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
            fill=(24, 153, 214, 255),
            outline=(36, 180, 251, 200),
            width=max(2, s)
        )
        pts = [
            (big * 0.24, big * 0.50),
            (big * 0.77, big * 0.24),
            (big * 0.57, big * 0.77),
            (big * 0.46, big * 0.56),
        ]
        draw.polygon(pts, fill=(255, 255, 255, 245))

    pil_img = _get_or_render(("app_logo_blue", size), size * 2, _render)
    return _ctk_img(pil_img, (size, size), master=master)


def get_window_photo_icon(master=None) -> ImageTk.PhotoImage:
    """Return high-resolution Tkinter PhotoImage for root.iconphoto from photos.ico."""
    target_src = DJ_ICON_ICO if DJ_ICON_ICO.is_file() else DJ_ICON_PNG
    if target_src.is_file():
        try:
            with Image.open(target_src) as raw:
                pil_img = raw.convert("RGBA").resize((64, 64), Image.Resampling.LANCZOS)
            kw = {"master": master} if master is not None else {}
            return ImageTk.PhotoImage(pil_img, **kw)
        except Exception:
            pass
    pil_img = get_app_logo_image(32, master=master)._light_image
    kw = {"master": master} if master is not None else {}
    return ImageTk.PhotoImage(pil_img, **kw)


def get_hero_target_image(size: int = 44, master=None) -> ctk.CTkImage:
    """Clean circular speedometer-target graphic."""
    key = ("hero_target_flat", size)
    if key not in _PIL_CACHE:
        scale = 6
        big = size * 2 * scale
        img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        cx, cy = big // 2, big // 2
        orb_r = int(big * 0.41)
        draw.ellipse(
            [cx - orb_r, cy - orb_r, cx + orb_r, cy + orb_r],
            fill=(28, 35, 48, 255),
            outline=(36, 180, 251, 240),
            width=max(2, int(big * 0.04))
        )
        r2 = int(big * 0.25)
        draw.ellipse(
            [cx - r2, cy - r2, cx + r2, cy + r2],
            outline=(54, 207, 201, 220),
            width=max(2, int(big * 0.03))
        )
        tick = int(big * 0.32)
        gap = int(big * 0.12)
        lw = max(2, int(big * 0.03))
        _cap_line(draw, (cx - tick, cy), (cx - gap, cy), (232, 236, 244, 235), lw)
        _cap_line(draw, (cx + gap, cy), (cx + tick, cy), (232, 236, 244, 235), lw)
        _cap_line(draw, (cx, cy - tick), (cx, cy - gap), (232, 236, 244, 235), lw)
        _cap_line(draw, (cx, cy + gap), (cx, cy + tick), (232, 236, 244, 235), lw)
        dr = int(big * 0.065)
        draw.ellipse([cx - dr, cy - dr, cx + dr, cy + dr], fill=(36, 180, 251, 255))

        _PIL_CACHE[key] = img.resize((size * 2, size * 2), Image.Resampling.LANCZOS)

    return _ctk_img(_PIL_CACHE[key], (size, size), master=master)


# =============================================================================
# CRISP FLAT VECTOR ICONS (LUCIDE / TABLER GEOMETRY)
# =============================================================================

def get_icon(name: str, color: str = "#E8ECF4", size: int = 15, master=None) -> ctk.CTkImage:
    """Return a clean, modern flat vector CTkImage icon at 2x HiDPI resolution."""
    key = ("flat_icon_v2", name, color, size)

    def _render(img, draw, big, _s):
        fg = _hex_rgba(color, 255)
        soft = _hex_rgba(color, 55)
        lw = max(3, int(big * 0.078))
        sw = max(2, int(big * 0.062))

        if name == "new_file":
            # Crisp folded document + clean '+' in lower-right
            fold = big * 0.62
            x0, y0, x1, y1 = big * 0.22, big * 0.14, big * 0.78, big * 0.86
            r = big * 0.08
            draw.rounded_rectangle([x0, y0, x1, y1], radius=r, fill=soft, outline=fg, width=sw)
            # Fold corner accent
            _cap_polyline(draw, [(fold, y0 + sw * 0.3), (fold, y0 + big * 0.18), (x1 - sw * 0.3, y0 + big * 0.18)], fg, sw)
            # Center clean '+'
            cx, cy, d = big * 0.50, big * 0.57, big * 0.13
            _cap_line(draw, (cx - d, cy), (cx + d, cy), fg, lw)
            _cap_line(draw, (cx, cy - d), (cx, cy + d), fg, lw)

        elif name == "open_file":
            # Sleek flat folder silhouette (filled tab + rounded front flap)
            draw.rounded_rectangle([big * 0.14, big * 0.22, big * 0.46, big * 0.44], radius=big * 0.06, fill=fg)
            draw.rounded_rectangle([big * 0.14, big * 0.30, big * 0.86, big * 0.80], radius=big * 0.09, fill=soft, outline=fg, width=sw)
            _cap_line(draw, (big * 0.16, big * 0.43), (big * 0.84, big * 0.43), fg, sw)

        elif name == "save_file":
            # Clean flat floppy disk with top metal slider & bottom label card
            m = big * 0.16
            draw.rounded_rectangle([m, m, big - m, big - m], radius=big * 0.10, fill=soft, outline=fg, width=sw)
            draw.rounded_rectangle([big * 0.29, m, big * 0.67, big * 0.40], radius=big * 0.04, fill=fg)
            draw.rounded_rectangle([big * 0.28, big * 0.55, big * 0.72, big - m], radius=big * 0.05, outline=fg, width=sw)

        elif name == "history":
            # Crisp counter-clockwise circular arrow + clean clock hand
            m = big * 0.16
            draw.arc([m, m, big - m, big - m], start=35, end=315, fill=fg, width=lw)
            # Crisp triangle arrowhead on top-left
            draw.polygon([
                (big * 0.13, big * 0.30),
                (big * 0.37, big * 0.20),
                (big * 0.24, big * 0.46)
            ], fill=fg)
            cx, cy = big * 0.52, big * 0.52
            _cap_polyline(draw, [(cx, big * 0.33), (cx, cy), (big * 0.66, big * 0.60)], fg, lw)

        elif name == "checkpoint_ok":
            m = big * 0.14
            draw.ellipse([m, m, big - m, big - m], fill=soft, outline=fg, width=sw)
            _cap_polyline(draw, [(big * 0.31, big * 0.52), (big * 0.45, big * 0.67), (big * 0.71, big * 0.36)], fg, lw)

        elif name == "clock" or name == "timer":
            m = big * 0.14
            draw.ellipse([m, m, big - m, big - m], fill=soft, outline=fg, width=sw)
            cx, cy = big * 0.50, big * 0.51
            _cap_polyline(draw, [(cx, big * 0.28), (cx, cy), (big * 0.67, big * 0.60)], fg, lw)

        elif name == "settings":
            # Smooth 8-tooth precision cogwheel
            cx, cy = big * 0.50, big * 0.50
            pts = []
            r_outer = big * 0.40
            r_mid = big * 0.31
            steps = 8
            for k in range(steps):
                a0 = (2 * math.pi * k) / steps
                for off, rad in ((-0.16, r_mid), (-0.11, r_outer), (0.11, r_outer), (0.16, r_mid)):
                    ang = a0 + off
                    pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
            draw.polygon(pts, fill=soft, outline=fg, width=max(2, int(sw * 0.85)))
            r_in = big * 0.13
            draw.ellipse([cx - r_in, cy - r_in, cx + r_in, cy + r_in], fill=(28, 32, 41, 255), outline=fg, width=sw)

        elif name == "bolt":
            pts = [
                (big * 0.55, big * 0.12),
                (big * 0.22, big * 0.55),
                (big * 0.48, big * 0.55),
                (big * 0.42, big * 0.88),
                (big * 0.78, big * 0.45),
                (big * 0.52, big * 0.45),
            ]
            draw.polygon(pts, fill=fg)

        elif name == "keyboard":
            # Crisp mechanical keyboard silhouette with individual rounded keycaps & spacebar
            draw.rounded_rectangle([big * 0.08, big * 0.23, big * 0.92, big * 0.77], radius=big * 0.11, fill=soft, outline=fg, width=sw)
            kw_s = big * 0.095
            for rx in (0.19, 0.34, 0.49, 0.64, 0.79):
                kx = big * rx
                draw.rounded_rectangle([kx - kw_s * 0.5, big * 0.35, kx + kw_s * 0.5, big * 0.45], radius=big * 0.025, fill=fg)
            for rx in (0.24, 0.41, 0.58, 0.74):
                kx = big * rx
                draw.rounded_rectangle([kx - kw_s * 0.55, big * 0.50, kx + kw_s * 0.55, big * 0.59], radius=big * 0.025, fill=fg)
            draw.rounded_rectangle([big * 0.29, big * 0.63, big * 0.71, big * 0.70], radius=big * 0.03, fill=fg)

        elif name == "mouse":
            # Sleek ergonomic mouse body + center scroll pill + shoulder seam
            draw.rounded_rectangle([big * 0.26, big * 0.13, big * 0.74, big * 0.87], radius=big * 0.24, fill=soft, outline=fg, width=sw)
            _cap_line(draw, (big * 0.28, big * 0.44), (big * 0.72, big * 0.44), fg, max(2, int(sw * 0.75)))
            draw.rounded_rectangle([big * 0.46, big * 0.24, big * 0.54, big * 0.40], radius=big * 0.04, fill=fg)

        elif name == "coffee":
            draw.rounded_rectangle([big * 0.18, big * 0.38, big * 0.68, big * 0.84], radius=big * 0.11, fill=soft, outline=fg, width=sw)
            draw.arc([big * 0.60, big * 0.43, big * 0.85, big * 0.70], start=270, end=90, fill=fg, width=sw)
            _cap_line(draw, (big * 0.34, big * 0.18), (big * 0.34, big * 0.30), fg, sw)
            _cap_line(draw, (big * 0.51, big * 0.14), (big * 0.51, big * 0.29), fg, sw)

        elif name == "activity":
            bw = max(4, int(big * 0.14))
            draw.rounded_rectangle([big * 0.17, big * 0.50, big * 0.17 + bw, big * 0.82], radius=bw * 0.4, fill=fg)
            draw.rounded_rectangle([big * 0.43, big * 0.20, big * 0.43 + bw, big * 0.82], radius=bw * 0.4, fill=fg)
            draw.rounded_rectangle([big * 0.69, big * 0.36, big * 0.69 + bw, big * 0.82], radius=bw * 0.4, fill=fg)

        elif name == "human":
            draw.ellipse([big * 0.35, big * 0.18, big * 0.65, big * 0.48], fill=soft, outline=fg, width=sw)
            draw.arc([big * 0.18, big * 0.52, big * 0.82, big * 0.98], start=180, end=360, fill=fg, width=lw)

        elif name == "copy":
            draw.rounded_rectangle([big * 0.34, big * 0.32, big * 0.84, big * 0.84], radius=big * 0.09, fill=soft, outline=fg, width=sw)
            _cap_polyline(
                draw,
                [(big * 0.66, big * 0.24), (big * 0.66, big * 0.17), (big * 0.17, big * 0.17),
                 (big * 0.17, big * 0.67), (big * 0.26, big * 0.67)],
                fg, sw
            )

        elif name == "expand":
            _cap_polyline(draw, [(big * 0.58, big * 0.18), (big * 0.82, big * 0.18), (big * 0.82, big * 0.42)], fg, lw)
            _cap_line(draw, (big * 0.82, big * 0.18), (big * 0.56, big * 0.44), fg, lw)
            _cap_polyline(draw, [(big * 0.42, big * 0.82), (big * 0.18, big * 0.82), (big * 0.18, big * 0.58)], fg, lw)
            _cap_line(draw, (big * 0.18, big * 0.82), (big * 0.44, big * 0.56), fg, lw)

        elif name == "play":
            draw.polygon([(big * 0.26, big * 0.18), (big * 0.84, big * 0.50), (big * 0.26, big * 0.82)], fill=fg)

        elif name == "pause":
            bw = max(4, int(big * 0.17))
            draw.rounded_rectangle([big * 0.24, big * 0.20, big * 0.24 + bw, big * 0.80], radius=bw * 0.35, fill=fg)
            draw.rounded_rectangle([big * 0.58, big * 0.20, big * 0.58 + bw, big * 0.80], radius=bw * 0.35, fill=fg)

        elif name == "resume":
            draw.polygon([(big * 0.20, big * 0.20), (big * 0.60, big * 0.50), (big * 0.20, big * 0.80)], fill=fg)
            draw.rounded_rectangle([big * 0.67, big * 0.22, big * 0.81, big * 0.78], radius=big * 0.05, fill=fg)

        elif name == "stop":
            draw.rounded_rectangle([big * 0.22, big * 0.22, big * 0.78, big * 0.78], radius=big * 0.12, fill=fg)

        elif name == "continue":
            draw.rounded_rectangle([big * 0.18, big * 0.22, big * 0.31, big * 0.78], radius=big * 0.05, fill=fg)
            draw.polygon([(big * 0.41, big * 0.20), (big * 0.84, big * 0.50), (big * 0.41, big * 0.80)], fill=fg)

        elif name == "code_file":
            draw.rounded_rectangle([big * 0.14, big * 0.14, big * 0.86, big * 0.86], radius=big * 0.12, fill=soft, outline=fg, width=sw)
            _cap_polyline(draw, [(big * 0.39, big * 0.38), (big * 0.26, big * 0.50), (big * 0.39, big * 0.62)], fg, sw)
            _cap_polyline(draw, [(big * 0.61, big * 0.38), (big * 0.74, big * 0.50), (big * 0.61, big * 0.62)], fg, sw)

        elif name == "dot":
            r = big * 0.30
            cx, cy = big * 0.50, big * 0.50
            draw.ellipse([cx - r * 1.35, cy - r * 1.35, cx + r * 1.35, cy + r * 1.35], fill=_hex_rgba(color, 75))
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=fg)

        elif name == "shield":
            pts = [
                (big * 0.50, big * 0.14),
                (big * 0.82, big * 0.26),
                (big * 0.77, big * 0.62),
                (big * 0.50, big * 0.87),
                (big * 0.23, big * 0.62),
                (big * 0.18, big * 0.26),
            ]
            draw.polygon(pts, fill=soft, outline=fg, width=sw)

        elif name == "reset":
            draw.arc([big * 0.18, big * 0.18, big * 0.82, big * 0.82], start=42, end=330, fill=fg, width=lw)
            draw.polygon([(big * 0.76, big * 0.17), (big * 0.86, big * 0.43), (big * 0.59, big * 0.37)], fill=fg)

        elif name == "help":
            draw.ellipse([big * 0.14, big * 0.14, big * 0.86, big * 0.86], fill=soft, outline=fg, width=sw)
            draw.arc([big * 0.34, big * 0.26, big * 0.66, big * 0.53], start=190, end=25, fill=fg, width=lw)
            _cap_line(draw, (big * 0.50, big * 0.51), (big * 0.50, big * 0.61), fg, lw)
            rd = max(3, int(lw * 0.68))
            draw.ellipse([big * 0.50 - rd, big * 0.72 - rd, big * 0.50 + rd, big * 0.72 + rd], fill=fg)

        elif name == "close":
            pad = big * 0.25
            _cap_line(draw, (pad, pad), (big - pad, big - pad), fg, lw)
            _cap_line(draw, (big - pad, pad), (pad, big - pad), fg, lw)

    pil_img = _get_or_render(key, size * 2, _render)
    return _ctk_img(pil_img, (size, size), master=master)


def get_lang_badge_icon(language: str, size: int = 14, master=None) -> ctk.CTkImage:
    """Crisp colored language icon for editor footer."""
    colors = {
        "Python": "#facc15",
        "JavaScript": "#f59e0b",
        "HTML": "#f97316",
        "CSS": "#38bdf8",
        "SQL": "#22C55E",
        "Plain Text": "#A4ADBD",
    }
    c = colors.get(language, "#24B4FB")
    return get_icon("code_file", color=c, size=size, master=master)
