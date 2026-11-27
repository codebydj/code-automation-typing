"""
DeskPilot - Inline Settings & Automation Control Panel
Embedded right-side panel with segmented icon tabs, hero speed card,
cadence/delay/mistake controls, rest breaks, mouse movement, general
preferences, and bottom execution action dock.
"""

import copy
import time
import threading
import tkinter as tk
from typing import Dict, Any, Callable, Optional
import customtkinter as ctk
import pyautogui

from config import DEFAULT_CONFIG, load_config, save_config
from ui.icons import get_icon, get_hero_target_image
from utils.logger import logger


class InlineSettingsPanel(ctk.CTkFrame):
    """
    Embedded right-side panel displaying all automation controls & preferences
    directly inside the main DeskPilot workspace alongside the code editor.
    """

    TAB_DEFS = [
        ("automation", "Automation", "bolt"),
        ("rest", "Rest Breaks", "coffee"),
        ("mouse", "Mouse", "mouse"),
        ("general", "General", "activity"),
    ]

    def __init__(
        self,
        master,
        config_data: Optional[Dict[str, Any]] = None,
        on_config_changed: Optional[Callable[[Dict[str, Any]], None]] = None,
        on_start: Optional[Callable[[], None]] = None,
        on_pause: Optional[Callable[[], None]] = None,
        on_resume: Optional[Callable[[], None]] = None,
        on_stop: Optional[Callable[[], None]] = None,
        **kwargs
    ):
        super().__init__(
            master,
            fg_color="#0e0f1a",
            corner_radius=10,
            border_width=1,
            border_color="#1f2238",
            **kwargs
        )
        self._is_destroyed = False
        self._tk_root = self.winfo_toplevel()
        self._active_timer_ids = set()
        self._save_debounce_id = None
        self._loading_ui = True

        self.config_data = config_data if config_data is not None else load_config()
        self.on_config_changed = on_config_changed
        self._on_start = on_start
        self._on_pause = on_pause
        self._on_resume = on_resume
        self._on_stop = on_stop

        self._active_tab = "automation"
        self._tab_buttons: Dict[str, ctk.CTkButton] = {}
        self._tab_frames: Dict[str, ctk.CTkScrollableFrame] = {}
        self._speed_preset_btns: Dict[float, ctk.CTkButton] = {}

        # Grid: Row 0 = Segmented Tab Header, Row 1 = Scrollable Tab Body, Row 2 = Bottom Action Dock
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=0)
        self.grid_rowconfigure(1, weight=1)
        self.grid_rowconfigure(2, weight=0)

        self._build_segmented_tabs()
        self._build_tab_containers()
        self._build_action_dock()

        self.select_tab("automation")
        self._loading_ui = False

    def destroy(self):
        self._is_destroyed = True
        for tid in list(self._active_timer_ids):
            try:
                self.after_cancel(tid)
            except Exception:
                pass
        self._active_timer_ids.clear()
        if self._save_debounce_id:
            try:
                self.after_cancel(self._save_debounce_id)
            except Exception:
                pass
        super().destroy()

    def _safe_after(self, delay_ms: int, callback):
        if getattr(self, "_is_destroyed", False):
            return None
        timer_id = None

        def wrapper():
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
        if getattr(self, "_is_destroyed", False):
            return
        try:
            if hasattr(self, "btn_test_mouse") and self.btn_test_mouse.winfo_exists():
                self.btn_test_mouse.configure(**kwargs)
        except Exception:
            pass

    def _safe_update_pick_btn(self, **kwargs):
        if getattr(self, "_is_destroyed", False):
            return
        try:
            if hasattr(self, "btn_pick_pos") and self.btn_pick_pos.winfo_exists():
                self.btn_pick_pos.configure(**kwargs)
        except Exception:
            pass

    # =========================================================================
    # 1. SEGMENTED TAB SWITCHER
    # =========================================================================


    def _icon(self, name: str, color: str = "#c4c9e0", size: int = 14):
        return get_icon(name, color, size, master=self._tk_root)

    def _build_segmented_tabs(self):
        bar = ctk.CTkFrame(
            self,
            fg_color="#121424",
            corner_radius=10,
            border_width=1,
            border_color="#1f2238",
            height=42
        )
        bar.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 6))
        for i in range(len(self.TAB_DEFS)):
            bar.grid_columnconfigure(i, weight=1)

        for idx, (key, label, icon_name) in enumerate(self.TAB_DEFS):
            btn = ctk.CTkButton(
                bar,
                text=label,
                image=self._icon(icon_name, "#c4c9e0", 14),
                compound="left",
                font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
                height=30,
                corner_radius=8,
                fg_color="transparent",
                hover_color="#1e223a",
                text_color="#94a3b8",
                cursor="hand2",
                command=lambda k=key: self.select_tab(k)
            )
            btn.grid(row=0, column=idx, sticky="ew", padx=3, pady=4)
            self._tab_buttons[key] = btn

    def select_tab(self, tab_key: str):
        """Switch visible settings tab and highlight active segmented pill."""
        if tab_key not in self._tab_frames:
            return
        self._active_tab = tab_key
        for k, frame in self._tab_frames.items():
            if k == tab_key:
                frame.grid(row=1, column=0, sticky="nsew", padx=6, pady=2)
            else:
                frame.grid_forget()

        for k, _, icon_name in self.TAB_DEFS:
            btn = self._tab_buttons[k]
            if k == tab_key:
                btn.configure(
                    fg_color="#7c3aed",
                    hover_color="#6d28d9",
                    text_color="#ffffff",
                    image=self._icon(icon_name, "#ffffff", 14)
                )
            else:
                btn.configure(
                    fg_color="transparent",
                    hover_color="#1e223a",
                    text_color="#94a3b8",
                    image=self._icon(icon_name, "#94a3b8", 14)
                )

    def _build_tab_containers(self):
        for key, _, _ in self.TAB_DEFS:
            sf = ctk.CTkScrollableFrame(
                self,
                fg_color="transparent",
                scrollbar_button_color="#252840",
                scrollbar_button_hover_color="#4c1d95"
            )
            sf.grid_columnconfigure(0, weight=1)
            self._tab_frames[key] = sf

        self._build_automation_tab(self._tab_frames["automation"])
        self._build_rest_tab(self._tab_frames["rest"])
        self._build_mouse_tab(self._tab_frames["mouse"])
        self._build_general_tab(self._tab_frames["general"])

    def _make_card(self, parent, hero: bool = False) -> ctk.CTkFrame:
        return ctk.CTkFrame(
            parent,
            fg_color="#15162c" if hero else "#111321",
            corner_radius=12,
            border_width=1,
            border_color="#3b2d70" if hero else "#1f2238"
        )

    def _make_card_title(self, parent, title: str, icon_name: str, icon_color: str = "#a78bfa"):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=12, pady=(10, 4))
        ctk.CTkLabel(
            row,
            text="",
            image=self._icon(icon_name, icon_color, 15)
        ).pack(side="left", padx=(0, 6))
        ctk.CTkLabel(
            row,
            text=title,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color="#f1f5f9"
        ).pack(side="left")
        return row

    # =========================================================================
    # TAB 1: AUTOMATION (Typing Speed, Cadence, Fine Delays, Human Mistakes)
    # =========================================================================

    def _build_automation_tab(self, tab):
        typing_cfg = self.config_data.get("typing", {})
        current_speed = float(typing_cfg.get("speed_cps", 3.0))

        # --- HERO CARD: TYPING SPEED ---
        c1 = self._make_card(tab, hero=True)
        c1.pack(fill="x", padx=6, pady=(4, 6))

        top_row = ctk.CTkFrame(c1, fg_color="transparent")
        top_row.pack(fill="x", padx=12, pady=(12, 8))

        ctk.CTkLabel(
            top_row,
            text="",
            image=get_hero_target_image(44, master=self._tk_root)
        ).pack(side="left", padx=(0, 10))

        title_col = ctk.CTkFrame(top_row, fg_color="transparent")
        title_col.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(
            title_col,
            text="Typing Speed",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            text_color="#f8fafc"
        ).pack(anchor="w")
        ctk.CTkLabel(
            title_col,
            text="Set exact or custom typing rate",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color="#94a3b8"
        ).pack(anchor="w")

        self.lbl_cps_badge = ctk.CTkLabel(
            top_row,
            text=f" {current_speed:.1f} CPS",
            image=self._icon("bolt", "#e9d5ff", 12),
            compound="left",
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            fg_color="#3b2678",
            text_color="#f3e8ff",
            corner_radius=8,
            padx=10,
            pady=4
        )
        self.lbl_cps_badge.pack(side="right", padx=(6, 0))

        # Slider + Numeric Entry row
        speed_row = ctk.CTkFrame(c1, fg_color="transparent")
        speed_row.pack(fill="x", padx=12, pady=(2, 8))

        self.slider_speed = ctk.CTkSlider(
            speed_row,
            from_=0.5,
            to=10.0,
            number_of_steps=95,
            progress_color="#7c3aed",
            button_color="#a78bfa",
            button_hover_color="#c4b5fd",
            fg_color="#232542",
            command=self._on_slider_speed_change
        )
        self.slider_speed.set(min(10.0, max(0.5, current_speed)))
        self.slider_speed.pack(side="left", fill="x", expand=True, padx=(0, 10))

        self.ent_speed = ctk.CTkEntry(
            speed_row,
            width=58,
            height=28,
            fg_color="#0b0c16",
            border_color="#2e3152",
            text_color="#f8fafc",
            justify="center",
            font=ctk.CTkFont(family="Consolas", size=12, weight="bold")
        )
        self.ent_speed.insert(0, f"{current_speed:.1f}")
        self.ent_speed.pack(side="left")
        self.ent_speed.bind("<KeyRelease>", self._on_entry_speed_change)

        ctk.CTkLabel(
            speed_row,
            text="CPS",
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            text_color="#94a3b8"
        ).pack(side="left", padx=(6, 0))

        # Preset pills row
        presets_row = ctk.CTkFrame(c1, fg_color="transparent")
        presets_row.pack(fill="x", padx=12, pady=(0, 12))
        ctk.CTkLabel(
            presets_row,
            text="Preset:",
            font=ctk.CTkFont(size=10),
            text_color="#64748b"
        ).pack(side="left", padx=(0, 4))

        for p in [1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 5.0]:
            btn = ctk.CTkButton(
                presets_row,
                text=f"{p:g} CPS",
                width=46,
                height=24,
                corner_radius=6,
                font=ctk.CTkFont(size=10, weight="bold"),
                fg_color="#1b1d33",
                hover_color="#2a2d4d",
                border_width=1,
                border_color="#2a2e4d",
                text_color="#cbd5e1",
                cursor="hand2",
                command=lambda val=p: self._set_speed_value(val)
            )
            btn.pack(side="left", padx=2)
            self._speed_preset_btns[p] = btn
        self._highlight_speed_preset(current_speed)

        # --- CARD 2: TIMING CADENCE MODE ---
        c2 = self._make_card(tab)
        c2.pack(fill="x", padx=6, pady=6)
        self._make_card_title(c2, "Timing Cadence Mode", "clock", "#a78bfa")

        self.mode_var = tk.StringVar(
            value="Difficulty-Based" if typing_cfg.get("timing_mode", "difficulty") == "difficulty" else "Fixed CPS"
        )

        rb1 = ctk.CTkRadioButton(
            c2,
            text="Dynamic Character Difficulty (Natural human pacing & symbol effort)",
            variable=self.mode_var,
            value="Difficulty-Based",
            font=ctk.CTkFont(size=11),
            text_color="#e2e8f0",
            fg_color="#7c3aed",
            hover_color="#8b5cf6",
            border_color="#475569",
            command=self._on_any_setting_changed
        )
        rb1.pack(anchor="w", padx=14, pady=(4, 4))

        rb2 = ctk.CTkRadioButton(
            c2,
            text="Fixed CPS (Metronomic steady pace, exact delay = 1 / CPS)",
            variable=self.mode_var,
            value="Fixed CPS",
            font=ctk.CTkFont(size=11),
            text_color="#cbd5e1",
            fg_color="#7c3aed",
            hover_color="#8b5cf6",
            border_color="#475569",
            command=self._on_any_setting_changed
        )
        rb2.pack(anchor="w", padx=14, pady=(2, 12))

        # --- CARD 3: FINE DELAYS ---
        c3 = self._make_card(tab)
        c3.pack(fill="x", padx=6, pady=6)
        self._make_card_title(c3, "Fine Delays (Punctuation & Newline Pauses)", "timer", "#a78bfa")

        delays_row = ctk.CTkFrame(c3, fg_color="transparent")
        delays_row.pack(fill="x", padx=12, pady=(4, 12))

        ctk.CTkLabel(delays_row, text="Punctuation Pause:", font=ctk.CTkFont(size=11), text_color="#cbd5e1").pack(side="left")
        self.ent_punct = ctk.CTkEntry(
            delays_row,
            width=52,
            height=26,
            fg_color="#0b0c16",
            border_color="#2e3152",
            text_color="#f8fafc",
            justify="center"
        )
        self.ent_punct.insert(0, str(int(float(typing_cfg.get("punct_delay", 0.150)) * 1000)))
        self.ent_punct.pack(side="left", padx=(6, 4))
        self.ent_punct.bind("<KeyRelease>", lambda _e: self._on_any_setting_changed(debounced=True))
        ctk.CTkLabel(delays_row, text="ms", font=ctk.CTkFont(size=10), text_color="#64748b").pack(side="left", padx=(0, 14))

        ctk.CTkLabel(delays_row, text="Newline Pause:", font=ctk.CTkFont(size=11), text_color="#cbd5e1").pack(side="left")
        self.ent_newline = ctk.CTkEntry(
            delays_row,
            width=52,
            height=26,
            fg_color="#0b0c16",
            border_color="#2e3152",
            text_color="#f8fafc",
            justify="center"
        )
        self.ent_newline.insert(0, str(int(float(typing_cfg.get("newline_delay", 0.250)) * 1000)))
        self.ent_newline.pack(side="left", padx=(6, 4))
        self.ent_newline.bind("<KeyRelease>", lambda _e: self._on_any_setting_changed(debounced=True))
        ctk.CTkLabel(delays_row, text="ms", font=ctk.CTkFont(size=10), text_color="#64748b").pack(side="left")

        # --- CARD 4: HUMAN MISTAKES & ALIGNMENT ---
        c4 = self._make_card(tab)
        c4.pack(fill="x", padx=6, pady=6)
        self._make_card_title(c4, "Human Mistakes Simulation & Alignment Control", "human", "#a78bfa")

        mistakes_cfg = self.config_data.get("mistakes", {})
        self.chk_mistakes = ctk.CTkCheckBox(
            c4,
            text="Simulate realistic human typos (mistypes, pauses, backspaces)",
            font=ctk.CTkFont(size=11),
            text_color="#f1f5f9",
            fg_color="#7c3aed",
            hover_color="#8b5cf6",
            border_color="#334155",
            checkbox_width=18,
            checkbox_height=18,
            command=self._on_any_setting_changed
        )
        self.chk_mistakes.select() if mistakes_cfg.get("enabled", True) else self.chk_mistakes.deselect()
        self.chk_mistakes.pack(anchor="w", padx=12, pady=(4, 6))

        mistake_row = ctk.CTkFrame(c4, fg_color="transparent")
        mistake_row.pack(fill="x", padx=14, pady=(0, 6))

        ctk.CTkLabel(mistake_row, text="Mode:", font=ctk.CTkFont(size=11), text_color="#94a3b8").pack(side="left")
        curr_mode = mistakes_cfg.get("mode", "both").lower()
        mode_default = "Mixed (Both)"
        if "word" in curr_mode:
            mode_default = "Word Mistakes"
        elif "char" in curr_mode:
            mode_default = "Char Typos"

        self.opt_mistake_mode = ctk.CTkOptionMenu(
            mistake_row,
            values=["Mixed (Both)", "Word Mistakes", "Char Typos"],
            width=128,
            height=26,
            fg_color="#161825",
            button_color="#232642",
            button_hover_color="#31355b",
            text_color="#e2e8f0",
            font=ctk.CTkFont(size=11),
            command=lambda _v: self._on_any_setting_changed()
        )
        self.opt_mistake_mode.set(mode_default)
        self.opt_mistake_mode.pack(side="left", padx=(6, 10))

        ctk.CTkLabel(mistake_row, text="Freq:", font=ctk.CTkFont(size=11), text_color="#94a3b8").pack(side="left")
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
            width=116,
            height=26,
            fg_color="#161825",
            button_color="#232642",
            button_hover_color="#31355b",
            text_color="#e2e8f0",
            font=ctk.CTkFont(size=11),
            command=lambda _v: self._on_any_setting_changed()
        )
        self.opt_mistake_freq.set(freq_default)
        self.opt_mistake_freq.pack(side="left", padx=(6, 0))

        self.chk_smart_indent = ctk.CTkCheckBox(
            c4,
            text="Smart Auto-Indent Compensation (Prevents staircase drift)",
            font=ctk.CTkFont(size=11),
            text_color="#cbd5e1",
            fg_color="#7c3aed",
            hover_color="#8b5cf6",
            border_color="#334155",
            checkbox_width=18,
            checkbox_height=18,
            command=self._on_any_setting_changed
        )
        self.chk_smart_indent.select() if typing_cfg.get("smart_indent", False) else self.chk_smart_indent.deselect()
        self.chk_smart_indent.pack(anchor="w", padx=12, pady=(2, 12))

    # =========================================================================
    # TAB 2: REST BREAKS
    # =========================================================================

    def _build_rest_tab(self, tab):
        rp_cfg = self.config_data.get("random_pause", {})

        c1 = self._make_card(tab)
        c1.pack(fill="x", padx=6, pady=(4, 6))
        self._make_card_title(c1, "Human Rest Breaks", "coffee", "#34d399")

        self.chk_rest_enabled = ctk.CTkCheckBox(
            c1,
            text="Enable Human Rest Breaks (Auto-pauses & auto-resumes)",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#f8fafc",
            fg_color="#7c3aed",
            hover_color="#8b5cf6",
            border_color="#334155",
            command=self._on_any_setting_changed
        )
        self.chk_rest_enabled.select() if rp_cfg.get("enabled", True) else self.chk_rest_enabled.deselect()
        self.chk_rest_enabled.pack(anchor="w", padx=12, pady=(4, 12))

        c2 = self._make_card(tab)
        c2.pack(fill="x", padx=6, pady=6)
        self._make_card_title(c2, "Work Duration Before Break (Minutes)", "clock", "#a78bfa")

        ctk.CTkLabel(
            c2,
            text="Works for a random duration in this range before taking a break.",
            font=ctk.CTkFont(size=10),
            text_color="#94a3b8"
        ).pack(anchor="w", padx=12, pady=(0, 6))

        i_row = ctk.CTkFrame(c2, fg_color="transparent")
        i_row.pack(fill="x", padx=12, pady=(0, 8))

        ctk.CTkLabel(i_row, text="From (min):", font=ctk.CTkFont(size=11), text_color="#cbd5e1").pack(side="left")
        self.ent_work_min_m = ctk.CTkEntry(i_row, width=54, fg_color="#0b0c16", border_color="#2e3152", justify="center")
        self.ent_work_min_m.insert(0, f"{float(rp_cfg.get('work_min_minutes', 20.0)):g}")
        self.ent_work_min_m.pack(side="left", padx=(6, 14))
        self.ent_work_min_m.bind("<KeyRelease>", lambda _e: self._on_any_setting_changed(debounced=True))

        ctk.CTkLabel(i_row, text="To (min):", font=ctk.CTkFont(size=11), text_color="#cbd5e1").pack(side="left")
        self.ent_work_max_m = ctk.CTkEntry(i_row, width=54, fg_color="#0b0c16", border_color="#2e3152", justify="center")
        self.ent_work_max_m.insert(0, f"{float(rp_cfg.get('work_max_minutes', 25.0)):g}")
        self.ent_work_max_m.pack(side="left", padx=(6, 0))
        self.ent_work_max_m.bind("<KeyRelease>", lambda _e: self._on_any_setting_changed(debounced=True))

        w_pills = ctk.CTkFrame(c2, fg_color="transparent")
        w_pills.pack(fill="x", padx=12, pady=(0, 12))
        for label, mn, mx in [("20–25m", 20, 25), ("15–20m", 15, 20), ("25–30m", 25, 30), ("1–2m Test", 1, 2)]:
            ctk.CTkButton(
                w_pills,
                text=label,
                height=24,
                width=68,
                corner_radius=6,
                font=ctk.CTkFont(size=10),
                fg_color="#161825",
                hover_color="#1e2238",
                border_width=1,
                border_color="#252840",
                command=lambda a=mn, b=mx: self._set_work_interval(a, b)
            ).pack(side="left", padx=2)

        c3 = self._make_card(tab)
        c3.pack(fill="x", padx=6, pady=6)
        self._make_card_title(c3, "Break Duration (Minutes)", "timer", "#a78bfa")

        d_row = ctk.CTkFrame(c3, fg_color="transparent")
        d_row.pack(fill="x", padx=12, pady=(4, 8))

        ctk.CTkLabel(d_row, text="From (min):", font=ctk.CTkFont(size=11), text_color="#cbd5e1").pack(side="left")
        self.ent_break_min_m = ctk.CTkEntry(d_row, width=54, fg_color="#0b0c16", border_color="#2e3152", justify="center")
        self.ent_break_min_m.insert(0, f"{float(rp_cfg.get('break_min_minutes', 3.0)):g}")
        self.ent_break_min_m.pack(side="left", padx=(6, 14))
        self.ent_break_min_m.bind("<KeyRelease>", lambda _e: self._on_any_setting_changed(debounced=True))

        ctk.CTkLabel(d_row, text="To (min):", font=ctk.CTkFont(size=11), text_color="#cbd5e1").pack(side="left")
        self.ent_break_max_m = ctk.CTkEntry(d_row, width=54, fg_color="#0b0c16", border_color="#2e3152", justify="center")
        self.ent_break_max_m.insert(0, f"{float(rp_cfg.get('break_max_minutes', 5.0)):g}")
        self.ent_break_max_m.pack(side="left", padx=(6, 0))
        self.ent_break_max_m.bind("<KeyRelease>", lambda _e: self._on_any_setting_changed(debounced=True))

        d_pills = ctk.CTkFrame(c3, fg_color="transparent")
        d_pills.pack(fill="x", padx=12, pady=(0, 12))
        for label, mn, mx in [("3–5m", 3, 5), ("1–2m", 1, 2), ("5–10m", 5, 10), ("0.2–0.5m", 0.2, 0.5)]:
            ctk.CTkButton(
                d_pills,
                text=label,
                height=24,
                width=64,
                corner_radius=6,
                font=ctk.CTkFont(size=10),
                fg_color="#161825",
                hover_color="#1e2238",
                border_width=1,
                border_color="#252840",
                command=lambda a=mn, b=mx: self._set_break_duration(a, b)
            ).pack(side="left", padx=2)

    # =========================================================================
    # TAB 3: MOUSE MOVEMENT
    # =========================================================================

    def _build_mouse_tab(self, tab):
        mouse_cfg = self.config_data.get("mouse", {})
        line_cfg = mouse_cfg.get("line_interaction", {})

        c1 = self._make_card(tab)
        c1.pack(fill="x", padx=6, pady=(4, 6))
        self._make_card_title(c1, "Natural Mouse Movement", "mouse", "#a78bfa")

        self.chk_mouse_enabled = ctk.CTkCheckBox(
            c1,
            text="Move mouse naturally between lines (non-destructive)",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#f8fafc",
            fg_color="#7c3aed",
            hover_color="#8b5cf6",
            border_color="#334155",
            command=self._on_any_setting_changed
        )
        self.chk_mouse_enabled.select() if line_cfg.get("enabled", True) else self.chk_mouse_enabled.deselect()
        self.chk_mouse_enabled.pack(anchor="w", padx=12, pady=(4, 12))

        c2 = self._make_card(tab)
        c2.pack(fill="x", padx=6, pady=6)
        self._make_card_title(c2, "Movement Cadence & Kinematics", "activity", "#a78bfa")

        m_row1 = ctk.CTkFrame(c2, fg_color="transparent")
        m_row1.pack(fill="x", padx=12, pady=(2, 6))
        ctk.CTkLabel(m_row1, text="Every:", font=ctk.CTkFont(size=11), text_color="#cbd5e1").pack(side="left")
        self.ent_mouse_min_lines = ctk.CTkEntry(m_row1, width=42, fg_color="#0b0c16", border_color="#2e3152", justify="center")
        self.ent_mouse_min_lines.insert(0, str(line_cfg.get("min_lines", 2)))
        self.ent_mouse_min_lines.pack(side="left", padx=(6, 4))
        self.ent_mouse_min_lines.bind("<KeyRelease>", lambda _e: self._on_any_setting_changed(debounced=True))
        ctk.CTkLabel(m_row1, text="to", font=ctk.CTkFont(size=11), text_color="#94a3b8").pack(side="left")
        self.ent_mouse_max_lines = ctk.CTkEntry(m_row1, width=42, fg_color="#0b0c16", border_color="#2e3152", justify="center")
        self.ent_mouse_max_lines.insert(0, str(line_cfg.get("max_lines", 5)))
        self.ent_mouse_max_lines.pack(side="left", padx=(4, 6))
        self.ent_mouse_max_lines.bind("<KeyRelease>", lambda _e: self._on_any_setting_changed(debounced=True))
        ctk.CTkLabel(m_row1, text="lines", font=ctk.CTkFont(size=11), text_color="#94a3b8").pack(side="left")

        m_row2 = ctk.CTkFrame(c2, fg_color="transparent")
        m_row2.pack(fill="x", padx=12, pady=(2, 12))
        ctk.CTkLabel(m_row2, text="Profile:", font=ctk.CTkFont(size=11), text_color="#cbd5e1").pack(side="left")
        self.opt_mouse_profile = ctk.CTkOptionMenu(
            m_row2,
            values=["Curved (Human Bezier)", "Smooth (Eased)", "Direct"],
            width=195,
            height=26,
            fg_color="#161825",
            button_color="#232642",
            button_hover_color="#31355b",
            text_color="#e2e8f0",
            command=lambda _v: self._on_any_setting_changed()
        )
        prof_val = mouse_cfg.get("movement_profile", "curved").lower()
        if "smooth" in prof_val:
            self.opt_mouse_profile.set("Smooth (Eased)")
        elif "direct" in prof_val:
            self.opt_mouse_profile.set("Direct")
        else:
            self.opt_mouse_profile.set("Curved (Human Bezier)")
        self.opt_mouse_profile.pack(side="left", padx=8)

        c3 = self._make_card(tab)
        c3.pack(fill="x", padx=6, pady=6)
        self._make_card_title(c3, "Safe Target Coordinates & Test", "mouse", "#a78bfa")

        coord_row = ctk.CTkFrame(c3, fg_color="transparent")
        coord_row.pack(fill="x", padx=12, pady=(2, 8))
        ctk.CTkLabel(coord_row, text="X:", font=ctk.CTkFont(size=11), text_color="#cbd5e1").pack(side="left")
        self.ent_mouse_x = ctk.CTkEntry(coord_row, width=54, fg_color="#0b0c16", border_color="#2e3152", justify="center")
        self.ent_mouse_x.insert(0, str(line_cfg.get("target_x", 600)))
        self.ent_mouse_x.pack(side="left", padx=(4, 10))
        self.ent_mouse_x.bind("<KeyRelease>", lambda _e: self._on_any_setting_changed(debounced=True))

        ctk.CTkLabel(coord_row, text="Y:", font=ctk.CTkFont(size=11), text_color="#cbd5e1").pack(side="left")
        self.ent_mouse_y = ctk.CTkEntry(coord_row, width=54, fg_color="#0b0c16", border_color="#2e3152", justify="center")
        self.ent_mouse_y.insert(0, str(line_cfg.get("target_y", 450)))
        self.ent_mouse_y.pack(side="left", padx=(4, 10))
        self.ent_mouse_y.bind("<KeyRelease>", lambda _e: self._on_any_setting_changed(debounced=True))

        self.btn_pick_pos = ctk.CTkButton(
            coord_row,
            text="Pick Pos (2s)",
            height=26,
            width=96,
            fg_color="#161825",
            hover_color="#1e2238",
            text_color="#a78bfa",
            border_width=1,
            border_color="#252840",
            corner_radius=6,
            command=self._handle_pick_mouse_pos
        )
        self.btn_pick_pos.pack(side="left")

        self.btn_test_mouse = ctk.CTkButton(
            c3,
            text=" Test Natural Mouse Movement",
            image=self._icon("play", "#a78bfa", 12),
            compound="left",
            font=ctk.CTkFont(size=11, weight="bold"),
            fg_color="#161825",
            hover_color="#1e2238",
            text_color="#a78bfa",
            border_width=1,
            border_color="#7c3aed",
            corner_radius=8,
            height=30,
            cursor="hand2",
            command=self._handle_test_mouse_move
        )
        self.btn_test_mouse.pack(anchor="w", padx=12, pady=(2, 12))

    # =========================================================================
    # TAB 4: GENERAL & TARGET
    # =========================================================================

    def _build_general_tab(self, tab):
        safety_cfg = self.config_data.get("safety", {})
        editor_cfg = self.config_data.get("editor", {})

        c1 = self._make_card(tab)
        c1.pack(fill="x", padx=6, pady=(4, 6))
        self._make_card_title(c1, "Target Window & Startup Delay", "shield", "#a78bfa")

        tgt_row = ctk.CTkFrame(c1, fg_color="transparent")
        tgt_row.pack(fill="x", padx=12, pady=(2, 6))
        ctk.CTkLabel(tgt_row, text="Target App:", font=ctk.CTkFont(size=11), text_color="#cbd5e1").pack(side="left")
        self.opt_target = ctk.CTkOptionMenu(
            tgt_row,
            values=["VS Code", "Notepad", "Active Win"],
            width=145,
            height=26,
            fg_color="#161825",
            button_color="#232642",
            button_hover_color="#31355b",
            text_color="#e2e8f0",
            command=lambda _v: self._on_any_setting_changed()
        )
        self.opt_target.set(self.config_data.get("safety", {}).get("target_app", "VS Code"))
        self.opt_target.pack(side="left", padx=8)

        cd_row = ctk.CTkFrame(c1, fg_color="transparent")
        cd_row.pack(fill="x", padx=12, pady=(2, 6))
        ctk.CTkLabel(cd_row, text="Startup Delay:", font=ctk.CTkFont(size=11), text_color="#cbd5e1").pack(side="left")
        self.ent_countdown = ctk.CTkEntry(cd_row, width=54, fg_color="#0b0c16", border_color="#2e3152", justify="center")
        self.ent_countdown.insert(0, str(int(safety_cfg.get("countdown_seconds", 3))))
        self.ent_countdown.pack(side="left", padx=(6, 4))
        self.ent_countdown.bind("<KeyRelease>", lambda _e: self._on_any_setting_changed(debounced=True))
        ctk.CTkLabel(cd_row, text="sec (0 = instant)", font=ctk.CTkFont(size=10), text_color="#64748b").pack(side="left")

        cd_pills = ctk.CTkFrame(c1, fg_color="transparent")
        cd_pills.pack(fill="x", padx=12, pady=(0, 8))
        for p_sec, p_lbl in [(0, "0s"), (1, "1s"), (2, "2s"), (3, "3s"), (5, "5s"), (10, "10s")]:
            ctk.CTkButton(
                cd_pills,
                text=p_lbl,
                width=40,
                height=22,
                corner_radius=6,
                font=ctk.CTkFont(size=10),
                fg_color="#161825",
                hover_color="#1e2238",
                border_width=1,
                border_color="#252840",
                command=lambda v=p_sec: self._set_countdown_value(v)
            ).pack(side="left", padx=2)

        self.chk_failsafe = ctk.CTkCheckBox(
            c1,
            text="PyAutoGUI Fail-Safe (Move mouse to screen corner to abort)",
            font=ctk.CTkFont(size=11),
            text_color="#f1f5f9",
            fg_color="#7c3aed",
            hover_color="#8b5cf6",
            border_color="#334155",
            command=self._on_any_setting_changed
        )
        self.chk_failsafe.select() if safety_cfg.get("failsafe", True) else self.chk_failsafe.deselect()
        self.chk_failsafe.pack(anchor="w", padx=12, pady=(2, 12))

        c2 = self._make_card(tab)
        c2.pack(fill="x", padx=6, pady=6)
        self._make_card_title(c2, "Editor & Feedback", "settings", "#a78bfa")

        ed_row = ctk.CTkFrame(c2, fg_color="transparent")
        ed_row.pack(fill="x", padx=12, pady=(2, 6))
        ctk.CTkLabel(ed_row, text="Tab Indent Width:", font=ctk.CTkFont(size=11), text_color="#cbd5e1").pack(side="left")
        self.opt_indent = ctk.CTkOptionMenu(
            ed_row,
            values=["4 spaces", "2 spaces", "8 spaces"],
            width=108,
            height=26,
            fg_color="#161825",
            button_color="#232642",
            button_hover_color="#31355b",
            text_color="#e2e8f0",
            command=lambda _v: self._on_any_setting_changed()
        )
        self.opt_indent.set(f"{int(editor_cfg.get('indent_width', 4))} spaces")
        self.opt_indent.pack(side="left", padx=8)

        self.chk_chime = ctk.CTkCheckBox(
            c2,
            text="Play audio chime on completion & rest pause",
            font=ctk.CTkFont(size=11),
            text_color="#f1f5f9",
            fg_color="#7c3aed",
            hover_color="#8b5cf6",
            border_color="#334155",
            command=self._on_any_setting_changed
        )
        self.chk_chime.select() if safety_cfg.get("beep_on_countdown", True) else self.chk_chime.deselect()
        self.chk_chime.pack(anchor="w", padx=12, pady=(4, 6))

        self.chk_autoscroll = ctk.CTkCheckBox(
            c2,
            text="Auto-scroll editor to active typing line",
            font=ctk.CTkFont(size=11),
            text_color="#cbd5e1",
            fg_color="#7c3aed",
            hover_color="#8b5cf6",
            border_color="#334155",
            command=self._on_any_setting_changed
        )
        self.chk_autoscroll.select()
        self.chk_autoscroll.pack(anchor="w", padx=12, pady=(2, 10))

        ctk.CTkButton(
            c2,
            text=" Reset to Factory Defaults",
            image=self._icon("reset", "#94a3b8", 13),
            compound="left",
            height=28,
            corner_radius=8,
            fg_color="#161825",
            hover_color="#1e2238",
            text_color="#94a3b8",
            border_width=1,
            border_color="#252840",
            command=self._handle_reset_defaults
        ).pack(anchor="w", padx=12, pady=(2, 12))

    # =========================================================================
    # BOTTOM ACTION DOCK (Start Automation, Pause, Resume, Stop)
    # =========================================================================

    def _build_action_dock(self):
        dock = ctk.CTkFrame(
            self,
            fg_color="#0c0d16",
            corner_radius=10,
            border_width=1,
            border_color="#1f2238"
        )
        dock.grid(row=2, column=0, sticky="ew", padx=10, pady=(4, 10))
        dock.grid_columnconfigure(0, weight=2)
        dock.grid_columnconfigure(1, weight=1)
        dock.grid_columnconfigure(2, weight=1)
        dock.grid_columnconfigure(3, weight=1)

        self.btn_start = ctk.CTkButton(
            dock,
            text=" Start Automation",
            image=self._icon("play", "#ffffff", 14),
            compound="left",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            height=38,
            corner_radius=9,
            fg_color="#7c3aed",
            hover_color="#6d28d9",
            text_color="#ffffff",
            cursor="hand2",
            command=self._on_start
        )
        self.btn_start.grid(row=0, column=0, sticky="ew", padx=(6, 4), pady=6)

        self.btn_pause = ctk.CTkButton(
            dock,
            text=" Pause",
            image=self._icon("pause", "#e2e8f0", 12),
            compound="left",
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            height=38,
            width=72,
            corner_radius=9,
            fg_color="#181b2c",
            hover_color="#232740",
            text_color="#cbd5e1",
            border_width=1,
            border_color="#2a2e4a",
            state="disabled",
            cursor="hand2",
            command=self._on_pause
        )
        self.btn_pause.grid(row=0, column=1, sticky="ew", padx=3, pady=6)

        self.btn_resume = ctk.CTkButton(
            dock,
            text=" Resume",
            image=self._icon("resume", "#60a5fa", 12),
            compound="left",
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            height=38,
            width=76,
            corner_radius=9,
            fg_color="#121a2d",
            hover_color="#1a2642",
            text_color="#93c5fd",
            border_width=1,
            border_color="#1e3a5f",
            state="disabled",
            cursor="hand2",
            command=self._on_resume
        )
        self.btn_resume.grid(row=0, column=2, sticky="ew", padx=3, pady=6)

        self.btn_stop = ctk.CTkButton(
            dock,
            text=" Stop",
            image=self._icon("stop", "#f87171", 12),
            compound="left",
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            height=38,
            width=68,
            corner_radius=9,
            fg_color="#1c141d",
            hover_color="#2e1824",
            text_color="#fca5a5",
            border_width=1,
            border_color="#4c1d2b",
            state="disabled",
            cursor="hand2",
            command=self._on_stop
        )
        self.btn_stop.grid(row=0, column=3, sticky="ew", padx=(3, 6), pady=6)

    # =========================================================================
    # INTERACTION & LIVE SYNC HELPERS
    # =========================================================================

    def _highlight_speed_preset(self, speed_val: float):
        for p, btn in self._speed_preset_btns.items():
            if abs(p - speed_val) < 0.05:
                btn.configure(fg_color="#6d28d9", border_color="#a78bfa", text_color="#ffffff")
            else:
                btn.configure(fg_color="#1b1d33", border_color="#2a2e4d", text_color="#cbd5e1")

    def _on_slider_speed_change(self, val):
        s = float(val)
        self.ent_speed.delete(0, "end")
        self.ent_speed.insert(0, f"{s:.1f}")
        self.lbl_cps_badge.configure(text=f" {s:.1f} CPS")
        self._highlight_speed_preset(s)
        self._on_any_setting_changed(debounced=True)

    def _on_entry_speed_change(self, _event=None):
        try:
            val = float(self.ent_speed.get().strip())
            if 0.2 <= val <= 20.0:
                self.slider_speed.set(min(10.0, max(0.5, val)))
                self.lbl_cps_badge.configure(text=f" {val:.1f} CPS")
                self._highlight_speed_preset(val)
                self._on_any_setting_changed(debounced=True)
        except ValueError:
            pass

    def _set_speed_value(self, val: float):
        self.slider_speed.set(min(10.0, max(0.5, val)))
        self.ent_speed.delete(0, "end")
        self.ent_speed.insert(0, f"{val:.1f}")
        self.lbl_cps_badge.configure(text=f" {val:.1f} CPS")
        self._highlight_speed_preset(val)
        self._on_any_setting_changed()

    def _set_work_interval(self, mn: float, mx: float):
        self.ent_work_min_m.delete(0, "end")
        self.ent_work_min_m.insert(0, f"{mn:g}")
        self.ent_work_max_m.delete(0, "end")
        self.ent_work_max_m.insert(0, f"{mx:g}")
        self._on_any_setting_changed()

    def _set_break_duration(self, mn: float, mx: float):
        self.ent_break_min_m.delete(0, "end")
        self.ent_break_min_m.insert(0, f"{mn:g}")
        self.ent_break_max_m.delete(0, "end")
        self.ent_break_max_m.insert(0, f"{mx:g}")
        self._on_any_setting_changed()

    def _set_countdown_value(self, val: int):
        self.ent_countdown.delete(0, "end")
        self.ent_countdown.insert(0, str(val))
        self._on_any_setting_changed()

    def _get_mistake_chance(self) -> float:
        freq_map = {
            "Low (~1%)": 0.01,
            "Normal (~2%)": 0.02,
            "Frequent (~4%)": 0.04,
            "High (~6%)": 0.06,
        }
        return freq_map.get(self.opt_mistake_freq.get(), 0.02)

    def _get_mistake_mode(self) -> str:
        val = self.opt_mistake_mode.get().lower()
        if "word" in val:
            return "words"
        if "char" in val:
            return "chars"
        return "both"

    def _collect_config(self) -> Dict[str, Any]:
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
        except ValueError:
            work_min_m, work_max_m = 20.0, 25.0

        try:
            break_min_m = max(0.1, float(self.ent_break_min_m.get().strip()))
            break_max_m = max(break_min_m, float(self.ent_break_max_m.get().strip()))
        except ValueError:
            break_min_m, break_max_m = 3.0, 5.0

        rp_min_s = int(round(break_min_m * 60))
        rp_max_s = max(rp_min_s, int(round(break_max_m * 60)))

        try:
            m_min_l = max(1, int(self.ent_mouse_min_lines.get().strip()))
            m_max_l = max(m_min_l, int(self.ent_mouse_max_lines.get().strip()))
        except ValueError:
            m_min_l, m_max_l = 2, 5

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
            countdown_secs = max(0, int(self.ent_countdown.get().strip()))
        except ValueError:
            countdown_secs = 3

        indent_spaces = int(self.opt_indent.get().split()[0])

        merged = copy.deepcopy(self.config_data)
        merged["typing"] = {
            "speed_cps": speed_val,
            "timing_mode": "difficulty" if is_diff else "fixed",
            "use_numpad": False,
            "punct_delay": punct_ms / 1000.0,
            "newline_delay": newline_ms / 1000.0,
            "base_delay": 1.0 / speed_val,
            "smart_indent": bool(self.chk_smart_indent.get()),
        }
        merged["mistakes"] = {
            "enabled": bool(self.chk_mistakes.get()),
            "chance": self._get_mistake_chance(),
            "mode": self._get_mistake_mode(),
        }
        merged.setdefault("random_pause", {}).update({
            "enabled": bool(self.chk_rest_enabled.get()),
            "work_min_minutes": work_min_m,
            "work_max_minutes": work_max_m,
            "break_min_minutes": break_min_m,
            "break_max_minutes": break_max_m,
            "min_duration_seconds": rp_min_s,
            "max_duration_seconds": rp_max_s,
        })
        merged.setdefault("mouse", {}).update({
            "movement_profile": m_profile,
            "line_interaction": {
                "enabled": bool(self.chk_mouse_enabled.get()),
                "min_lines": m_min_l,
                "max_lines": m_max_l,
                "target_x": mx,
                "target_y": my,
            }
        })
        merged.setdefault("safety", {}).update({
            "failsafe": bool(self.chk_failsafe.get()),
            "countdown_seconds": countdown_secs,
            "beep_on_countdown": bool(self.chk_chime.get()),
            "target_app": self.opt_target.get() if hasattr(self, "opt_target") else "VS Code",
        })
        merged["editor"] = {"indent_width": indent_spaces}
        return merged

    def _on_any_setting_changed(self, debounced: bool = False):
        if getattr(self, "_loading_ui", False) or getattr(self, "_is_destroyed", False):
            return
        if self._save_debounce_id:
            try:
                self.after_cancel(self._save_debounce_id)
            except Exception:
                pass
            self._save_debounce_id = None

        if debounced:
            self._save_debounce_id = self._safe_after(180, self._commit_changes)
        else:
            self._commit_changes()

    def _commit_changes(self):
        if getattr(self, "_is_destroyed", False):
            return
        new_cfg = self._collect_config()
        self.config_data = new_cfg
        save_config(new_cfg)
        if self.on_config_changed:
            self.on_config_changed(new_cfg)

    def sync_from_config(self, cfg: Dict[str, Any]):
        """Synchronize panel widgets from external config update without infinite save loops."""
        self._loading_ui = True
        try:
            self.config_data = cfg
            t_cfg = cfg.get("typing", {})
            s = float(t_cfg.get("speed_cps", 3.0))
            self.slider_speed.set(min(10.0, max(0.5, s)))
            self.ent_speed.delete(0, "end")
            self.ent_speed.insert(0, f"{s:.1f}")
            self.lbl_cps_badge.configure(text=f" {s:.1f} CPS")
            self._highlight_speed_preset(s)

            mode = str(t_cfg.get("timing_mode", "difficulty")).lower()
            self.mode_var.set("Difficulty-Based" if "diff" in mode else "Fixed CPS")

            rp_enabled = bool(cfg.get("random_pause", {}).get("enabled", True))
            self.chk_rest_enabled.select() if rp_enabled else self.chk_rest_enabled.deselect()

            cd_secs = int(cfg.get("safety", {}).get("countdown_seconds", 3))
            self.ent_countdown.delete(0, "end")
            self.ent_countdown.insert(0, str(cd_secs))
        finally:
            self._loading_ui = False

    def _handle_test_mouse_move(self):
        self._safe_update_test_mouse_btn(text=" Moving naturally...", state="disabled", fg_color="#7c3aed")

        def worker():
            try:
                from automation.mouse_controller import mouse_ctrl
                mouse_ctrl.natural_line_mouse_move()
            except Exception:
                pass
            if getattr(self, "_is_destroyed", False):
                return
            self._safe_after(0, lambda: self._safe_update_test_mouse_btn(
                text="✔ Natural Move Complete!", state="normal", fg_color="#059669"
            ))
            self._safe_after(2000, lambda: self._safe_update_test_mouse_btn(
                text=" Test Natural Mouse Movement", fg_color="#161825"
            ))

        threading.Thread(target=worker, daemon=True).start()

    def _handle_pick_mouse_pos(self):
        self._safe_update_pick_btn(text="Move mouse... 2", state="disabled")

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
            self.ent_mouse_x.delete(0, "end")
            self.ent_mouse_x.insert(0, str(x))
            self.ent_mouse_y.delete(0, "end")
            self.ent_mouse_y.insert(0, str(y))
            self._safe_update_pick_btn(text=f"({x}, {y})", state="normal")
            self._on_any_setting_changed()
            self._safe_after(2000, lambda: self._safe_update_pick_btn(text="Pick Pos (2s)"))
        except Exception:
            pass

    def _handle_reset_defaults(self):
        self._loading_ui = True
        try:
            self._set_speed_value(3.0)
            self.mode_var.set("Difficulty-Based")
            self.ent_punct.delete(0, "end")
            self.ent_punct.insert(0, "150")
            self.ent_newline.delete(0, "end")
            self.ent_newline.insert(0, "250")
            self.chk_mistakes.select()
            self.opt_mistake_mode.set("Mixed (Both)")
            self.opt_mistake_freq.set("Normal (~2%)")
            self.chk_smart_indent.deselect()
            self.chk_rest_enabled.select()
            self._set_work_interval(20, 25)
            self._set_break_duration(3, 5)
            self.chk_mouse_enabled.select()
            self.ent_mouse_min_lines.delete(0, "end")
            self.ent_mouse_min_lines.insert(0, "2")
            self.ent_mouse_max_lines.delete(0, "end")
            self.ent_mouse_max_lines.insert(0, "5")
            self.opt_mouse_profile.set("Curved (Human Bezier)")
            self.ent_mouse_x.delete(0, "end")
            self.ent_mouse_x.insert(0, "600")
            self.ent_mouse_y.delete(0, "end")
            self.ent_mouse_y.insert(0, "450")
            self._set_countdown_value(3)
            self.chk_failsafe.select()
            self.opt_indent.set("4 spaces")
            self.chk_chime.select()
            self.chk_autoscroll.select()
        finally:
            self._loading_ui = False
        self._commit_changes()
        logger.info("SETTINGS", "Reset inline preferences to factory defaults.")
