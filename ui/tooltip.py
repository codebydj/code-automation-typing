"""
DeskPilot - Lightweight Dark Slate Hover Tooltip Helper
Attaches crisp, screen-clamped explanatory tooltips to CustomTkinter and Tkinter widgets.
"""

import tkinter as tk
from typing import Optional


class ToolTip:
    """Floating hover tooltip styled for DeskPilot's dark slate UI."""

    def __init__(self, widget, text: str, delay_ms: int = 380, wraplength: int = 290):
        self.widget = widget
        self.text = text
        self.delay_ms = delay_ms
        self.wraplength = wraplength
        self._after_id: Optional[str] = None
        self._tip_window: Optional[tk.Toplevel] = None
        self._bind_events()

    def _bind_events(self):
        self._bind_recursive(self.widget)

    def _bind_recursive(self, w):
        try:
            w.bind("<Enter>", self._on_enter, add="+")
            w.bind("<Leave>", self._on_leave, add="+")
            w.bind("<ButtonPress>", self._on_leave, add="+")
            w.bind("<Destroy>", self._on_destroy, add="+")
            for child in w.winfo_children():
                self._bind_recursive(child)
        except Exception:
            pass

    def set_text(self, text: str):
        self.text = text
        if self._tip_window and self._tip_window.winfo_exists():
            try:
                for child in self._tip_window.winfo_children():
                    for sub in child.winfo_children():
                        if isinstance(sub, tk.Label):
                            sub.configure(text=text)
            except Exception:
                pass

    def _on_enter(self, _event=None):
        self._cancel()
        if not self.text:
            return
        try:
            if self.widget.winfo_exists():
                self._after_id = self.widget.after(self.delay_ms, self._show)
        except Exception:
            pass

    def _on_leave(self, _event=None):
        self._cancel()
        self._hide()

    def _on_destroy(self, event=None):
        if event is None or event.widget == self.widget:
            self._cancel()
            self._hide()

    def _cancel(self):
        if self._after_id:
            try:
                self.widget.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None

    def _show(self):
        self._after_id = None
        try:
            if not self.widget.winfo_exists() or not self.widget.winfo_viewable():
                return
        except Exception:
            return

        if self._tip_window is not None:
            return

        try:
            tw = tk.Toplevel(self.widget)
            tw.wm_overrideredirect(True)
            tw.attributes("-topmost", True)
            tw.configure(bg="#4F8CFF")

            inner = tk.Frame(tw, bg="#1C2029", padx=10, pady=6)
            inner.pack(padx=1, pady=1)

            lbl = tk.Label(
                inner,
                text=self.text,
                justify="left",
                bg="#1C2029",
                fg="#E8ECF4",
                font=("Segoe UI", 10),
                wraplength=self.wraplength,
            )
            lbl.pack()

            tw.update_idletasks()
            tip_w = tw.winfo_reqwidth()
            tip_h = tw.winfo_reqheight()

            root_x = self.widget.winfo_rootx()
            root_y = self.widget.winfo_rooty()
            w_h = self.widget.winfo_height()
            sw = self.widget.winfo_screenwidth()
            sh = self.widget.winfo_screenheight()

            x = max(8, min(root_x, sw - tip_w - 8))
            y = root_y + w_h + 6
            if y + tip_h > sh - 12:
                y = max(8, root_y - tip_h - 6)

            tw.wm_geometry(f"+{x}+{y}")
            self._tip_window = tw
        except Exception:
            self._hide()

    def _hide(self):
        if self._tip_window is not None:
            try:
                self._tip_window.destroy()
            except Exception:
                pass
            self._tip_window = None


def attach_tooltip(widget, text: str, delay_ms: int = 380) -> Optional[ToolTip]:
    """Attach (or update) a hover tooltip on a widget cleanly."""
    if widget is None:
        return None
    existing = getattr(widget, "_deskpilot_tooltip", None)
    if existing is not None:
        existing.set_text(text)
        return existing
    tip = ToolTip(widget, text=text, delay_ms=delay_ms)
    try:
        setattr(widget, "_deskpilot_tooltip", tip)
    except Exception:
        pass
    return tip
