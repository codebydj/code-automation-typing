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
from ui.button_styles import make_pill_button, make_tactile_3d_button
from utils.logger import logger


class InlineSettingsPanel(ctk.CTkFrame):
    """
    Embedded right-side panel displaying all automation controls & preferences
    directly inside the main DeskPilot workspace alongside the code editor.
    """

    TAB_DEFS = [
        ("automation", "Auto", "bolt"),
        ("rest", "Rest", "coffee"),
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
        on_open_guide: Optional[Callable[[], None]] = None,
        on_open_history: Optional[Callable[[], None]] = None,
        **kwargs
    ):
        super().__init__(
            master,
            fg_color="#1C2029",
            corner_radius=8,
            border_width=1,
            border_color="#343B49",
            **kwargs
        )
        self._is_destroyed = False
        self._tk_root = self.winfo_toplevel()
        self._active_timer_ids = set()
        self._save_debounce_id = None
        self._loading_ui = True
        self._demo_running = False
        self._demo_stop_event = threading.Event()

        self.config_data = config_data if config_data is not None else load_config()
        self.on_config_changed = on_config_changed
        self._on_start = on_start
        self._on_pause = on_pause
        self._on_resume = on_resume
        self._on_stop = on_stop
        self._on_open_guide_cb = on_open_guide
        self._on_open_history_cb = on_open_history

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


    def _icon(self, name: str, color: str = "#A4ADBD", size: int = 15):
        return get_icon(name, color, size, master=self._tk_root)

    def _build_segmented_tabs(self):
        bar = ctk.CTkFrame(
            self,
            fg_color="#171A21",
            corner_radius=8,
            border_width=1,
            border_color="#343B49",
            height=46
        )
        bar.grid(row=0, column=0, sticky="ew", padx=12, pady=(12, 8))
        for i in range(len(self.TAB_DEFS)):
            bar.grid_columnconfigure(i, weight=1, uniform="seg_tabs")

        for idx, (key, label, icon_name) in enumerate(self.TAB_DEFS):
            btn = ctk.CTkButton(
                bar,
                text=f" {label}",
                image=self._icon(icon_name, "#A4ADBD", 14),
                compound="left",
                font=ctk.CTkFont(family="Segoe UI", size=12),
                width=0,
                height=34,
                corner_radius=8,
                fg_color="transparent",
                hover_color="#272D39",
                text_color="#A4ADBD",
                cursor="hand2",
                command=lambda k=key: self.select_tab(k)
            )
            btn.grid(row=0, column=idx, sticky="ew", padx=3, pady=5)
            self._tab_buttons[key] = btn

    def select_tab(self, tab_key: str):
        """Switch visible settings tab and highlight active segmented pill."""
        if tab_key not in self._tab_frames:
            return
        self._active_tab = tab_key
        for k, frame in self._tab_frames.items():
            if k == tab_key:
                frame.grid(row=1, column=0, sticky="nsew", padx=8, pady=4)
            else:
                frame.grid_forget()

        for k, _, icon_name in self.TAB_DEFS:
            btn = self._tab_buttons[k]
            if k == tab_key:
                btn.configure(
                    fg_color="#4F8CFF",
                    hover_color="#3B7BE8",
                    text_color="#FFFFFF",
                    font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
                    image=self._icon(icon_name, "#FFFFFF", 15)
                )
            else:
                btn.configure(
                    fg_color="transparent",
                    hover_color="#272D39",
                    text_color="#A4ADBD",
                    font=ctk.CTkFont(family="Segoe UI", size=13),
                    image=self._icon(icon_name, "#A4ADBD", 15)
                )

    def _build_tab_containers(self):
        for key, _, _ in self.TAB_DEFS:
            sf = ctk.CTkScrollableFrame(
                self,
                fg_color="transparent",
                scrollbar_button_color="#343B49",
                scrollbar_button_hover_color="#4F8CFF"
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
            fg_color="#222733",
            corner_radius=8,
            border_width=1,
            border_color="#343B49"
        )

    def _make_card_title(self, parent, title: str, icon_name: str, icon_color: str = "#4F8CFF"):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=(14, 6))
        ctk.CTkLabel(
            row,
            text="",
            image=self._icon(icon_name, icon_color, 16)
        ).pack(side="left", padx=(0, 8))
        ctk.CTkLabel(
            row,
            text=title,
            font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
            text_color="#E8ECF4"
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
        c1.pack(fill="x", padx=6, pady=(6, 8))

        top_row = ctk.CTkFrame(c1, fg_color="transparent")
        top_row.pack(fill="x", padx=16, pady=(14, 10))

        ctk.CTkLabel(
            top_row,
            text="",
            image=get_hero_target_image(46, master=self._tk_root)
        ).pack(side="left", padx=(0, 12))

        title_col = ctk.CTkFrame(top_row, fg_color="transparent")
        title_col.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(
            title_col,
            text="Typing Speed",
            font=ctk.CTkFont(family="Segoe UI", size=16, weight="bold"),
            text_color="#E8ECF4"
        ).pack(anchor="w")
        ctk.CTkLabel(
            title_col,
            text="Set exact or custom typing rate",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color="#A4ADBD"
        ).pack(anchor="w", pady=(2, 0))

        self.lbl_cps_badge = ctk.CTkLabel(
            top_row,
            text=f" {current_speed:.1f} CPS",
            image=self._icon("bolt", "#36CFC9", 14),
            compound="left",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            fg_color="#272D39",
            text_color="#E8ECF4",
            corner_radius=6,
            padx=12,
            pady=6
        )
        self.lbl_cps_badge.pack(side="right", padx=(8, 0))

        # Slider + Numeric Entry row
        speed_row = ctk.CTkFrame(c1, fg_color="transparent")
        speed_row.pack(fill="x", padx=16, pady=(4, 10))

        self.slider_speed = ctk.CTkSlider(
            speed_row,
            from_=0.5,
            to=10.0,
            number_of_steps=95,
            height=20,
            button_length=16,
            progress_color="#4F8CFF",
            button_color="#E8ECF4",
            button_hover_color="#4F8CFF",
            fg_color="#343B49",
            command=self._on_slider_speed_change
        )
        self.slider_speed.set(min(10.0, max(0.5, current_speed)))
        self.slider_speed.pack(side="left", fill="x", expand=True, padx=(0, 12))

        self.ent_speed = ctk.CTkEntry(
            speed_row,
            width=68,
            height=34,
            fg_color="#171A21",
            border_color="#343B49",
            text_color="#E8ECF4",
            justify="center",
            font=ctk.CTkFont(family="Consolas", size=14, weight="bold")
        )
        self.ent_speed.insert(0, f"{current_speed:.1f}")
        self.ent_speed.pack(side="left")
        self.ent_speed.bind("<KeyRelease>", self._on_entry_speed_change)

        ctk.CTkLabel(
            speed_row,
            text="CPS",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            text_color="#A4ADBD"
        ).pack(side="left", padx=(8, 0))

        # Preset pills grid (cleanly wrapped into rows of 4 so never clipped)
        presets_wrap = ctk.CTkFrame(c1, fg_color="transparent")
        presets_wrap.pack(fill="x", padx=16, pady=(2, 14))
        ctk.CTkLabel(
            presets_wrap,
            text="Quick Presets:",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color="#A4ADBD"
        ).pack(anchor="w", pady=(0, 6))

        presets_grid = ctk.CTkFrame(presets_wrap, fg_color="transparent")
        presets_grid.pack(fill="x")
        for idx, p in enumerate([1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 5.0]):
            r_i, c_i = divmod(idx, 4)
            btn = ctk.CTkButton(
                presets_grid,
                text=f"{p:g} CPS",
                width=72,
                height=30,
                corner_radius=6,
                font=ctk.CTkFont(family="Segoe UI", size=12),
                fg_color="#272D39",
                hover_color="#323947",
                border_width=1,
                border_color="#343B49",
                text_color="#E8ECF4",
                cursor="hand2",
                command=lambda val=p: self._set_speed_value(val)
            )
            btn.grid(row=r_i, column=c_i, padx=(0, 6), pady=(0, 6), sticky="w")
            self._speed_preset_btns[p] = btn
        self._highlight_speed_preset(current_speed)

        # --- CARD 2: TIMING CADENCE MODE ---
        c2 = self._make_card(tab)
        c2.pack(fill="x", padx=6, pady=8)
        self._make_card_title(c2, "Timing Cadence Mode", "clock", "#4F8CFF")

        self.mode_var = tk.StringVar(
            value="Difficulty-Based" if typing_cfg.get("timing_mode", "difficulty") == "difficulty" else "Fixed CPS"
        )

        rb1 = ctk.CTkRadioButton(
            c2,
            text="Dynamic Character Difficulty (Natural pacing & symbol effort)",
            variable=self.mode_var,
            value="Difficulty-Based",
            radiobutton_width=20,
            radiobutton_height=20,
            font=ctk.CTkFont(family="Segoe UI", size=13),
            text_color="#E8ECF4",
            fg_color="#4F8CFF",
            hover_color="#3B7BE8",
            border_color="#535D70",
            command=self._on_any_setting_changed
        )
        rb1.pack(anchor="w", padx=16, pady=(6, 6))

        rb2 = ctk.CTkRadioButton(
            c2,
            text="Fixed CPS (Steady metronomic delay = 1 / CPS)",
            variable=self.mode_var,
            value="Fixed CPS",
            radiobutton_width=20,
            radiobutton_height=20,
            font=ctk.CTkFont(family="Segoe UI", size=13),
            text_color="#A4ADBD",
            fg_color="#4F8CFF",
            hover_color="#3B7BE8",
            border_color="#535D70",
            command=self._on_any_setting_changed
        )
        rb2.pack(anchor="w", padx=16, pady=(2, 16))

        # --- CARD 3: FINE DELAYS ---
        c3 = self._make_card(tab)
        c3.pack(fill="x", padx=6, pady=8)
        self._make_card_title(c3, "Fine Delays (Punctuation & Newline)", "timer", "#36CFC9")

        delays_row = ctk.CTkFrame(c3, fg_color="transparent")
        delays_row.pack(fill="x", padx=16, pady=(6, 16))

        ctk.CTkLabel(delays_row, text="Punctuation:", font=ctk.CTkFont(family="Segoe UI", size=13), text_color="#E8ECF4").pack(side="left")
        self.ent_punct = ctk.CTkEntry(
            delays_row,
            width=68,
            height=32,
            fg_color="#171A21",
            border_color="#343B49",
            text_color="#E8ECF4",
            font=ctk.CTkFont(family="Consolas", size=14),
            justify="center"
        )
        self.ent_punct.insert(0, str(int(float(typing_cfg.get("punct_delay", 0.150)) * 1000)))
        self.ent_punct.pack(side="left", padx=(8, 4))
        self.ent_punct.bind("<KeyRelease>", lambda _e: self._on_any_setting_changed(debounced=True))
        ctk.CTkLabel(delays_row, text="ms", font=ctk.CTkFont(family="Segoe UI", size=12), text_color="#A4ADBD").pack(side="left", padx=(0, 18))

        ctk.CTkLabel(delays_row, text="Newline:", font=ctk.CTkFont(family="Segoe UI", size=13), text_color="#E8ECF4").pack(side="left")
        self.ent_newline = ctk.CTkEntry(
            delays_row,
            width=68,
            height=32,
            fg_color="#171A21",
            border_color="#343B49",
            text_color="#E8ECF4",
            font=ctk.CTkFont(family="Consolas", size=14),
            justify="center"
        )
        self.ent_newline.insert(0, str(int(float(typing_cfg.get("newline_delay", 0.250)) * 1000)))
        self.ent_newline.pack(side="left", padx=(8, 4))
        self.ent_newline.bind("<KeyRelease>", lambda _e: self._on_any_setting_changed(debounced=True))
        ctk.CTkLabel(delays_row, text="ms", font=ctk.CTkFont(family="Segoe UI", size=12), text_color="#A4ADBD").pack(side="left")

        # --- CARD 4: HUMAN MISTAKES & ALIGNMENT ---
        c4 = self._make_card(tab)
        c4.pack(fill="x", padx=6, pady=8)
        self._make_card_title(c4, "Human Mistakes & Alignment", "human", "#4F8CFF")

        mistakes_cfg = self.config_data.get("mistakes", {})
        self.chk_mistakes = ctk.CTkCheckBox(
            c4,
            text="Simulate realistic human typos (mistype, pause, backspace)",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            text_color="#E8ECF4",
            fg_color="#4F8CFF",
            hover_color="#3B7BE8",
            border_color="#535D70",
            checkbox_width=20,
            checkbox_height=20,
            command=self._on_any_setting_changed
        )
        self.chk_mistakes.select() if mistakes_cfg.get("enabled", True) else self.chk_mistakes.deselect()
        self.chk_mistakes.pack(anchor="w", padx=16, pady=(6, 10))

        mistake_row = ctk.CTkFrame(c4, fg_color="transparent")
        mistake_row.pack(fill="x", padx=16, pady=(0, 10))

        ctk.CTkLabel(mistake_row, text="Mode:", font=ctk.CTkFont(family="Segoe UI", size=13), text_color="#A4ADBD").pack(side="left")
        curr_mode = mistakes_cfg.get("mode", "both").lower()
        mode_default = "Mixed (Both)"
        if "word" in curr_mode:
            mode_default = "Word Mistakes"
        elif "char" in curr_mode:
            mode_default = "Char Typos"

        self.opt_mistake_mode = ctk.CTkOptionMenu(
            mistake_row,
            values=["Mixed (Both)", "Word Mistakes", "Char Typos"],
            width=142,
            height=32,
            fg_color="#272D39",
            button_color="#343B49",
            button_hover_color="#434C5E",
            text_color="#E8ECF4",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            command=lambda _v: self._on_any_setting_changed()
        )
        self.opt_mistake_mode.set(mode_default)
        self.opt_mistake_mode.pack(side="left", padx=(8, 12))

        ctk.CTkLabel(mistake_row, text="Freq:", font=ctk.CTkFont(family="Segoe UI", size=13), text_color="#A4ADBD").pack(side="left")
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
            width=132,
            height=32,
            fg_color="#272D39",
            button_color="#343B49",
            button_hover_color="#434C5E",
            text_color="#E8ECF4",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            command=lambda _v: self._on_any_setting_changed()
        )
        self.opt_mistake_freq.set(freq_default)
        self.opt_mistake_freq.pack(side="left", padx=(8, 0))

        self.chk_smart_indent = ctk.CTkCheckBox(
            c4,
            text="Smart Auto-Indent Compensation (Prevents staircase drift)",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            text_color="#E8ECF4",
            fg_color="#4F8CFF",
            hover_color="#3B7BE8",
            border_color="#535D70",
            checkbox_width=20,
            checkbox_height=20,
            command=self._on_any_setting_changed
        )
        self.chk_smart_indent.select() if typing_cfg.get("smart_indent", False) else self.chk_smart_indent.deselect()
        self.chk_smart_indent.pack(anchor="w", padx=16, pady=(2, 16))

    # =========================================================================
    # TAB 2: REST BREAKS
    # =========================================================================

    def _build_rest_tab(self, tab):
        rp_cfg = self.config_data.get("random_pause", {})

        c1 = self._make_card(tab)
        c1.pack(fill="x", padx=6, pady=(6, 8))
        self._make_card_title(c1, "Human Rest Breaks", "coffee", "#22C55E")

        self.chk_rest_enabled = ctk.CTkCheckBox(
            c1,
            text="Enable Human Rest Breaks (Auto-pauses & auto-resumes)",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            text_color="#E8ECF4",
            fg_color="#4F8CFF",
            hover_color="#3B7BE8",
            border_color="#535D70",
            checkbox_width=20,
            checkbox_height=20,
            command=self._on_any_setting_changed
        )
        self.chk_rest_enabled.select() if rp_cfg.get("enabled", True) else self.chk_rest_enabled.deselect()
        self.chk_rest_enabled.pack(anchor="w", padx=16, pady=(6, 16))

        c2 = self._make_card(tab)
        c2.pack(fill="x", padx=6, pady=8)
        self._make_card_title(c2, "Work Duration Before Break (Minutes)", "clock", "#4F8CFF")

        ctk.CTkLabel(
            c2,
            text="Works for a random duration in this range before taking a break.",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color="#A4ADBD"
        ).pack(anchor="w", padx=16, pady=(0, 10))

        i_row = ctk.CTkFrame(c2, fg_color="transparent")
        i_row.pack(fill="x", padx=16, pady=(0, 10))

        ctk.CTkLabel(i_row, text="From (min):", font=ctk.CTkFont(family="Segoe UI", size=13), text_color="#E8ECF4").pack(side="left")
        self.ent_work_min_m = ctk.CTkEntry(i_row, width=64, height=32, fg_color="#171A21", border_color="#343B49", text_color="#E8ECF4", font=ctk.CTkFont(family="Consolas", size=14), justify="center")
        self.ent_work_min_m.insert(0, f"{float(rp_cfg.get('work_min_minutes', 20.0)):g}")
        self.ent_work_min_m.pack(side="left", padx=(8, 16))
        self.ent_work_min_m.bind("<KeyRelease>", lambda _e: self._on_any_setting_changed(debounced=True))

        ctk.CTkLabel(i_row, text="To (min):", font=ctk.CTkFont(family="Segoe UI", size=13), text_color="#E8ECF4").pack(side="left")
        self.ent_work_max_m = ctk.CTkEntry(i_row, width=64, height=32, fg_color="#171A21", border_color="#343B49", text_color="#E8ECF4", font=ctk.CTkFont(family="Consolas", size=14), justify="center")
        self.ent_work_max_m.insert(0, f"{float(rp_cfg.get('work_max_minutes', 25.0)):g}")
        self.ent_work_max_m.pack(side="left", padx=(8, 0))
        self.ent_work_max_m.bind("<KeyRelease>", lambda _e: self._on_any_setting_changed(debounced=True))

        w_pills = ctk.CTkFrame(c2, fg_color="transparent")
        w_pills.pack(fill="x", padx=16, pady=(0, 16))
        for label, mn, mx in [("20–25m", 20, 25), ("15–20m", 15, 20), ("25–30m", 25, 30), ("1–2m Test", 1, 2)]:
            ctk.CTkButton(
                w_pills,
                text=label,
                height=30,
                width=78,
                corner_radius=6,
                font=ctk.CTkFont(family="Segoe UI", size=12),
                fg_color="#272D39",
                hover_color="#323947",
                text_color="#E8ECF4",
                border_width=1,
                border_color="#343B49",
                command=lambda a=mn, b=mx: self._set_work_interval(a, b)
            ).pack(side="left", padx=(0, 6))

        c3 = self._make_card(tab)
        c3.pack(fill="x", padx=6, pady=8)
        self._make_card_title(c3, "Break Duration (Minutes)", "timer", "#36CFC9")

        d_row = ctk.CTkFrame(c3, fg_color="transparent")
        d_row.pack(fill="x", padx=16, pady=(6, 10))

        ctk.CTkLabel(d_row, text="From (min):", font=ctk.CTkFont(family="Segoe UI", size=13), text_color="#E8ECF4").pack(side="left")
        self.ent_break_min_m = ctk.CTkEntry(d_row, width=64, height=32, fg_color="#171A21", border_color="#343B49", text_color="#E8ECF4", font=ctk.CTkFont(family="Consolas", size=14), justify="center")
        self.ent_break_min_m.insert(0, f"{float(rp_cfg.get('break_min_minutes', 3.0)):g}")
        self.ent_break_min_m.pack(side="left", padx=(8, 16))
        self.ent_break_min_m.bind("<KeyRelease>", lambda _e: self._on_any_setting_changed(debounced=True))

        ctk.CTkLabel(d_row, text="To (min):", font=ctk.CTkFont(family="Segoe UI", size=13), text_color="#E8ECF4").pack(side="left")
        self.ent_break_max_m = ctk.CTkEntry(d_row, width=64, height=32, fg_color="#171A21", border_color="#343B49", text_color="#E8ECF4", font=ctk.CTkFont(family="Consolas", size=14), justify="center")
        self.ent_break_max_m.insert(0, f"{float(rp_cfg.get('break_max_minutes', 5.0)):g}")
        self.ent_break_max_m.pack(side="left", padx=(8, 0))
        self.ent_break_max_m.bind("<KeyRelease>", lambda _e: self._on_any_setting_changed(debounced=True))

        d_pills = ctk.CTkFrame(c3, fg_color="transparent")
        d_pills.pack(fill="x", padx=16, pady=(0, 16))
        for label, mn, mx in [("3–5m", 3, 5), ("1–2m", 1, 2), ("5–10m", 5, 10), ("0.2–0.5m", 0.2, 0.5)]:
            ctk.CTkButton(
                d_pills,
                text=label,
                height=30,
                width=74,
                corner_radius=6,
                font=ctk.CTkFont(family="Segoe UI", size=12),
                fg_color="#272D39",
                hover_color="#323947",
                text_color="#E8ECF4",
                border_width=1,
                border_color="#343B49",
                command=lambda a=mn, b=mx: self._set_break_duration(a, b)
            ).pack(side="left", padx=(0, 6))

    # =========================================================================
    # TAB 3: MOUSE MOVEMENT
    # =========================================================================

    def _build_mouse_tab(self, tab):
        mouse_cfg = self.config_data.get("mouse", {})
        line_cfg = mouse_cfg.get("line_interaction", {})

        c1 = self._make_card(tab)
        c1.pack(fill="x", padx=6, pady=(6, 8))
        self._make_card_title(c1, "Natural Mouse Movement", "mouse", "#4F8CFF")

        self.chk_mouse_enabled = ctk.CTkCheckBox(
            c1,
            text="Move mouse naturally between lines (non-destructive)",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            text_color="#E8ECF4",
            fg_color="#4F8CFF",
            hover_color="#3B7BE8",
            border_color="#535D70",
            checkbox_width=20,
            checkbox_height=20,
            command=self._on_any_setting_changed
        )
        self.chk_mouse_enabled.select() if line_cfg.get("enabled", True) else self.chk_mouse_enabled.deselect()
        self.chk_mouse_enabled.pack(anchor="w", padx=16, pady=(6, 16))

        c2 = self._make_card(tab)
        c2.pack(fill="x", padx=6, pady=8)
        self._make_card_title(c2, "Movement Cadence & Natural Style", "activity", "#36CFC9")

        m_row1 = ctk.CTkFrame(c2, fg_color="transparent")
        m_row1.pack(fill="x", padx=16, pady=(4, 10))
        ctk.CTkLabel(m_row1, text="Every:", font=ctk.CTkFont(family="Segoe UI", size=13), text_color="#E8ECF4").pack(side="left")
        self.ent_mouse_min_lines = ctk.CTkEntry(m_row1, width=56, height=32, fg_color="#171A21", border_color="#343B49", text_color="#E8ECF4", font=ctk.CTkFont(family="Consolas", size=14), justify="center")
        self.ent_mouse_min_lines.insert(0, str(line_cfg.get("min_lines", 4)))
        self.ent_mouse_min_lines.pack(side="left", padx=(8, 6))
        self.ent_mouse_min_lines.bind("<KeyRelease>", lambda _e: self._on_any_setting_changed(debounced=True))
        ctk.CTkLabel(m_row1, text="to", font=ctk.CTkFont(family="Segoe UI", size=13), text_color="#A4ADBD").pack(side="left")
        self.ent_mouse_max_lines = ctk.CTkEntry(m_row1, width=56, height=32, fg_color="#171A21", border_color="#343B49", text_color="#E8ECF4", font=ctk.CTkFont(family="Consolas", size=14), justify="center")
        self.ent_mouse_max_lines.insert(0, str(line_cfg.get("max_lines", 7)))
        self.ent_mouse_max_lines.pack(side="left", padx=(6, 8))
        self.ent_mouse_max_lines.bind("<KeyRelease>", lambda _e: self._on_any_setting_changed(debounced=True))
        ctk.CTkLabel(m_row1, text="enters (+ consecutive blanks)", font=ctk.CTkFont(family="Segoe UI", size=12), text_color="#A4ADBD").pack(side="left")

        m_row2 = ctk.CTkFrame(c2, fg_color="transparent")
        m_row2.pack(fill="x", padx=16, pady=(4, 8))
        ctk.CTkLabel(m_row2, text="Profile:", font=ctk.CTkFont(family="Segoe UI", size=13), text_color="#E8ECF4").pack(side="left")
        self.opt_mouse_profile = ctk.CTkOptionMenu(
            m_row2,
            values=["Curved (Human Bezier)", "Smooth (Eased)", "Direct"],
            width=215,
            height=32,
            fg_color="#272D39",
            button_color="#343B49",
            button_hover_color="#434C5E",
            text_color="#E8ECF4",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            command=lambda _v: self._on_any_setting_changed()
        )
        prof_val = mouse_cfg.get("movement_profile", "curved").lower()
        if "smooth" in prof_val:
            self.opt_mouse_profile.set("Smooth (Eased)")
        elif "direct" in prof_val:
            self.opt_mouse_profile.set("Direct")
        else:
            self.opt_mouse_profile.set("Curved (Human Bezier)")
        self.opt_mouse_profile.pack(side="left", padx=10)

        m_row3 = ctk.CTkFrame(c2, fg_color="transparent")
        m_row3.pack(fill="x", padx=16, pady=(2, 16))
        ctk.CTkLabel(m_row3, text="Style:", font=ctk.CTkFont(family="Segoe UI", size=13), text_color="#E8ECF4").pack(side="left")
        self._STYLE_DISPLAY_MAP = {
            "mixed": "Mixed Natural (All)",
            "organic_arc": "Organic Wrist Arc",
            "subtle_correction": "Subtle Hand Correction",
            "casual_drift": "Relaxed Casual Drift",
            "asym_glide": "Asymmetric Human Glide",
        }
        self._STYLE_KEY_MAP = {v: k for k, v in self._STYLE_DISPLAY_MAP.items()}
        self.opt_mouse_style = ctk.CTkOptionMenu(
            m_row3,
            values=list(self._STYLE_DISPLAY_MAP.values()),
            width=225,
            height=32,
            fg_color="#272D39",
            button_color="#343B49",
            button_hover_color="#434C5E",
            text_color="#E8ECF4",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            command=lambda _v: self._on_any_setting_changed()
        )
        curr_style = str(mouse_cfg.get("natural_style", "mixed")).lower()
        self.opt_mouse_style.set(self._STYLE_DISPLAY_MAP.get(curr_style, "Mixed Natural (All)"))
        self.opt_mouse_style.pack(side="left", padx=16)

        c3 = self._make_card(tab)
        c3.pack(fill="x", padx=6, pady=8)
        self._make_card_title(c3, "Safe Target Coordinates & Single Test", "mouse", "#4F8CFF")

        coord_row = ctk.CTkFrame(c3, fg_color="transparent")
        coord_row.pack(fill="x", padx=16, pady=(4, 12))
        ctk.CTkLabel(coord_row, text="X:", font=ctk.CTkFont(family="Segoe UI", size=13), text_color="#E8ECF4").pack(side="left")
        self.ent_mouse_x = ctk.CTkEntry(coord_row, width=68, height=32, fg_color="#171A21", border_color="#343B49", text_color="#E8ECF4", font=ctk.CTkFont(family="Consolas", size=14), justify="center")
        self.ent_mouse_x.insert(0, str(line_cfg.get("target_x", 600)))
        self.ent_mouse_x.pack(side="left", padx=(6, 12))
        self.ent_mouse_x.bind("<KeyRelease>", lambda _e: self._on_any_setting_changed(debounced=True))

        ctk.CTkLabel(coord_row, text="Y:", font=ctk.CTkFont(family="Segoe UI", size=13), text_color="#E8ECF4").pack(side="left")
        self.ent_mouse_y = ctk.CTkEntry(coord_row, width=68, height=32, fg_color="#171A21", border_color="#343B49", text_color="#E8ECF4", font=ctk.CTkFont(family="Consolas", size=14), justify="center")
        self.ent_mouse_y.insert(0, str(line_cfg.get("target_y", 450)))
        self.ent_mouse_y.pack(side="left", padx=(6, 12))
        self.ent_mouse_y.bind("<KeyRelease>", lambda _e: self._on_any_setting_changed(debounced=True))

        self.btn_pick_pos = ctk.CTkButton(
            coord_row,
            text="Pick Pos (2s)",
            height=32,
            width=110,
            fg_color="#272D39",
            hover_color="#323947",
            text_color="#E8ECF4",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            border_width=1,
            border_color="#343B49",
            corner_radius=6,
            command=self._handle_pick_mouse_pos
        )
        self.btn_pick_pos.pack(side="left")

        self.btn_test_mouse = make_pill_button(
            c3,
            text=" Test Natural Mouse Movement",
            image=self._icon("play", "#FFFFFF", 14),
            compound="left",
            fill_color="#24B4FB",
            hover_color="#0071E2",
            border_color="#24B4FB",
            text_color="#FFFFFF",
            corner_radius=12,
            height=36,
            command=self._handle_test_mouse_move
        )
        self.btn_test_mouse.pack(anchor="w", padx=16, pady=(2, 16))

        # --- Continuous Demo Mouse Tester (2 - 33 sec random gap until Stop) ---
        c4 = self._make_card(tab)
        c4.pack(fill="x", padx=6, pady=8)
        self._make_card_title(c4, "Continuous Demo Cursor Tester", "timer", "#22C55E")

        ctk.CTkLabel(
            c4,
            text="Runs continuous random human mouse moves at variable gaps until you click Stop.",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color="#A4ADBD",
            wraplength=320,
            justify="left"
        ).pack(anchor="w", padx=16, pady=(0, 8))

        demo_row = ctk.CTkFrame(c4, fg_color="transparent")
        demo_row.pack(fill="x", padx=16, pady=(2, 10))
        ctk.CTkLabel(demo_row, text="Gap (sec):", font=ctk.CTkFont(family="Segoe UI", size=13), text_color="#E8ECF4").pack(side="left")
        self.ent_demo_min_s = ctk.CTkEntry(demo_row, width=54, height=32, fg_color="#171A21", border_color="#343B49", text_color="#E8ECF4", font=ctk.CTkFont(family="Consolas", size=14), justify="center")
        self.ent_demo_min_s.insert(0, str(int(mouse_cfg.get("demo_min_seconds", 2))))
        self.ent_demo_min_s.pack(side="left", padx=(8, 6))
        self.ent_demo_min_s.bind("<KeyRelease>", lambda _e: self._on_any_setting_changed(debounced=True))

        ctk.CTkLabel(demo_row, text="to", font=ctk.CTkFont(family="Segoe UI", size=13), text_color="#A4ADBD").pack(side="left")
        self.ent_demo_max_s = ctk.CTkEntry(demo_row, width=54, height=32, fg_color="#171A21", border_color="#343B49", text_color="#E8ECF4", font=ctk.CTkFont(family="Consolas", size=14), justify="center")
        self.ent_demo_max_s.insert(0, str(int(mouse_cfg.get("demo_max_seconds", 33))))
        self.ent_demo_max_s.pack(side="left", padx=(6, 8))
        self.ent_demo_max_s.bind("<KeyRelease>", lambda _e: self._on_any_setting_changed(debounced=True))
        ctk.CTkLabel(demo_row, text="sec", font=ctk.CTkFont(family="Segoe UI", size=12), text_color="#A4ADBD").pack(side="left")

        self._demo_wrap, self.btn_demo_mouse = make_tactile_3d_button(
            c4,
            text=" Start Continuous Demo",
            image=self._icon("play", "#FFFFFF", 14),
            compound="left",
            face_color="#1899D6",
            hover_color="#1CB0F6",
            lip_color="#1175A6",
            text_color="#FFFFFF",
            corner_radius=14,
            height=38,
            command=self._handle_toggle_demo_mouse
        )
        self._demo_wrap.pack(anchor="w", padx=16, pady=(2, 8))

        self.lbl_demo_status = ctk.CTkLabel(
            c4,
            text="Ready • Uses active Natural Style above",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color="#A4ADBD"
        )
        self.lbl_demo_status.pack(anchor="w", padx=16, pady=(0, 14))

    # =========================================================================
    # TAB 4: GENERAL & TARGET
    # =========================================================================

    def _build_general_tab(self, tab):
        safety_cfg = self.config_data.get("safety", {})
        editor_cfg = self.config_data.get("editor", {})

        c1 = self._make_card(tab)
        c1.pack(fill="x", padx=6, pady=(6, 8))
        self._make_card_title(c1, "Target Window & Startup Delay", "shield", "#4F8CFF")

        tgt_row = ctk.CTkFrame(c1, fg_color="transparent")
        tgt_row.pack(fill="x", padx=16, pady=(4, 10))
        ctk.CTkLabel(tgt_row, text="Target App:", font=ctk.CTkFont(family="Segoe UI", size=13), text_color="#E8ECF4").pack(side="left")
        self.opt_target = ctk.CTkOptionMenu(
            tgt_row,
            values=["VS Code", "Notepad", "Active Win"],
            width=160,
            height=32,
            fg_color="#272D39",
            button_color="#343B49",
            button_hover_color="#434C5E",
            text_color="#E8ECF4",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            command=lambda _v: self._on_any_setting_changed()
        )
        self.opt_target.set(self.config_data.get("safety", {}).get("target_app", "VS Code"))
        self.opt_target.pack(side="left", padx=10)

        cd_row = ctk.CTkFrame(c1, fg_color="transparent")
        cd_row.pack(fill="x", padx=16, pady=(4, 10))
        ctk.CTkLabel(cd_row, text="Startup Delay:", font=ctk.CTkFont(family="Segoe UI", size=13), text_color="#E8ECF4").pack(side="left")
        self.ent_countdown = ctk.CTkEntry(cd_row, width=64, height=32, fg_color="#171A21", border_color="#343B49", text_color="#E8ECF4", font=ctk.CTkFont(family="Consolas", size=14), justify="center")
        self.ent_countdown.insert(0, str(int(safety_cfg.get("countdown_seconds", 3))))
        self.ent_countdown.pack(side="left", padx=(8, 6))
        self.ent_countdown.bind("<KeyRelease>", lambda _e: self._on_any_setting_changed(debounced=True))
        ctk.CTkLabel(cd_row, text="sec (0 = instant)", font=ctk.CTkFont(family="Segoe UI", size=12), text_color="#A4ADBD").pack(side="left")

        cd_pills = ctk.CTkFrame(c1, fg_color="transparent")
        cd_pills.pack(fill="x", padx=16, pady=(0, 12))
        for p_sec, p_lbl in [(0, "0s"), (1, "1s"), (2, "2s"), (3, "3s"), (5, "5s"), (10, "10s")]:
            ctk.CTkButton(
                cd_pills,
                text=p_lbl,
                width=46,
                height=28,
                corner_radius=6,
                font=ctk.CTkFont(family="Segoe UI", size=12),
                fg_color="#272D39",
                hover_color="#323947",
                text_color="#E8ECF4",
                border_width=1,
                border_color="#343B49",
                command=lambda v=p_sec: self._set_countdown_value(v)
            ).pack(side="left", padx=(0, 6))

        self.chk_failsafe = ctk.CTkCheckBox(
            c1,
            text="PyAutoGUI Fail-Safe (Move mouse to screen corner to abort)",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            text_color="#E8ECF4",
            fg_color="#4F8CFF",
            hover_color="#3B7BE8",
            border_color="#535D70",
            checkbox_width=20,
            checkbox_height=20,
            command=self._on_any_setting_changed
        )
        self.chk_failsafe.select() if safety_cfg.get("failsafe", True) else self.chk_failsafe.deselect()
        self.chk_failsafe.pack(anchor="w", padx=16, pady=(2, 16))

        c2 = self._make_card(tab)
        c2.pack(fill="x", padx=6, pady=8)
        self._make_card_title(c2, "Editor & Feedback", "settings", "#36CFC9")

        ed_row = ctk.CTkFrame(c2, fg_color="transparent")
        ed_row.pack(fill="x", padx=16, pady=(4, 10))
        ctk.CTkLabel(ed_row, text="Tab Indent Width:", font=ctk.CTkFont(family="Segoe UI", size=13), text_color="#E8ECF4").pack(side="left")
        self.opt_indent = ctk.CTkOptionMenu(
            ed_row,
            values=["4 spaces", "2 spaces", "8 spaces"],
            width=126,
            height=32,
            fg_color="#272D39",
            button_color="#343B49",
            button_hover_color="#434C5E",
            text_color="#E8ECF4",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            command=lambda _v: self._on_any_setting_changed()
        )
        self.opt_indent.set(f"{int(editor_cfg.get('indent_width', 4))} spaces")
        self.opt_indent.pack(side="left", padx=10)

        fs_row = ctk.CTkFrame(c2, fg_color="transparent")
        fs_row.pack(fill="x", padx=16, pady=(2, 10))
        ctk.CTkLabel(fs_row, text="Editor Font Size:", font=ctk.CTkFont(family="Segoe UI", size=13), text_color="#E8ECF4").pack(side="left")
        self.ent_font_size = ctk.CTkEntry(
            fs_row,
            width=58,
            height=32,
            fg_color="#171A21",
            border_color="#343B49",
            text_color="#E8ECF4",
            font=ctk.CTkFont(family="Consolas", size=14),
            justify="center"
        )
        curr_fs = max(10, min(32, int(editor_cfg.get("font_size", 15))))
        self.ent_font_size.insert(0, str(curr_fs))
        self.ent_font_size.pack(side="left", padx=(10, 4))
        self.ent_font_size.bind("<KeyRelease>", lambda _e: self._on_any_setting_changed(debounced=True))
        ctk.CTkLabel(fs_row, text="px", font=ctk.CTkFont(family="Segoe UI", size=12), text_color="#A4ADBD").pack(side="left", padx=(0, 8))

        for p_fs in (13, 15, 17, 20):
            ctk.CTkButton(
                fs_row,
                text=f"{p_fs}",
                width=36,
                height=28,
                corner_radius=6,
                font=ctk.CTkFont(family="Segoe UI", size=12),
                fg_color="#272D39",
                hover_color="#323947",
                text_color="#E8ECF4",
                border_width=1,
                border_color="#343B49",
                command=lambda v=p_fs: self._set_font_size_value(v)
            ).pack(side="left", padx=2)

        self.chk_chime = ctk.CTkCheckBox(
            c2,
            text="Play audio chime on completion & rest pause",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            text_color="#E8ECF4",
            fg_color="#4F8CFF",
            hover_color="#3B7BE8",
            border_color="#535D70",
            checkbox_width=20,
            checkbox_height=20,
            command=self._on_any_setting_changed
        )
        self.chk_chime.select() if safety_cfg.get("beep_on_countdown", True) else self.chk_chime.deselect()
        self.chk_chime.pack(anchor="w", padx=16, pady=(4, 8))

        self.chk_autoscroll = ctk.CTkCheckBox(
            c2,
            text="Auto-scroll editor to active typing line",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            text_color="#E8ECF4",
            fg_color="#4F8CFF",
            hover_color="#3B7BE8",
            border_color="#535D70",
            checkbox_width=20,
            checkbox_height=20,
            command=self._on_any_setting_changed
        )
        self.chk_autoscroll.select()
        self.chk_autoscroll.pack(anchor="w", padx=16, pady=(2, 12))

        ctk.CTkButton(
            c2,
            text=" Reset to Factory Defaults",
            image=self._icon("reset", "#A4ADBD", 15),
            compound="left",
            height=34,
            corner_radius=8,
            font=ctk.CTkFont(family="Segoe UI", size=13),
            fg_color="#272D39",
            hover_color="#323947",
            text_color="#E8ECF4",
            border_width=1,
            border_color="#343B49",
            command=self._handle_reset_defaults
        ).pack(anchor="w", padx=16, pady=(2, 16))

        c3 = self._make_card(tab)
        c3.pack(fill="x", padx=6, pady=8)
        self._make_card_title(c3, "How to Use & Session Tools", "help", "#4F8CFF")

        ctk.CTkLabel(
            c3,
            text="Open the animated step-by-step guide explaining every button, or browse past pasted/stopped scripts.",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color="#A4ADBD",
            wraplength=320,
            justify="left"
        ).pack(anchor="w", padx=16, pady=(0, 10))

        help_row = ctk.CTkFrame(c3, fg_color="transparent")
        help_row.pack(fill="x", padx=16, pady=(0, 16))

        self.btn_how_to_use = make_pill_button(
            help_row,
            text=" How to Use Guide",
            image=self._icon("help", "#FFFFFF", 15),
            compound="left",
            fill_color="#24B4FB",
            hover_color="#0071E2",
            border_color="#24B4FB",
            text_color="#FFFFFF",
            corner_radius=12,
            height=36,
            command=self._handle_open_guide
        )
        self.btn_how_to_use.pack(side="left", padx=(0, 8))

        self.btn_panel_history = make_pill_button(
            help_row,
            text=" History",
            image=self._icon("history", "#E8ECF4", 14),
            compound="left",
            fill_color="#1D2330",
            hover_color="#0071E2",
            border_color="#24B4FB",
            text_color="#E8ECF4",
            corner_radius=12,
            height=36,
            command=self._handle_open_history
        )
        self.btn_panel_history.pack(side="left")

    # =========================================================================
    # BOTTOM ACTION DOCK (Responsive 1x4 or 2x2 Tactile & Pill Buttons)
    # =========================================================================

    def _build_action_dock(self):
        dock = ctk.CTkFrame(
            self,
            fg_color="#171A21",
            corner_radius=10,
            border_width=1,
            border_color="#343B49"
        )
        dock.grid(row=2, column=0, sticky="ew", padx=12, pady=(6, 12))
        self._action_dock = dock

        self._start_wrap, self.btn_start = make_tactile_3d_button(
            dock,
            text=" START",
            image=self._icon("play", "#FFFFFF", 15),
            compound="left",
            face_color="#1899D6",
            hover_color="#1CB0F6",
            lip_color="#1175A6",
            text_color="#FFFFFF",
            corner_radius=14,
            height=42,
            width=0,
            command=self._on_start
        )

        self.btn_pause = make_pill_button(
            dock,
            text=" Pause",
            image=self._icon("pause", "#E8ECF4", 14),
            compound="left",
            fill_color="#222733",
            hover_color="#0071E2",
            border_color="#343B49",
            text_color="#E8ECF4",
            corner_radius=12,
            border_width=2,
            height=40,
            width=0,
            state="disabled",
            command=self._on_pause
        )

        self._resume_wrap, self.btn_resume = make_tactile_3d_button(
            dock,
            text=" Resume",
            image=self._icon("resume", "#FFFFFF", 14),
            compound="left",
            face_color="#1899D6",
            hover_color="#1CB0F6",
            lip_color="#1175A6",
            text_color="#E8ECF4",
            corner_radius=14,
            height=42,
            width=0,
            state="disabled",
            command=self._on_resume
        )

        self.btn_stop = make_pill_button(
            dock,
            text=" Stop",
            image=self._icon("stop", "#EF5350", 14),
            compound="left",
            fill_color="#2D1D21",
            hover_color="#993232",
            border_color="#EF5350",
            text_color="#EF5350",
            corner_radius=12,
            border_width=2,
            height=40,
            width=0,
            state="disabled",
            command=self._on_stop
        )

        self._dock_compact = None

        def _reflow_dock(event=None):
            try:
                dw = dock.winfo_width()
                if dw < 100:
                    return
                compact = (dw < 420)
                if compact == self._dock_compact:
                    return
                self._dock_compact = compact
                for w in (self._start_wrap, self.btn_pause, self._resume_wrap, self.btn_stop):
                    w.grid_forget()
                if compact:
                    for col in range(4):
                        dock.grid_columnconfigure(col, weight=0, uniform="")
                    dock.grid_columnconfigure(0, weight=1, uniform="d2")
                    dock.grid_columnconfigure(1, weight=1, uniform="d2")
                    self._start_wrap.grid(row=0, column=0, sticky="ew", padx=(8, 4), pady=(8, 4))
                    self.btn_pause.grid(row=0, column=1, sticky="ew", padx=(4, 8), pady=(8, 4))
                    self._resume_wrap.grid(row=1, column=0, sticky="ew", padx=(8, 4), pady=(4, 8))
                    self.btn_stop.grid(row=1, column=1, sticky="ew", padx=(4, 8), pady=(4, 8))
                else:
                    for col in range(4):
                        dock.grid_columnconfigure(col, weight=1, uniform="d4")
                    dock.grid_columnconfigure(0, weight=2, uniform="")
                    self._start_wrap.grid(row=0, column=0, sticky="ew", padx=(8, 4), pady=8)
                    self.btn_pause.grid(row=0, column=1, sticky="ew", padx=4, pady=8)
                    self._resume_wrap.grid(row=0, column=2, sticky="ew", padx=4, pady=8)
                    self.btn_stop.grid(row=0, column=3, sticky="ew", padx=(4, 8), pady=8)
            except Exception:
                pass

        dock.bind("<Configure>", _reflow_dock, add="+")
        self._safe_after(20, _reflow_dock)

    # =========================================================================
    # INTERACTION & LIVE SYNC HELPERS
    # =========================================================================

    def _highlight_speed_preset(self, speed_val: float):
        for p, btn in self._speed_preset_btns.items():
            if abs(p - speed_val) < 0.05:
                btn.configure(fg_color="#4F8CFF", border_color="#4F8CFF", text_color="#FFFFFF")
            else:
                btn.configure(fg_color="#272D39", border_color="#343B49", text_color="#E8ECF4")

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
            m_min_l, m_max_l = 4, 7

        try:
            demo_min_s = max(1, int(self.ent_demo_min_s.get().strip()))
            demo_max_s = max(demo_min_s, int(self.ent_demo_max_s.get().strip()))
        except (ValueError, AttributeError):
            demo_min_s, demo_max_s = 2, 33

        m_style = self._STYLE_KEY_MAP.get(self.opt_mouse_style.get(), "mixed") if hasattr(self, "opt_mouse_style") else "mixed"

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
        try:
            font_size = max(10, min(32, int(self.ent_font_size.get().strip())))
        except (ValueError, AttributeError):
            font_size = 15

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
            "natural_style": m_style,
            "demo_min_seconds": demo_min_s,
            "demo_max_seconds": demo_max_s,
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
        merged["editor"] = {"indent_width": indent_spaces, "font_size": font_size}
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

    def _set_font_size_value(self, size: int):
        clamped = max(10, min(32, int(size)))
        if hasattr(self, "ent_font_size"):
            self.ent_font_size.delete(0, "end")
            self.ent_font_size.insert(0, str(clamped))
        self._on_any_setting_changed()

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

            fs = max(10, min(32, int(cfg.get("editor", {}).get("font_size", 15))))
            if hasattr(self, "ent_font_size"):
                self.ent_font_size.delete(0, "end")
                self.ent_font_size.insert(0, str(fs))
        finally:
            self._loading_ui = False

    def _handle_open_guide(self):
        if self._on_open_guide_cb:
            self._on_open_guide_cb()

    def _handle_open_history(self):
        if self._on_open_history_cb:
            self._on_open_history_cb()

    def _handle_test_mouse_move(self):
        self._safe_update_test_mouse_btn(text=" Moving naturally...", state="disabled", fg_color="#3B7BE8")

        def worker():
            try:
                from automation.mouse_controller import mouse_ctrl
                mouse_ctrl.natural_line_mouse_move()
            except Exception:
                pass
            if getattr(self, "_is_destroyed", False):
                return
            self._safe_after(0, lambda: self._safe_update_test_mouse_btn(
                text=" Natural Move Complete!", image=self._icon("checkpoint_ok", "#FFFFFF", 14), state="normal", fg_color="#22C55E"
            ))
            self._safe_after(2000, lambda: self._safe_update_test_mouse_btn(
                text=" Test Natural Mouse Movement", image=self._icon("play", "#FFFFFF", 14), fg_color="#4F8CFF"
            ))

        threading.Thread(target=worker, daemon=True).start()

    def _get_demo_gap_bounds(self):
        try:
            mn = max(1, int(self.ent_demo_min_s.get().strip()))
            mx = max(mn, int(self.ent_demo_max_s.get().strip()))
            return mn, mx
        except Exception:
            return 2, 33

    def _handle_toggle_demo_mouse(self):
        if getattr(self, "_demo_running", False):
            self._stop_demo_mouse()
        else:
            self._start_demo_mouse()

    def _start_demo_mouse(self):
        if getattr(self, "_demo_running", False):
            return
        self._demo_running = True
        self._demo_stop_event.clear()
        try:
            self.btn_demo_mouse.configure(
                text=" Stop Demo",
                image=self._icon("stop", "#FFFFFF", 14),
                fg_color="#D94343",
                hover_color="#EF5350"
            )
            if hasattr(self, "_demo_wrap"):
                self._demo_wrap.configure(fg_color="#8C2323")
        except Exception:
            pass

        def _update_demo_lbl(msg: str, col: str = "#36CFC9"):
            if getattr(self, "_is_destroyed", False):
                return
            try:
                if hasattr(self, "lbl_demo_status") and self.lbl_demo_status.winfo_exists():
                    self.lbl_demo_status.configure(text=msg, text_color=col)
            except Exception:
                pass

        def _worker():
            import random
            from automation.mouse_controller import mouse_ctrl
            styles = list(mouse_ctrl.NATURAL_STYLES)
            while not self._demo_stop_event.is_set() and not getattr(self, "_is_destroyed", False):
                selected = self._STYLE_KEY_MAP.get(self.opt_mouse_style.get(), "mixed") if hasattr(self, "opt_mouse_style") else "mixed"
                chosen = selected if selected in styles else random.choice(styles)
                self._safe_after(0, lambda c=chosen: _update_demo_lbl(f"Moving cursor naturally ({c})...", "#36CFC9"))
                try:
                    mouse_ctrl.human_move_random(min_duration=0.35, max_duration=1.15, min_length=90, max_length=520, style=chosen)
                except Exception:
                    pass
                if self._demo_stop_event.is_set() or getattr(self, "_is_destroyed", False):
                    break
                mn_s, mx_s = self._get_demo_gap_bounds()
                gap_s = random.randint(mn_s, mx_s)
                for rem in range(gap_s, 0, -1):
                    if self._demo_stop_event.is_set() or getattr(self, "_is_destroyed", False):
                        break
                    self._safe_after(0, lambda r=rem: _update_demo_lbl(f"Next random natural move in {r}s...", "#F5B942"))
                    self._demo_stop_event.wait(1.0)

            self._demo_running = False
            if not getattr(self, "_is_destroyed", False):
                self._safe_after(0, self._reset_demo_button_ui)

        threading.Thread(target=_worker, daemon=True, name="DeskPilot-MouseDemo").start()

    def _stop_demo_mouse(self):
        self._demo_stop_event.set()
        self._demo_running = False
        self._reset_demo_button_ui()

    def _reset_demo_button_ui(self):
        if getattr(self, "_is_destroyed", False):
            return
        try:
            if hasattr(self, "btn_demo_mouse") and self.btn_demo_mouse.winfo_exists():
                self.btn_demo_mouse.configure(
                    text=" Start Continuous Demo",
                    image=self._icon("play", "#FFFFFF", 14),
                    fg_color="#1899D6",
                    hover_color="#1CB0F6"
                )
            if hasattr(self, "_demo_wrap") and self._demo_wrap.winfo_exists():
                self._demo_wrap.configure(fg_color="#1175A6")
            if hasattr(self, "lbl_demo_status") and self.lbl_demo_status.winfo_exists():
                self.lbl_demo_status.configure(text="Demo stopped • Ready", text_color="#A4ADBD")
        except Exception:
            pass

    def destroy(self):
        self._demo_stop_event.set()
        self._demo_running = False
        self._is_destroyed = True
        super().destroy()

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
            self.ent_mouse_min_lines.insert(0, "4")
            self.ent_mouse_max_lines.delete(0, "end")
            self.ent_mouse_max_lines.insert(0, "7")
            self.opt_mouse_profile.set("Curved (Human Bezier)")
            if hasattr(self, "opt_mouse_style"):
                self.opt_mouse_style.set("Mixed Natural (All)")
            if hasattr(self, "ent_demo_min_s"):
                self.ent_demo_min_s.delete(0, "end")
                self.ent_demo_min_s.insert(0, "2")
            if hasattr(self, "ent_demo_max_s"):
                self.ent_demo_max_s.delete(0, "end")
                self.ent_demo_max_s.insert(0, "33")
            self.ent_mouse_x.delete(0, "end")
            self.ent_mouse_x.insert(0, "600")
            self.ent_mouse_y.delete(0, "end")
            self.ent_mouse_y.insert(0, "450")
            self._set_countdown_value(3)
            self.chk_failsafe.select()
            self.opt_indent.set("4 spaces")
            if hasattr(self, "ent_font_size"):
                self.ent_font_size.delete(0, "end")
                self.ent_font_size.insert(0, "15")
            self.chk_chime.select()
            self.chk_autoscroll.select()
        finally:
            self._loading_ui = False
        self._commit_changes()
        logger.info("SETTINGS", "Reset inline preferences to factory defaults.")
