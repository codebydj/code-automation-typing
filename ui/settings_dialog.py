"""
DeskPilot - Modern Settings Dialog
Provides an intuitive, clean interface to configure:
  - Custom typing speed (CPS) & cadence mode (Difficulty-Based vs Fixed CPS)
  - Custom human rest breaks (interval lines, duration min/max seconds)
  - Natural mouse movement between lines (interval, profile, target coordinates)
  - General options (countdown, indentation, sound alert, auto-scroll)
"""

import time
import threading
import tkinter as tk
from typing import Dict, Any, Callable, Optional
import customtkinter as ctk
import pyautogui

from config import DEFAULT_CONFIG, load_config, save_config
from ui.icons import get_icon
from utils.logger import logger


class SettingsDialog(ctk.CTkToplevel):
    """
    Settings dialog allowing user to customize typing speed, difficulty cadence,
    human rest break intervals, mouse movement, and editor preferences.
    """

    def __init__(self, parent, on_save_callback: Optional[Callable[[Dict[str, Any]], None]] = None):
        super().__init__(parent)

        self._is_destroyed = False
        self._active_timer_ids = set()

        self.title("DeskPilot – Settings & Custom Preferences")
        self.geometry("640x680")
        self.minsize(580, 560)
        self.transient(parent)
        self.grab_set()

        self.on_save_callback = on_save_callback
        self.config_data = load_config()

        # Build UI layout
        self._create_header()
        self._create_tabs_body()
        self._create_footer_actions()

        # Center dialog relative to parent
        self._center_window(parent)

    def destroy(self):
        """Cleanly cancel active timers and flag as destroyed to prevent callback exceptions."""
        self._is_destroyed = True
        for timer_id in list(self._active_timer_ids):
            try:
                self.after_cancel(timer_id)
            except Exception:
                pass
        self._active_timer_ids.clear()
        try:
            super().destroy()
        except Exception:
            pass

    def _safe_after(self, delay_ms: int, callback):
        """Schedule a callback safely; drops silently if dialog was closed or destroyed."""
        if getattr(self, "_is_destroyed", False):
            return None
        timer_id = None

        def wrapper():
            if timer_id in self._active_timer_ids:
                self._active_timer_ids.discard(timer_id)
            if getattr(self, "_is_destroyed", False):
                return
            try:
                if self.winfo_exists():
                    callback()
            except Exception:
                pass

        try:
            timer_id = self.after(delay_ms, wrapper)
            self._active_timer_ids.add(timer_id)
            return timer_id
        except Exception:
            return None

    def _safe_update_test_mouse_btn(self, **kwargs):
        """Safely configure test mouse button if dialog and widget still exist."""
        if getattr(self, "_is_destroyed", False):
            return
        try:
            if hasattr(self, "btn_test_mouse") and self.btn_test_mouse.winfo_exists():
                self.btn_test_mouse.configure(**kwargs)
        except Exception:
            pass

    def _safe_update_pick_btn(self, **kwargs):
        """Safely configure pick position button if dialog and widget still exist."""
        if getattr(self, "_is_destroyed", False):
            return
        try:
            if hasattr(self, "btn_pick_pos") and self.btn_pick_pos.winfo_exists():
                self.btn_pick_pos.configure(**kwargs)
        except Exception:
            pass

    def _center_window(self, parent):
        try:
            self.update_idletasks()
            pw = parent.winfo_width()
            ph = parent.winfo_height()
            px = parent.winfo_rootx()
            py = parent.winfo_rooty()
            w = self.winfo_width()
            h = self.winfo_height()
            x = px + max(0, (pw - w) // 2)
            y = py + max(0, (ph - h) // 2)
            self.geometry(f"+{x}+{y}")
        except Exception:
            pass

    def _create_header(self):
        """Top title banner."""
        hdr = ctk.CTkFrame(self, fg_color="#1C2029", height=58, corner_radius=0)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)

        title_lbl = ctk.CTkLabel(
            hdr,
            text="  Preferences & Automation Settings",
            image=get_icon("settings", "#4F8CFF", 18, master=self),
            compound="left",
            font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
            text_color="#E8ECF4"
        )
        title_lbl.pack(side="left", padx=16, pady=12)

        sub_lbl = ctk.CTkLabel(
            hdr,
            text="Customize speed, rest breaks, mouse movement & general behavior",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color="#A4ADBD"
        )
        sub_lbl.pack(side="right", padx=16, pady=12)

    def _create_tabs_body(self):
        """Tabbed view for settings categories."""
        self.tabview = ctk.CTkTabview(self, fg_color="#111318")
        self.tabview.pack(fill="both", expand=True, padx=12, pady=8)

        tab_speed = self.tabview.add("Speed & Cadence")
        tab_rest = self.tabview.add("Rest Breaks")
        tab_mouse = self.tabview.add("Mouse Movement")
        tab_general = self.tabview.add("General & Editor")

        self._build_speed_tab(tab_speed)
        self._build_rest_tab(tab_rest)
        self._build_mouse_tab(tab_mouse)
        self._build_general_tab(tab_general)

    # -------------------------------------------------------------------------
    # TAB 1: SPEED & CADENCE
    # -------------------------------------------------------------------------
    def _build_speed_tab(self, tab):
        typing_cfg = self.config_data.get("typing", {})

        # Speed Card
        c1 = ctk.CTkFrame(tab, fg_color="#1C2029", corner_radius=10, border_width=1, border_color="#343B49")
        c1.pack(fill="x", padx=10, pady=6)

        ctk.CTkLabel(
            c1,
            text="Typing Speed (Characters Per Second)",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#E8ECF4"
        ).pack(anchor="w", padx=12, pady=(10, 2))

        ctk.CTkLabel(
            c1,
            text="Set exact or custom typing rate. Default is 3.0 CPS. Supports any custom speed.",
            font=ctk.CTkFont(size=11),
            text_color="#94a3b8"
        ).pack(anchor="w", padx=12, pady=(0, 6))

        speed_row = ctk.CTkFrame(c1, fg_color="transparent")
        speed_row.pack(fill="x", padx=12, pady=(0, 10))

        current_speed = float(typing_cfg.get("speed_cps", 3.0))

        self.slider_speed = ctk.CTkSlider(
            speed_row,
            from_=0.5,
            to=10.0,
            number_of_steps=95,
            progress_color="#4F8CFF",
            button_color="#4F8CFF",
            button_hover_color="#E8ECF4",
            fg_color="#343B49",
            command=self._on_slider_speed_change
        )
        self.slider_speed.set(min(10.0, max(0.5, current_speed)))
        self.slider_speed.pack(side="left", fill="x", expand=True, padx=(0, 10))

        self.ent_speed = ctk.CTkEntry(speed_row, width=70, font=ctk.CTkFont(size=12, weight="bold"))
        self.ent_speed.insert(0, f"{current_speed:.1f}")
        self.ent_speed.pack(side="left")
        self.ent_speed.bind("<KeyRelease>", self._on_entry_speed_change)

        ctk.CTkLabel(speed_row, text="CPS", font=ctk.CTkFont(size=11), text_color="#cbd5e1").pack(side="left", padx=4)

        # Quick preset pills
        presets_row = ctk.CTkFrame(c1, fg_color="transparent")
        presets_row.pack(fill="x", padx=12, pady=(0, 10))
        ctk.CTkLabel(presets_row, text="Presets:", font=ctk.CTkFont(size=10), text_color="#64748b").pack(side="left", padx=(0, 6))
        for p in [1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 5.0]:
            btn = ctk.CTkButton(
                presets_row,
                text=f"{p} CPS",
                width=52,
                height=22,
                font=ctk.CTkFont(size=10),
                fg_color="#272D39",
                hover_color="#323947",
                border_width=1,
                border_color="#343B49",
                command=lambda val=p: self._set_speed_value(val)
            )
            btn.pack(side="left", padx=2)

        # Cadence Mode Card
        c2 = ctk.CTkFrame(tab, fg_color="#1C2029", corner_radius=10, border_width=1, border_color="#343B49")
        c2.pack(fill="x", padx=10, pady=6)

        ctk.CTkLabel(
            c2,
            text="Timing Cadence Mode",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#E8ECF4"
        ).pack(anchor="w", padx=12, pady=(10, 2))

        self.mode_var = tk.StringVar(
            value="Difficulty-Based" if typing_cfg.get("timing_mode", "difficulty") == "difficulty" else "Fixed CPS"
        )

        rb1 = ctk.CTkRadioButton(
            c2,
            text="Dynamic Character Difficulty (Natural human pacing, symbol & row effort)",
            variable=self.mode_var,
            value="Difficulty-Based"
        )
        rb1.pack(anchor="w", padx=14, pady=4)

        rb2 = ctk.CTkRadioButton(
            c2,
            text="Fixed CPS (Metronomic steady pace, exact character delay = 1 / CPS)",
            variable=self.mode_var,
            value="Fixed CPS"
        )
        rb2.pack(anchor="w", padx=14, pady=(2, 10))

        # Punctuation & Newline Delays Card
        c3 = ctk.CTkFrame(tab, fg_color="#1C2029", corner_radius=10, border_width=1, border_color="#343B49")
        c3.pack(fill="x", padx=10, pady=6)

        ctk.CTkLabel(
            c3,
            text="Fine Delays (Punctuation & Newline Pauses)",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#E8ECF4"
        ).pack(anchor="w", padx=12, pady=(10, 2))

        delays_row = ctk.CTkFrame(c3, fg_color="transparent")
        delays_row.pack(fill="x", padx=12, pady=(4, 10))

        ctk.CTkLabel(delays_row, text="Punctuation Pause:", font=ctk.CTkFont(size=11), text_color="#cbd5e1").pack(side="left")
        self.ent_punct = ctk.CTkEntry(delays_row, width=54)
        self.ent_punct.insert(0, str(int(float(typing_cfg.get("punct_delay", 0.150)) * 1000)))
        self.ent_punct.pack(side="left", padx=(4, 14))
        ctk.CTkLabel(delays_row, text="ms", font=ctk.CTkFont(size=10), text_color="#64748b").pack(side="left", padx=(0, 16))

        ctk.CTkLabel(delays_row, text="Newline Pause:", font=ctk.CTkFont(size=11), text_color="#cbd5e1").pack(side="left")
        self.ent_newline = ctk.CTkEntry(delays_row, width=54)
        self.ent_newline.insert(0, str(int(float(typing_cfg.get("newline_delay", 0.250)) * 1000)))
        self.ent_newline.pack(side="left", padx=(4, 4))
        ctk.CTkLabel(delays_row, text="ms", font=ctk.CTkFont(size=10), text_color="#64748b").pack(side="left")

        # Human Mistakes & Smart Indent Card
        c4 = ctk.CTkFrame(tab, fg_color="#1C2029", corner_radius=10, border_width=1, border_color="#343B49")
        c4.pack(fill="x", padx=10, pady=6)

        ctk.CTkLabel(
            c4,
            text="Human Mistake Simulation & Alignment Control",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#E8ECF4"
        ).pack(anchor="w", padx=12, pady=(10, 2))

        mistakes_cfg = self.config_data.get("mistakes", {})
        self.chk_mistakes = ctk.CTkCheckBox(
            c4,
            text="Simulate realistic human typos (mistypes adjacent key, pauses, backspaces one-by-one)",
            font=ctk.CTkFont(size=11),
            text_color="#f8fafc"
        )
        if mistakes_cfg.get("enabled", True):
            self.chk_mistakes.select()
        else:
            self.chk_mistakes.deselect()
        self.chk_mistakes.pack(anchor="w", padx=12, pady=(4, 4))

        mistake_row = ctk.CTkFrame(c4, fg_color="transparent")
        mistake_row.pack(fill="x", padx=32, pady=(0, 6))

        ctk.CTkLabel(mistake_row, text="Mistake Mode:", font=ctk.CTkFont(size=11), text_color="#94a3b8").pack(side="left")
        curr_mode = mistakes_cfg.get("mode", "both").lower()
        mode_default = "Mixed (Both Words & Typos)"
        if "word" in curr_mode:
            mode_default = "Word Mistakes (Jump Ahead & Erase)"
        elif "char" in curr_mode:
            mode_default = "Character Typos (Adjacent Keys)"

        self.opt_mistake_mode = ctk.CTkOptionMenu(
            mistake_row,
            values=[
                "Mixed (Both Words & Typos)",
                "Word Mistakes (Jump Ahead & Erase)",
                "Character Typos (Adjacent Keys)"
            ],
            width=210,
            height=26,
            fg_color="#272D39",
            button_color="#323947",
            button_hover_color="#343B49",
            text_color="#E8ECF4"
        )
        self.opt_mistake_mode.set(mode_default)
        self.opt_mistake_mode.pack(side="left", padx=(6, 16))

        ctk.CTkLabel(mistake_row, text="Frequency:", font=ctk.CTkFont(size=11), text_color="#94a3b8").pack(side="left")

        current_chance = float(mistakes_cfg.get("chance", 0.02))
        freq_default = "Normal (~2%)"
        if current_chance <= 0.015:
            freq_default = "Low (~1%)"
        elif current_chance >= 0.05:
            freq_default = "High (~6%)"
        elif current_chance >= 0.03:
            freq_default = "Frequent (~4%)"

        self.opt_mistake_freq = ctk.CTkOptionMenu(
            mistake_row,
            values=["Low (~1%)", "Normal (~2%)", "Frequent (~4%)", "High (~6%)"],
            width=130,
            height=26,
            fg_color="#272D39",
            button_color="#323947",
            button_hover_color="#343B49",
            text_color="#E8ECF4"
        )
        self.opt_mistake_freq.set(freq_default)
        self.opt_mistake_freq.pack(side="left", padx=6)

        self.chk_smart_indent = ctk.CTkCheckBox(
            c4,
            text="Smart Auto-Indent Compensation (Prevents HTML/CSS staircase drift in auto-indenting editors)",
            font=ctk.CTkFont(size=11),
            text_color="#f8fafc"
        )
        if typing_cfg.get("smart_indent", True):
            self.chk_smart_indent.select()
        else:
            self.chk_smart_indent.deselect()
        self.chk_smart_indent.pack(anchor="w", padx=12, pady=(2, 10))

    def _on_slider_speed_change(self, val):
        self.ent_speed.delete(0, "end")
        self.ent_speed.insert(0, f"{float(val):.1f}")

    def _on_entry_speed_change(self, _event=None):
        try:
            val = float(self.ent_speed.get().strip())
            if 0.5 <= val <= 10.0:
                self.slider_speed.set(val)
        except ValueError:
            pass

    def _set_speed_value(self, val: float):
        self.slider_speed.set(val)
        self.ent_speed.delete(0, "end")
        self.ent_speed.insert(0, f"{val:.1f}")

    def _set_countdown_value(self, val: int):
        if hasattr(self, "ent_countdown"):
            self.ent_countdown.delete(0, "end")
            self.ent_countdown.insert(0, str(val))

    def _get_mistake_chance(self) -> float:
        """Derive typo probability from selected frequency option."""
        if not hasattr(self, "opt_mistake_freq"):
            return 0.02
        freq_map = {
            "Low (~1%)": 0.01,
            "Normal (~2%)": 0.02,
            "Frequent (~4%)": 0.04,
            "High (~6%)": 0.06,
        }
        return freq_map.get(self.opt_mistake_freq.get(), 0.02)

    def _get_mistake_mode(self) -> str:
        """Derive mistake simulation mode ('both', 'words', 'chars')."""
        if not hasattr(self, "opt_mistake_mode"):
            return "both"
        val = self.opt_mistake_mode.get().lower()
        if "word" in val:
            return "words"
        elif "char" in val:
            return "chars"
        return "both"

    # -------------------------------------------------------------------------
    # TAB 2: REST BREAKS
    # -------------------------------------------------------------------------
    def _build_rest_tab(self, tab):
        rp_cfg = self.config_data.get("random_pause", {})

        c1 = ctk.CTkFrame(tab, fg_color="#1C2029", corner_radius=10, border_width=1, border_color="#343B49")
        c1.pack(fill="x", padx=10, pady=6)

        self.chk_rest_enabled = ctk.CTkCheckBox(
            c1,
            text="Enable Human Rest Breaks (Auto-pauses keyboard & mouse, then auto-resumes)",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#f8fafc"
        )
        self.chk_rest_enabled.select() if rp_cfg.get("enabled", True) else self.chk_rest_enabled.deselect()
        self.chk_rest_enabled.pack(anchor="w", padx=12, pady=10)

        # Work Session Interval settings (Minutes)
        c2 = ctk.CTkFrame(tab, fg_color="#1C2029", corner_radius=10, border_width=1, border_color="#343B49")
        c2.pack(fill="x", padx=10, pady=6)

        ctk.CTkLabel(
            c2,
            text="Work Duration Before Break (Minutes)",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#E8ECF4"
        ).pack(anchor="w", padx=12, pady=(10, 2))

        ctk.CTkLabel(
            c2,
            text="DeskPilot works continuously for a random time in this minute range before taking a break (e.g. 20–25 min).",
            font=ctk.CTkFont(size=11),
            text_color="#94a3b8"
        ).pack(anchor="w", padx=12, pady=(0, 6))

        i_row = ctk.CTkFrame(c2, fg_color="transparent")
        i_row.pack(fill="x", padx=12, pady=(2, 6))

        ctk.CTkLabel(i_row, text="From (min):", font=ctk.CTkFont(size=11), text_color="#cbd5e1").pack(side="left")
        self.ent_work_min_m = ctk.CTkEntry(i_row, width=54)
        self.ent_work_min_m.insert(0, str(int(rp_cfg.get("work_min_minutes", 20.0))))
        self.ent_work_min_m.pack(side="left", padx=(4, 16))

        ctk.CTkLabel(i_row, text="To (min):", font=ctk.CTkFont(size=11), text_color="#cbd5e1").pack(side="left")
        self.ent_work_max_m = ctk.CTkEntry(i_row, width=54)
        self.ent_work_max_m.insert(0, str(int(rp_cfg.get("work_max_minutes", 25.0))))
        self.ent_work_max_m.pack(side="left", padx=(4, 10))

        # Backward compatibility invisible widgets
        self.ent_rp_min_lines = ctk.CTkEntry(i_row, width=1)
        self.ent_rp_min_lines.insert(0, str(rp_cfg.get("min_interval_lines", 15)))
        self.ent_rp_max_lines = ctk.CTkEntry(i_row, width=1)
        self.ent_rp_max_lines.insert(0, str(rp_cfg.get("max_interval_lines", 30)))

        w_pills = ctk.CTkFrame(c2, fg_color="transparent")
        w_pills.pack(fill="x", padx=12, pady=(0, 10))
        ctk.CTkLabel(w_pills, text="Presets:", font=ctk.CTkFont(size=10), text_color="#64748b").pack(side="left", padx=(0, 6))
        for label, mn, mx in [("20–25 min (Standard)", 20, 25), ("15–20 min", 15, 20), ("25–30 min", 25, 30), ("1–2 min (Quick Test)", 1, 2)]:
            btn = ctk.CTkButton(
                w_pills,
                text=label,
                height=22,
                font=ctk.CTkFont(size=10),
                fg_color="#272D39",
                hover_color="#323947",
                border_width=1,
                border_color="#343B49",
                command=lambda mn=mn, mx=mx: self._set_work_interval(mn, mx)
            )
            btn.pack(side="left", padx=2)

        # Duration settings (Minutes)
        c3 = ctk.CTkFrame(tab, fg_color="#1C2029", corner_radius=10, border_width=1, border_color="#343B49")
        c3.pack(fill="x", padx=10, pady=6)

        ctk.CTkLabel(
            c3,
            text="Break Duration (Minutes)",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#E8ECF4"
        ).pack(anchor="w", padx=12, pady=(10, 2))

        ctk.CTkLabel(
            c3,
            text="How long the break lasts. Auto-resumes after countdown finishes, or press Resume (F7) anytime to skip.",
            font=ctk.CTkFont(size=11),
            text_color="#94a3b8"
        ).pack(anchor="w", padx=12, pady=(0, 6))

        d_row = ctk.CTkFrame(c3, fg_color="transparent")
        d_row.pack(fill="x", padx=12, pady=(2, 6))

        ctk.CTkLabel(d_row, text="From (min):", font=ctk.CTkFont(size=11), text_color="#cbd5e1").pack(side="left")
        self.ent_break_min_m = ctk.CTkEntry(d_row, width=54)
        self.ent_break_min_m.insert(0, str(int(rp_cfg.get("break_min_minutes", 3.0))))
        self.ent_break_min_m.pack(side="left", padx=(4, 16))

        ctk.CTkLabel(d_row, text="To (min):", font=ctk.CTkFont(size=11), text_color="#cbd5e1").pack(side="left")
        self.ent_break_max_m = ctk.CTkEntry(d_row, width=54)
        self.ent_break_max_m.insert(0, str(int(rp_cfg.get("break_max_minutes", 5.0))))
        self.ent_break_max_m.pack(side="left", padx=(4, 10))

        # Backward compatibility invisible widgets
        self.ent_rp_min_secs = ctk.CTkEntry(d_row, width=1)
        self.ent_rp_min_secs.insert(0, str(rp_cfg.get("min_duration_seconds", 180)))
        self.ent_rp_max_secs = ctk.CTkEntry(d_row, width=1)
        self.ent_rp_max_secs.insert(0, str(rp_cfg.get("max_duration_seconds", 360)))

        # Helpful quick duration buttons
        d_pills = ctk.CTkFrame(c3, fg_color="transparent")
        d_pills.pack(fill="x", padx=12, pady=(0, 10))
        ctk.CTkLabel(d_pills, text="Presets:", font=ctk.CTkFont(size=10), text_color="#64748b").pack(side="left", padx=(0, 6))
        for label, mn, mx in [("3–5 min (Standard)", 3, 5), ("1–2 min", 1, 2), ("5–10 min", 5, 10), ("0.2–0.5 min (Test)", 0.2, 0.5)]:
            btn = ctk.CTkButton(
                d_pills,
                text=label,
                height=22,
                font=ctk.CTkFont(size=10),
                fg_color="#272D39",
                hover_color="#323947",
                border_width=1,
                border_color="#343B49",
                command=lambda mn=mn, mx=mx: self._set_break_duration(mn, mx)
            )
            btn.pack(side="left", padx=2)

    def _set_work_interval(self, mn: float, mx: float):
        self.ent_work_min_m.delete(0, "end")
        self.ent_work_min_m.insert(0, f"{mn:g}")
        self.ent_work_max_m.delete(0, "end")
        self.ent_work_max_m.insert(0, f"{mx:g}")

    def _set_break_duration(self, mn: float, mx: float):
        self.ent_break_min_m.delete(0, "end")
        self.ent_break_min_m.insert(0, f"{mn:g}")
        self.ent_break_max_m.delete(0, "end")
        self.ent_break_max_m.insert(0, f"{mx:g}")
        self.ent_rp_min_secs.delete(0, "end")
        self.ent_rp_min_secs.insert(0, str(int(mn * 60)))
        self.ent_rp_max_secs.delete(0, "end")
        self.ent_rp_max_secs.insert(0, str(int(mx * 60)))

    # -------------------------------------------------------------------------
    # TAB 3: MOUSE MOVEMENT
    # -------------------------------------------------------------------------
    def _build_mouse_tab(self, tab):
        mouse_cfg = self.config_data.get("mouse", {})
        line_cfg = mouse_cfg.get("line_interaction", {})

        c1 = ctk.CTkFrame(tab, fg_color="#1C2029", corner_radius=10, border_width=1, border_color="#343B49")
        c1.pack(fill="x", padx=10, pady=6)

        self.chk_mouse_enabled = ctk.CTkCheckBox(
            c1,
            text="Enable Natural Mouse Movement Between Lines (Move only, non-destructive)",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#f8fafc"
        )
        self.chk_mouse_enabled.select() if line_cfg.get("enabled", True) else self.chk_mouse_enabled.deselect()
        self.chk_mouse_enabled.pack(anchor="w", padx=12, pady=10)

        c2 = ctk.CTkFrame(tab, fg_color="#1C2029", corner_radius=10, border_width=1, border_color="#343B49")
        c2.pack(fill="x", padx=10, pady=6)

        ctk.CTkLabel(c2, text="Movement Cadence & Kinematics", font=ctk.CTkFont(size=12, weight="bold"), text_color="#E8ECF4").pack(anchor="w", padx=12, pady=(10, 2))

        m_row1 = ctk.CTkFrame(c2, fg_color="transparent")
        m_row1.pack(fill="x", padx=12, pady=(4, 6))

        ctk.CTkLabel(m_row1, text="Trigger every:", font=ctk.CTkFont(size=11), text_color="#cbd5e1").pack(side="left")
        self.ent_mouse_min_lines = ctk.CTkEntry(m_row1, width=44)
        self.ent_mouse_min_lines.insert(0, str(line_cfg.get("min_lines", 4)))
        self.ent_mouse_min_lines.pack(side="left", padx=(4, 6))

        ctk.CTkLabel(m_row1, text="to", font=ctk.CTkFont(size=11), text_color="#94a3b8").pack(side="left")
        self.ent_mouse_max_lines = ctk.CTkEntry(m_row1, width=44)
        self.ent_mouse_max_lines.insert(0, str(line_cfg.get("max_lines", 7)))
        self.ent_mouse_max_lines.pack(side="left", padx=(6, 16))
        ctk.CTkLabel(m_row1, text="continuous enters", font=ctk.CTkFont(size=11), text_color="#94a3b8").pack(side="left")

        m_row2 = ctk.CTkFrame(c2, fg_color="transparent")
        m_row2.pack(fill="x", padx=12, pady=(4, 10))

        ctk.CTkLabel(m_row2, text="Kinematic Profile:", font=ctk.CTkFont(size=11), text_color="#cbd5e1").pack(side="left")
        self.opt_mouse_profile = ctk.CTkOptionMenu(
            m_row2,
            values=["Curved (Human Bezier & Micro-Jitter)", "Smooth (Eased Direct)", "Direct"],
            width=240,
            height=26,
            fg_color="#272D39",
            button_color="#323947",
            button_hover_color="#343B49",
            text_color="#E8ECF4"
        )
        prof_val = mouse_cfg.get("movement_profile", "curved").lower()
        if "smooth" in prof_val:
            self.opt_mouse_profile.set("Smooth (Eased Direct)")
        elif "direct" in prof_val:
            self.opt_mouse_profile.set("Direct")
        else:
            self.opt_mouse_profile.set("Curved (Human Bezier & Micro-Jitter)")
        self.opt_mouse_profile.pack(side="left", padx=(6, 10))

        # Target Coordinates Card
        c3 = ctk.CTkFrame(tab, fg_color="#1C2029", corner_radius=10, border_width=1, border_color="#343B49")
        c3.pack(fill="x", padx=10, pady=6)

        ctk.CTkLabel(c3, text="Safe Target Coordinates", font=ctk.CTkFont(size=12, weight="bold"), text_color="#E8ECF4").pack(anchor="w", padx=12, pady=(10, 2))
        ctk.CTkLabel(c3, text="Safe screen location where the cursor will naturally move during breaks.", font=ctk.CTkFont(size=11), text_color="#94a3b8").pack(anchor="w", padx=12, pady=(0, 6))

        coord_row = ctk.CTkFrame(c3, fg_color="transparent")
        coord_row.pack(fill="x", padx=12, pady=(2, 10))

        ctk.CTkLabel(coord_row, text="Target X:", font=ctk.CTkFont(size=11), text_color="#cbd5e1").pack(side="left")
        self.ent_mouse_x = ctk.CTkEntry(coord_row, width=60)
        self.ent_mouse_x.insert(0, str(line_cfg.get("target_x", 600)))
        self.ent_mouse_x.pack(side="left", padx=(4, 14))

        ctk.CTkLabel(coord_row, text="Target Y:", font=ctk.CTkFont(size=11), text_color="#cbd5e1").pack(side="left")
        self.ent_mouse_y = ctk.CTkEntry(coord_row, width=60)
        self.ent_mouse_y.insert(0, str(line_cfg.get("target_y", 450)))
        self.ent_mouse_y.pack(side="left", padx=(4, 16))

        self.btn_pick_pos = ctk.CTkButton(
            coord_row,
            text="Pick Position (2s)",
            height=26,
            fg_color="#272D39",
            hover_color="#323947",
            text_color="#4F8CFF",
            border_width=1,
            border_color="#343B49",
            corner_radius=6,
            command=self._handle_pick_mouse_pos
        )
        self.btn_pick_pos.pack(side="left")

        # Action button to test natural human mouse movement live
        test_frame = ctk.CTkFrame(tab, fg_color="#1C2029", corner_radius=10, border_width=1, border_color="#343B49")
        test_frame.pack(fill="x", padx=10, pady=6)

        ctk.CTkLabel(
            test_frame,
            text="Interactive Behavior Verification",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#E8ECF4"
        ).pack(anchor="w", padx=12, pady=(10, 2))

        ctk.CTkLabel(
            test_frame,
            text="Test natural human-like mouse kinematics (smooth Bézier path, natural variation, micro-jitter) live right now.",
            font=ctk.CTkFont(size=11),
            text_color="#94a3b8"
        ).pack(anchor="w", padx=12, pady=(0, 6))

        t_row = ctk.CTkFrame(test_frame, fg_color="transparent")
        t_row.pack(fill="x", padx=12, pady=(2, 10))

        self.btn_test_mouse = ctk.CTkButton(
            t_row,
            text=" Test Natural Mouse Movement",
            image=get_icon("play", "#4F8CFF", 13, master=self),
            compound="left",
            font=ctk.CTkFont(size=11, weight="bold"),
            fg_color="#272D39",
            hover_color="#323947",
            text_color="#4F8CFF",
            border_width=1,
            border_color="#4F8CFF",
            cursor="hand2",
            height=28,
            command=self._handle_test_mouse_move
        )
        self.btn_test_mouse.pack(side="left")

    def _handle_test_mouse_move(self):
        """Test the natural human-like mouse movement live."""
        self._safe_update_test_mouse_btn(text=" Moving mouse naturally...", state="disabled", fg_color="#4F8CFF")
        def worker():
            try:
                from automation.mouse_controller import mouse_ctrl
                mouse_ctrl.natural_line_mouse_move()
            except Exception:
                pass

            if getattr(self, "_is_destroyed", False):
                return

            self._safe_after(0, lambda: self._safe_update_test_mouse_btn(
                text=" Natural Move Complete!", image=get_icon("checkpoint_ok", "#FFFFFF", 13, master=self), state="normal", fg_color="#059669"
            ))
            self._safe_after(2000, lambda: self._safe_update_test_mouse_btn(
                text=" Test Natural Mouse Movement", image=get_icon("play", "#4F8CFF", 13, master=self), fg_color="#272D39"
            ))
        threading.Thread(target=worker, daemon=True).start()

    def _handle_pick_mouse_pos(self):
        """Countdown and capture user's mouse position."""
        self._safe_update_pick_btn(text="Move mouse now... 2", state="disabled")

        def worker():
            time.sleep(1.0)
            self._safe_after(0, lambda: self._safe_update_pick_btn(text="Capturing... 1"))
            time.sleep(1.0)
            if getattr(self, "_is_destroyed", False):
                return
            try:
                x, y = pyautogui.position()
            except Exception:
                x, y = 600, 450
            self._safe_after(0, lambda: self._apply_picked_pos(x, y))

        threading.Thread(target=worker, daemon=True).start()

    def _apply_picked_pos(self, x: int, y: int):
        if getattr(self, "_is_destroyed", False):
            return
        try:
            if not self.winfo_exists():
                return
            self.ent_mouse_x.delete(0, "end")
            self.ent_mouse_x.insert(0, str(x))
            self.ent_mouse_y.delete(0, "end")
            self.ent_mouse_y.insert(0, str(y))
            self._safe_update_pick_btn(text=f"📍 Captured ({x}, {y})", state="normal")
            self._safe_after(2500, lambda: self._safe_update_pick_btn(text="📍 Pick Position (2s delay)"))
        except Exception:
            pass

    # -------------------------------------------------------------------------
    # TAB 4: GENERAL & EDITOR
    # -------------------------------------------------------------------------
    def _build_general_tab(self, tab):
        safety_cfg = self.config_data.get("safety", {})
        editor_cfg = self.config_data.get("editor", {})

        c1 = ctk.CTkFrame(tab, fg_color="#1C2029", corner_radius=10, border_width=1, border_color="#343B49")
        c1.pack(fill="x", padx=10, pady=6)

        ctk.CTkLabel(c1, text="Automation Startup & Safety", font=ctk.CTkFont(size=12, weight="bold"), text_color="#E8ECF4").pack(anchor="w", padx=12, pady=(10, 2))

        cd_row = ctk.CTkFrame(c1, fg_color="transparent")
        cd_row.pack(fill="x", padx=12, pady=(4, 4))

        ctk.CTkLabel(cd_row, text="Startup Countdown:", font=ctk.CTkFont(size=11), text_color="#cbd5e1").pack(side="left")
        self.ent_countdown = ctk.CTkEntry(cd_row, width=60)
        cd_sec = int(safety_cfg.get("countdown_seconds", 3))
        self.ent_countdown.insert(0, str(cd_sec))
        self.ent_countdown.pack(side="left", padx=(8, 4))
        ctk.CTkLabel(cd_row, text="seconds (0 = instant start)", font=ctk.CTkFont(size=10), text_color="#64748b").pack(side="left", padx=(0, 10))

        # Preset pills for rapid 1-click startup timer selection
        cd_presets = ctk.CTkFrame(c1, fg_color="transparent")
        cd_presets.pack(fill="x", padx=12, pady=(0, 8))
        ctk.CTkLabel(cd_presets, text="Presets:", font=ctk.CTkFont(size=10), text_color="#64748b").pack(side="left", padx=(0, 6))
        for p_sec, p_label in [(0, "0s (Instant)"), (1, "1s"), (2, "2s"), (3, "3s"), (5, "5s"), (10, "10s")]:
            btn = ctk.CTkButton(
                cd_presets,
                text=p_label,
                width=52 if "Instant" not in p_label else 72,
                height=22,
                font=ctk.CTkFont(size=10),
                fg_color="#272D39",
                hover_color="#323947",
                border_width=1,
                border_color="#343B49",
                command=lambda val=p_sec: self._set_countdown_value(val)
            )
            btn.pack(side="left", padx=2)

        self.chk_failsafe = ctk.CTkCheckBox(
            c1,
            text="PyAutoGUI Fail-Safe (Move mouse to any screen corner to instantly abort)",
            font=ctk.CTkFont(size=11),
            text_color="#f8fafc"
        )
        self.chk_failsafe.select() if safety_cfg.get("failsafe", True) else self.chk_failsafe.deselect()
        self.chk_failsafe.pack(anchor="w", padx=12, pady=(4, 10))

        # Editor settings
        c2 = ctk.CTkFrame(tab, fg_color="#1C2029", corner_radius=10, border_width=1, border_color="#343B49")
        c2.pack(fill="x", padx=10, pady=6)

        ctk.CTkLabel(c2, text="Editor Formatting & Visual Behavior", font=ctk.CTkFont(size=12, weight="bold"), text_color="#E8ECF4").pack(anchor="w", padx=12, pady=(10, 2))

        ed_row = ctk.CTkFrame(c2, fg_color="transparent")
        ed_row.pack(fill="x", padx=12, pady=(4, 6))

        ctk.CTkLabel(ed_row, text="Tab Indentation Width:", font=ctk.CTkFont(size=11), text_color="#cbd5e1").pack(side="left")
        self.opt_indent = ctk.CTkOptionMenu(ed_row, values=["4 spaces", "2 spaces", "8 spaces"], width=110, height=26, fg_color="#272D39", button_color="#323947", button_hover_color="#343B49", text_color="#E8ECF4")
        curr_indent = int(editor_cfg.get("indent_width", 4))
        self.opt_indent.set(f"{curr_indent} spaces")
        self.opt_indent.pack(side="left", padx=(8, 10))

        fs_row = ctk.CTkFrame(c2, fg_color="transparent")
        fs_row.pack(fill="x", padx=12, pady=(2, 6))
        ctk.CTkLabel(fs_row, text="Editor Font Size:", font=ctk.CTkFont(size=11), text_color="#cbd5e1").pack(side="left")
        self.ent_font_size = ctk.CTkEntry(fs_row, width=54)
        self.ent_font_size.insert(0, str(max(10, min(32, int(editor_cfg.get("font_size", 15))))))
        self.ent_font_size.pack(side="left", padx=(8, 4))
        ctk.CTkLabel(fs_row, text="px (10 - 32)", font=ctk.CTkFont(size=10), text_color="#64748b").pack(side="left")

        self.chk_chime = ctk.CTkCheckBox(
            c2,
            text="Play audio alert chime on completion & rest pause",
            font=ctk.CTkFont(size=11),
            text_color="#f8fafc"
        )
        self.chk_chime.select() if safety_cfg.get("beep_on_countdown", True) else self.chk_chime.deselect()
        self.chk_chime.pack(anchor="w", padx=12, pady=(4, 6))

        self.chk_autoscroll = ctk.CTkCheckBox(
            c2,
            text="Auto-scroll editor to keep active typing line visible",
            font=ctk.CTkFont(size=11),
            text_color="#f8fafc"
        )
        self.chk_autoscroll.select()
        self.chk_autoscroll.pack(anchor="w", padx=12, pady=(2, 10))

    # -------------------------------------------------------------------------
    # FOOTER ACTIONS (SAVE & APPLY, RESET, CANCEL)
    # -------------------------------------------------------------------------
    def _create_footer_actions(self):
        ftr = ctk.CTkFrame(self, fg_color="#1C2029", height=52, corner_radius=0, border_width=1, border_color="#343B49")
        ftr.pack(fill="x", side="bottom")
        ftr.pack_propagate(False)

        btn_save = ctk.CTkButton(
            ftr,
            text=" Save & Apply",
            image=get_icon("save_file", "#FFFFFF", 14, master=self),
            compound="left",
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color="#4F8CFF",
            hover_color="#3B7BE8",
            text_color="#FFFFFF",
            width=130,
            corner_radius=8,
            command=self._handle_save
        )
        btn_save.pack(side="right", padx=(6, 16), pady=10)

        btn_cancel = ctk.CTkButton(
            ftr,
            text=" Cancel",
            image=get_icon("close", "#94a3b8", 12, master=self),
            compound="left",
            font=ctk.CTkFont(size=12),
            fg_color="#272D39",
            hover_color="#323947",
            text_color="#94a3b8",
            border_width=1,
            border_color="#343B49",
            width=84,
            corner_radius=8,
            command=self.destroy
        )
        btn_cancel.pack(side="right", padx=6, pady=10)

        btn_reset = ctk.CTkButton(
            ftr,
            text=" Defaults",
            image=get_icon("reset", "#A4ADBD", 13, master=self),
            compound="left",
            font=ctk.CTkFont(size=11),
            fg_color="#1C2029",
            hover_color="#272D39",
            text_color="#A4ADBD",
            border_width=1,
            border_color="#343B49",
            width=88,
            corner_radius=8,
            command=self._handle_reset_defaults
        )
        btn_reset.pack(side="left", padx=16, pady=10)

    def _handle_save(self):
        """Validate, persist to settings.json, and invoke callback."""
        try:
            speed_val = max(0.2, min(20.0, float(self.ent_speed.get().strip())))
        except ValueError:
            speed_val = 3.0

        is_diff = (self.mode_var.get() == "Difficulty-Based")

        try:
            punct_ms = max(0, int(self.ent_punct.get().strip()))
        except ValueError:
            punct_ms = 150

        try:
            newline_ms = max(0, int(self.ent_newline.get().strip()))
        except ValueError:
            newline_ms = 250

        try:
            work_min_m = max(0.1, float(self.ent_work_min_m.get().strip()))
            work_max_m = max(work_min_m, float(self.ent_work_max_m.get().strip()))
        except (ValueError, AttributeError):
            work_min_m, work_max_m = 20.0, 25.0

        try:
            break_min_m = max(0.1, float(self.ent_break_min_m.get().strip()))
            break_max_m = max(break_min_m, float(self.ent_break_max_m.get().strip()))
        except (ValueError, AttributeError):
            break_min_m, break_max_m = 3.0, 5.0

        try:
            rp_min_l = max(1, int(self.ent_rp_min_lines.get().strip()))
            rp_max_l = max(rp_min_l, int(self.ent_rp_max_lines.get().strip()))
        except ValueError:
            rp_min_l, rp_max_l = 15, 30

        # Ensure seconds are strictly derived from the configured break minutes (e.g. 3m = 180s, 5m = 300s)
        rp_min_s = int(round(break_min_m * 60))
        rp_max_s = max(rp_min_s, int(round(break_max_m * 60)))
        if hasattr(self, "ent_rp_min_secs"):
            try:
                self.ent_rp_min_secs.delete(0, "end")
                self.ent_rp_min_secs.insert(0, str(rp_min_s))
            except Exception:
                pass
        if hasattr(self, "ent_rp_max_secs"):
            try:
                self.ent_rp_max_secs.delete(0, "end")
                self.ent_rp_max_secs.insert(0, str(rp_max_s))
            except Exception:
                pass

        try:
            m_min_l = max(1, int(self.ent_mouse_min_lines.get().strip()))
            m_max_l = max(m_min_l, int(self.ent_mouse_max_lines.get().strip()))
        except ValueError:
            m_min_l, m_max_l = 4, 7

        try:
            mx = int(self.ent_mouse_x.get().strip())
            my = int(self.ent_mouse_y.get().strip())
        except ValueError:
            mx, my = 600, 450

        prof_choice = self.opt_mouse_profile.get().lower()
        if "smooth" in prof_choice:
            m_profile = "smooth"
        elif "direct" in prof_choice:
            m_profile = "direct"
        else:
            m_profile = "curved"

        try:
            if hasattr(self, "ent_countdown"):
                countdown_secs = max(0, int(self.ent_countdown.get().strip()))
            else:
                cd_map = {"3 seconds": 3, "5 seconds": 5, "2 seconds": 2, "1 second": 1, "No countdown": 0}
                countdown_secs = cd_map.get(getattr(self, "opt_countdown", None) and self.opt_countdown.get(), 3)
        except Exception:
            countdown_secs = 3
        indent_spaces = int(self.opt_indent.get().split()[0])
        try:
            font_size = max(10, min(32, int(self.ent_font_size.get().strip()))) if hasattr(self, "ent_font_size") else 15
        except ValueError:
            font_size = 15

        new_config = {
            "typing": {
                "speed_cps": speed_val,
                "timing_mode": "difficulty" if is_diff else "fixed",
                "use_numpad": False,
                "punct_delay": punct_ms / 1000.0,
                "newline_delay": newline_ms / 1000.0,
                "base_delay": 1.0 / speed_val,
                "smart_indent": bool(self.chk_smart_indent.get()) if hasattr(self, "chk_smart_indent") else True
            },
            "mistakes": {
                "enabled": bool(self.chk_mistakes.get()) if hasattr(self, "chk_mistakes") else True,
                "chance": self._get_mistake_chance() if hasattr(self, "_get_mistake_chance") else 0.02,
                "mode": self._get_mistake_mode() if hasattr(self, "_get_mistake_mode") else "both"
            },
            "random_pause": {
                "enabled": bool(self.chk_rest_enabled.get()),
                "work_min_minutes": work_min_m,
                "work_max_minutes": work_max_m,
                "break_min_minutes": break_min_m,
                "break_max_minutes": break_max_m,
                "min_interval_lines": rp_min_l,
                "max_interval_lines": rp_max_l,
                "min_duration_seconds": rp_min_s,
                "max_duration_seconds": rp_max_s
            },
            "mouse": {
                "movement_profile": m_profile,
                "line_interaction": {
                    "enabled": bool(self.chk_mouse_enabled.get()),
                    "min_lines": m_min_l,
                    "max_lines": m_max_l,
                    "target_x": mx,
                    "target_y": my,
                    "click_enabled": False
                }
            },
            "safety": {
                "failsafe": bool(self.chk_failsafe.get()),
                "countdown_seconds": countdown_secs,
                "beep_on_countdown": bool(self.chk_chime.get())
            },
            "editor": {
                "indent_width": indent_spaces,
                "font_size": font_size,
                "autoscroll": bool(self.chk_autoscroll.get())
            }
        }

        # Merge with existing configuration and persist
        merged = load_config()
        for k, v in new_config.items():
            if k in merged and isinstance(merged[k], dict):
                merged[k].update(v)
            else:
                merged[k] = v

        save_config(merged)
        logger.info("SETTINGS", "User saved updated configuration.")

        if self.on_save_callback:
            self.on_save_callback(merged)

        self.destroy()

    def _handle_reset_defaults(self):
        """Reset inputs to DEFAULT_CONFIG values."""
        self._set_speed_value(3.0)
        self.mode_var.set("Difficulty-Based")
        self.ent_punct.delete(0, "end")
        self.ent_punct.insert(0, "150")
        self.ent_newline.delete(0, "end")
        self.ent_newline.insert(0, "250")

        if hasattr(self, "chk_mistakes"):
            self.chk_mistakes.select()
        if hasattr(self, "opt_mistake_mode"):
            self.opt_mistake_mode.set("Mixed (Both Words & Typos)")
        if hasattr(self, "opt_mistake_freq"):
            self.opt_mistake_freq.set("Normal (~2%)")
        if hasattr(self, "chk_smart_indent"):
            self.chk_smart_indent.select()

        self.chk_rest_enabled.select()
        if hasattr(self, "ent_work_min_m"):
            self.ent_work_min_m.delete(0, "end")
            self.ent_work_min_m.insert(0, "20")
            self.ent_work_max_m.delete(0, "end")
            self.ent_work_max_m.insert(0, "25")
            self.ent_break_min_m.delete(0, "end")
            self.ent_break_min_m.insert(0, "3")
            self.ent_break_max_m.delete(0, "end")
            self.ent_break_max_m.insert(0, "5")
        self.ent_rp_min_lines.delete(0, "end")
        self.ent_rp_min_lines.insert(0, "15")
        self.ent_rp_max_lines.delete(0, "end")
        self.ent_rp_max_lines.insert(0, "30")
        self.ent_rp_min_secs.delete(0, "end")
        self.ent_rp_min_secs.insert(0, "180")
        self.ent_rp_max_secs.delete(0, "end")
        self.ent_rp_max_secs.insert(0, "300")

        self.chk_mouse_enabled.select()
        self.ent_mouse_min_lines.delete(0, "end")
        self.ent_mouse_min_lines.insert(0, "2")
        self.ent_mouse_max_lines.delete(0, "end")
        self.ent_mouse_max_lines.insert(0, "5")
        self.opt_mouse_profile.set("Curved (Human Bezier & Micro-Jitter)")
        self.ent_mouse_x.delete(0, "end")
        self.ent_mouse_x.insert(0, "600")
        self.ent_mouse_y.delete(0, "end")
        self.ent_mouse_y.insert(0, "450")

        self._set_countdown_value(3)
        if hasattr(self, "opt_countdown"):
            try:
                self.opt_countdown.set("3 seconds")
            except Exception:
                pass
        self.chk_failsafe.select()
        self.opt_indent.set("4 spaces")
        if hasattr(self, "ent_font_size"):
            self.ent_font_size.delete(0, "end")
            self.ent_font_size.insert(0, "15")
        self.chk_chime.select()
        self.chk_autoscroll.select()
