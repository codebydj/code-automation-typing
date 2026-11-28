"""
DeskPilot - Modern Button Style Helpers
Provides:
  1. Pill-rounded solid/bordered hover fill buttons (border: 2px solid, bright hover fill, rounded 12px).
  2. Tactile 3D Uiverse-style buttons (#1899D6 / #1CB0F6 with 4px bottom shadow lip that depresses on press).
Both preserve genuine CTkButton API (.configure, .cget, .state) so all listeners and tests stay compatible.
"""

from typing import Tuple, Any
import customtkinter as ctk


def make_pill_button(
    parent,
    fill_color: str = "#24B4FB",
    hover_color: str = "#0071E2",
    border_color: str = "#24B4FB",
    text_color: str = "#FFFFFF",
    corner_radius: int = 12,
    border_width: int = 2,
    height: int = 34,
    **kwargs: Any,
) -> ctk.CTkButton:
    """Create a smooth pill-rounded bordered button inspired by clean modern web UI."""
    kwargs.setdefault("cursor", "hand2")
    kwargs.setdefault("font", ctk.CTkFont(family="Segoe UI", size=12, weight="bold"))
    return ctk.CTkButton(
        parent,
        corner_radius=corner_radius,
        border_width=border_width,
        border_color=border_color,
        fg_color=fill_color,
        hover_color=hover_color,
        text_color=text_color,
        height=height,
        **kwargs,
    )


def make_tactile_3d_button(
    parent,
    face_color: str = "#1899D6",
    hover_color: str = "#1CB0F6",
    lip_color: str = "#1175A6",
    text_color: str = "#FFFFFF",
    corner_radius: int = 14,
    height: int = 38,
    **kwargs: Any,
) -> Tuple[ctk.CTkFrame, ctk.CTkButton]:
    """
    Create a Uiverse-inspired 3D tactile button with a 4px bottom shadow lip that depresses on press.
    Returns (outer_wrapper_frame, inner_ctk_button) so callers can pack/grid outer_wrapper_frame while
    interacting directly with the genuine CTkButton instance.
    """
    wrapper = ctk.CTkFrame(
        parent,
        fg_color=lip_color,
        corner_radius=corner_radius,
        border_width=0,
    )
    wrapper._tactile_lip_color = lip_color  # type: ignore[attr-defined]

    kwargs.setdefault("cursor", "hand2")
    kwargs.setdefault("font", ctk.CTkFont(family="Segoe UI", size=13, weight="bold"))

    btn = ctk.CTkButton(
        wrapper,
        corner_radius=max(6, corner_radius - 2),
        border_width=0,
        fg_color=face_color,
        hover_color=hover_color,
        text_color=text_color,
        height=max(26, height - 4),
        **kwargs,
    )
    btn.pack(fill="both", expand=True, padx=0, pady=(0, 4))
    btn._tactile_wrapper = wrapper  # type: ignore[attr-defined]

    def _on_press(_e=None):
        try:
            if str(btn.cget("state")) != "disabled":
                btn.pack_configure(pady=(3, 1))
        except Exception:
            pass

    def _on_release(_e=None):
        try:
            btn.pack_configure(pady=(0, 4))
        except Exception:
            pass

    btn.bind("<ButtonPress-1>", _on_press, add="+")
    btn.bind("<ButtonRelease-1>", _on_release, add="+")
    btn.bind("<Leave>", _on_release, add="+")
    return wrapper, btn
