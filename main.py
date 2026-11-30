"""
DeskPilot – Minimal Code Typing Automation Redesign
A streamlined, lightweight desktop automation application with a single code editor
and basic controls to type the entered code into the selected target application
using exact character-by-character typing and natural human-like mouse movement.
"""

import sys
import ctypes
import time
import math
import queue
import threading
import tkinter as tk
from pathlib import Path
from typing import Optional, Any, Callable, Dict, Tuple
from tkinter import filedialog, messagebox
import customtkinter as ctk

# Ensure Windows taskbar pins/shows DeskPilot's custom DJ icon instead of Python's default icon
if sys.platform == "win32":
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("DeskPilot.Automation.App.1")
    except Exception:
        pass

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import load_config, save_config, APP_VERSION, SEQUENCES_DIR
from utils.logger import logger
from utils.storage import create_sample_sequences_if_empty
from utils.history_manager import history_manager
from automation.safety import safety
from automation.sequence_executor import executor, ExecutionState
from automation.keyboard_controller import keyboard_ctrl
from automation.mouse_controller import mouse_ctrl
from automation.hotkey_manager import HotkeyManager
from automation.input_dispatcher import input_dispatcher

# Core IDE Editor, Inline Settings Panel, Dialogs & Icons
from ui.ide_editor import IDECodeEditor
from ui.settings_panel import InlineSettingsPanel
from ui.settings_dialog import SettingsDialog
from ui.history_dialog import HistoryDialog
from ui.guide_dialog import HowToUseDialog
from ui.tooltip import attach_tooltip
from ui.button_styles import make_pill_button, make_tactile_3d_button
from ui.icons import get_icon, get_app_logo_image, get_window_photo_icon, get_app_ico_path


class _ModeSyncProxy:
    """Adapter preserving opt_mode.get()/set() API while enforcing Dynamic Character Difficulty."""
    def __init__(self, app: "DeskPilotApp"):
        self._app = app

    def get(self) -> str:
        return "Difficulty-Based"

    def set(self, val: str):
        if hasattr(self._app, "panel_settings"):
            self._app.panel_settings.mode_var.set("Difficulty-Based")
            self._app.panel_settings._on_any_setting_changed()


class _SpeedSyncProxy:
    """Adapter preserving opt_speed.get()/set()/cget() API while synced to InlineSettingsPanel."""
    def __init__(self, app: "DeskPilotApp"):
        self._app = app
        self._values = ["3 CPS", "1 CPS", "1.5 CPS", "2 CPS", "2.5 CPS", "3.5 CPS", "5 CPS", "Custom..."]

    def get(self) -> str:
        if hasattr(self._app, "panel_settings"):
            try:
                val = float(self._app.panel_settings.ent_speed.get().strip())
                return f"{int(val)} CPS" if val.is_integer() else f"{val:.1f} CPS"
            except Exception:
                pass
        return "3 CPS"

    def set(self, val: str):
        if hasattr(self._app, "panel_settings"):
            try:
                cps = float(str(val).split()[0])
                self._app.panel_settings._set_speed_value(cps)
            except Exception:
                pass

    def cget(self, key: str):
        return list(self._values) if key == "values" else None

    def configure(self, **kwargs):
        if "values" in kwargs:
            self._values = list(kwargs["values"])


class _CountdownSyncProxy:
    """Adapter preserving opt_countdown.get()/set()/cget() API while synced to InlineSettingsPanel."""
    def __init__(self, app: "DeskPilotApp"):
        self._app = app
        self._values = ["3s", "0s (Instant)", "1s", "2s", "5s", "10s", "Custom..."]
        self._override_str: Optional[str] = None

    def get(self) -> str:
        if hasattr(self._app, "panel_settings"):
            try:
                secs = max(0, int(self._app.panel_settings.ent_countdown.get().strip()))
                return f"{secs}s" if secs > 0 else "0s (Instant)"
            except Exception:
                pass
        return self._override_str or "3s"

    def set(self, val: str):
        s = str(val)
        self._override_str = s
        if hasattr(self._app, "panel_settings"):
            try:
                if "instant" in s.lower() or s.startswith("0"):
                    secs = 0
                else:
                    secs = max(0, int(s.split()[0].replace("s", "")))
                self._app.panel_settings._set_countdown_value(secs)
            except Exception:
                pass

    def cget(self, key: str):
        return list(self._values) if key == "values" else None

    def configure(self, **kwargs):
        if "values" in kwargs:
            self._values = list(kwargs["values"])


class DeskPilotApp(ctk.CTk):
    """
    DeskPilot Minimal Code Typing Automation Application.
    Provides:
      - Top Toolbar: New, Open, Save (F9), Checkpoint (F10), Estimated Time,
        Start (F5), Pause (F6), Resume (F7), Stop (F8), Target App, Speed, and Mouse Move.
      - Main Workspace: One large code editor occupying almost the entire window.
      - Bottom Status Bar: Execution status, Line number, Progress, and Remaining time.
    """

    def __init__(self):
        super().__init__()

        # Load persistent configuration
        self.config_data = load_config()
        self._ui_actions: queue.Queue = queue.Queue()
        self._closing = False
        self.hotkey_manager = HotkeyManager()

        # Appearance configuration
        app_cfg = self.config_data.get("appearance", {})
        ctk.set_appearance_mode(app_cfg.get("theme", "Dark"))
        ctk.set_default_color_theme(app_cfg.get("color_theme", "blue"))

        # Window properties & balanced professional charcoal slate theme
        self.title("DeskPilot")
        self.configure(fg_color="#111318")
        width = max(1200, app_cfg.get("window_width", 1280))
        height = max(740, app_cfg.get("window_height", 780))
        self.geometry(f"{width}x{height}")
        self.minsize(680, 540)
        self._apply_app_icons()

        # Safety setup
        safety_cfg = self.config_data.get("safety", {})
        safety.set_failsafe(safety_cfg.get("failsafe", True))

        # Checkpoint & Continue-from-Stopped state
        self.checkpoint_char_index: Optional[int] = None
        self.checkpoint_line: Optional[int] = None
        self.last_stopped_char_index: Optional[int] = None
        self.last_stopped_line: Optional[int] = None
        self._active_file_saved: bool = False
        self._draft_save_after_id: Optional[str] = None
        self._clock_refresh_after_id: Optional[str] = None

        # Live telemetry tracking
        self._typing_start_time: float = 0.0
        self._last_typed_index: int = 0
        self._last_typed_line: int = 1
        self._total_chars: int = 0
        self._total_lines: int = 1
        self._cached_est_remaining: str = "00:00:00"
        self._last_estimate_calc_time: float = 0.0

        # Random rest pause, upto-Nhr target window & auto-pause/auto-resume focus guard options
        self._random_pause_enabled: bool = bool(self.config_data.get("random_pause", {}).get("enabled", True))
        try:
            self._upto_hours: float = max(0.5, min(168.0, float(self.config_data.get("typing", {}).get("upto_hours", 10))))
        except (TypeError, ValueError):
            self._upto_hours = 10.0
        self._auto_pause_enabled: bool = bool(safety_cfg.get("auto_pause_unfocused", True))
        self._auto_paused_by_guard: bool = False
        self._auto_pause_after_id: Optional[str] = None

        # Seed sample sequences if needed
        create_sample_sequences_if_empty()

        # Grid configuration:
        # Row 0: Top Toolbar (weight 0)
        # Row 1: Code Editor Workspace (weight 1 - occupies almost entire window)
        # Row 2: Bottom Status Bar (weight 0)
        self.grid_rowconfigure(0, weight=0)
        self.grid_rowconfigure(1, weight=1)
        self.grid_rowconfigure(2, weight=0)
        self.grid_columnconfigure(0, weight=1)

        # Construct UI (Main workspace creates inline SettingsPanel + execution dock,
        # so build workspace first or link references right after!)
        self._settings_panel_visible = True
        self._create_top_toolbar()
        self._create_main_workspace()
        self._create_status_bar()
        self._reflow_navbar()

        # Wire up executor callbacks
        self._setup_executor_listeners()

        # Restore last active code session (saved or unsaved pasted code + stopped line highlight), else load demo
        self._restore_initial_session()

        # Update initial estimated time & wall-clock finish time
        self._update_estimated_time()
        self._schedule_clock_refresh()

        # Register hotkeys (F5–F10 + global/window bindings)
        self._register_global_hotkeys()
        self._bind_local_hotkeys()

        # UI action pump (60 FPS smooth responsive polling) & Auto-Pause foreground window guard
        self._ui_drain_after_id = self.after(16, self._drain_ui_actions)
        self._auto_pause_after_id = self.after(250, self._poll_auto_pause_guard)

        # Clean shutdown protocol
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        logger.info("SYSTEM", f"DeskPilot v{APP_VERSION} initialized. Default typing speed: 3 chars/sec.")

    def _apply_win32_taskbar_icon(self, ico_path: str):
        """Force Windows DWM top-level HWND & Taskbar icon via WM_SETICON + LoadImageW."""
        if sys.platform != "win32" or getattr(self, "_closing", False):
            return
        try:
            if not self.winfo_exists():
                return
            user32 = ctypes.windll.user32
            IMAGE_ICON = 1
            LR_LOADFROMFILE = 0x00000010
            LR_DEFAULTSIZE = 0x00000040
            WM_SETICON = 0x0080
            ICON_SMALL = 0
            ICON_BIG = 1
            GA_ROOT = 2

            hicon_big = user32.LoadImageW(None, ico_path, IMAGE_ICON, 48, 48, LR_LOADFROMFILE)
            if not hicon_big:
                hicon_big = user32.LoadImageW(None, ico_path, IMAGE_ICON, 0, 0, LR_LOADFROMFILE | LR_DEFAULTSIZE)
            hicon_small = user32.LoadImageW(None, ico_path, IMAGE_ICON, 16, 16, LR_LOADFROMFILE)

            inner_hwnd = self.winfo_id()
            root_hwnd = user32.GetAncestor(inner_hwnd, GA_ROOT) or inner_hwnd
            for target_hwnd in {inner_hwnd, root_hwnd}:
                if target_hwnd:
                    if hicon_small:
                        user32.SendMessageW(target_hwnd, WM_SETICON, ICON_SMALL, hicon_small)
                    if hicon_big:
                        user32.SendMessageW(target_hwnd, WM_SETICON, ICON_BIG, hicon_big)
        except Exception:
            pass

    def _apply_app_icons(self):
        """Apply bundled Windows .ico (photos.ico) on titlebar & taskbar and prevent CTk override."""
        try:
            # Prevent CustomTkinter's internal 200ms callback from replacing our custom .ico
            self._iconbitmap_method_called = True
            ico_path = get_app_ico_path()
            self._app_photo_icon = get_window_photo_icon(master=self)
            self.iconphoto(True, self._app_photo_icon)
            if ico_path:
                self.iconbitmap(default=ico_path)
                self.iconbitmap(ico_path)
                self.after(40, lambda p=ico_path: self._reapply_icons_safe(p))
                self.after(260, lambda p=ico_path: self._reapply_icons_safe(p))
                self.after(600, lambda p=ico_path: self._reapply_icons_safe(p))
        except Exception:
            pass

    def _reapply_icons_safe(self, ico_path: str):
        if getattr(self, "_closing", False):
            return
        try:
            if not self.winfo_exists():
                return
            self._iconbitmap_method_called = True
            self.iconbitmap(ico_path)
            self.iconphoto(True, self._app_photo_icon)
            self._apply_win32_taskbar_icon(ico_path)
        except Exception:
            pass

    def _restore_initial_session(self):
        """Auto-restore last active code session (even unsaved pasted code) and last stopped line."""
        restored = history_manager.get_active_session()
        if restored and restored.get("code"):
            try:
                code = restored["code"]
                fname = restored.get("filename", "untitled.py")
                lang = restored.get("language", "Python")
                self._active_file_saved = bool(restored.get("saved", False))
                self.panel_editor.set_code(code, fname, lang)

                stopped_idx = int(restored.get("last_stopped_char_index") or 0)
                stopped_ln = restored.get("last_stopped_line")
                if 0 < stopped_idx < len(code):
                    self.last_stopped_char_index = stopped_idx
                    self.last_stopped_line = int(stopped_ln) if stopped_ln else (code[:stopped_idx].count("\n") + 1)
                    self.panel_editor.set_stopped_line(self.last_stopped_line)
                    self._refresh_continue_button()
                    self.lbl_sb_status.configure(
                        text=f" Restored {fname} • Last stopped at Line {self.last_stopped_line}",
                        image=self._icon("dot", "#F5B942", 12),
                        text_color="#F5B942"
                    )
                logger.info("SYSTEM", f"Restored previous code session '{fname}' ({len(code)} chars).")
                return
            except Exception as e:
                logger.warning("SYSTEM", f"Could not restore previous session: {e}")

        user_demo_file = SEQUENCES_DIR / "demo"
        if user_demo_file.is_file():
            try:
                user_code = user_demo_file.read_text(encoding="utf-8")
                self.panel_editor.set_code(user_code, "demo.py", "Python")
                logger.info("SYSTEM", f"Loaded code from {user_demo_file.name} ({len(user_code)} chars).")
            except Exception as e:
                logger.warning("SYSTEM", f"Could not auto-load sequences/demo: {e}")

    # =========================================================================
    # 1. TOP TOOLBAR WITH FLEX WRAP
    # =========================================================================

    def _is_difficulty_mode(self) -> bool:
        """Dynamic Character Difficulty is the exclusive timing cadence mode in DeskPilot UI."""
        return True


    def _icon(self, name: str, color: str = "#A4ADBD", size: int = 15):
        return get_icon(name, color, size, master=self)

    def _create_top_toolbar(self):
        """Build the readable, responsive flex-wrapping top toolbar."""
        self.toolbar = ctk.CTkFrame(
            self,
            corner_radius=0,
            fg_color="#1C2029",
            border_width=1,
            border_color="#343B49",
            height=52
        )
        self.toolbar.grid(row=0, column=0, sticky="ew")
        self.toolbar.grid_propagate(False)
        self.toolbar.pack_propagate(False)

        # Granular decks for clean flex-wrapping without left/right collapse
        self.brand_deck = ctk.CTkFrame(self.toolbar, fg_color="transparent")
        self.file_deck = ctk.CTkFrame(self.toolbar, fg_color="transparent")
        self.checkpoint_deck = ctk.CTkFrame(self.toolbar, fg_color="transparent")
        self.est_deck = ctk.CTkFrame(self.toolbar, fg_color="transparent")
        self.hotkeys_deck = ctk.CTkFrame(self.toolbar, fg_color="transparent")
        self.util_deck = ctk.CTkFrame(self.toolbar, fg_color="transparent")
        self.selectors_deck = self.util_deck
        self.right_deck = self.util_deck

        # --- 1. Brand Deck (DJ Emblem + Title) ---
        ctk.CTkLabel(
            self.brand_deck,
            text="",
            image=get_app_logo_image(24, master=self)
        ).pack(side="left", padx=(0, 6), pady=2)

        ctk.CTkLabel(
            self.brand_deck,
            text="DeskPilot",
            font=ctk.CTkFont(family="Segoe UI", size=16, weight="bold"),
            text_color="#E8ECF4"
        ).pack(side="left", padx=(0, 2))

        # --- 2. File Deck (Function-based colors: New=Indigo, Open=Sky, Save=Primary Cobalt, History=Teal) ---
        nav_btn_font = ctk.CTkFont(family="Segoe UI", size=11, weight="bold")
        self.btn_new = make_pill_button(
            self.file_deck,
            text=" New",
            image=self._icon("new_file", "#8DA4FF", 13),
            compound="left",
            font=nav_btn_font,
            fill_color="#1E2538",
            hover_color="#2A3552",
            border_color="#5C7CFA",
            text_color="#E8ECF4",
            width=54,
            height=34,
            corner_radius=12,
            border_width=2,
            command=self._handle_new_file
        )
        self.btn_new.pack(side="left", padx=(0, 2))

        self.btn_open = make_pill_button(
            self.file_deck,
            text=" Open",
            image=self._icon("open_file", "#38BDF8", 13),
            compound="left",
            font=nav_btn_font,
            fill_color="#16283B",
            hover_color="#1E3A56",
            border_color="#38BDF8",
            text_color="#E0F2FE",
            width=58,
            height=34,
            corner_radius=12,
            border_width=2,
            command=self._handle_open_file
        )
        self.btn_open.pack(side="left", padx=2)

        self.btn_save = make_pill_button(
            self.file_deck,
            text=" Save",
            image=self._icon("save_file", "#FFFFFF", 13),
            compound="left",
            font=nav_btn_font,
            fill_color="#0EA5E9",
            hover_color="#0284C7",
            border_color="#38BDF8",
            text_color="#FFFFFF",
            width=54,
            height=34,
            corner_radius=12,
            border_width=2,
            command=self._handle_save_file
        )
        self.btn_save.pack(side="left", padx=2)

        self.btn_history = make_pill_button(
            self.file_deck,
            text=" History",
            image=self._icon("history", "#2DD4BF", 13),
            compound="left",
            font=nav_btn_font,
            fill_color="#132A2E",
            hover_color="#1B3C42",
            border_color="#2DD4BF",
            text_color="#CCFBF1",
            width=66,
            height=34,
            corner_radius=12,
            border_width=2,
            command=self._handle_open_history
        )
        self.btn_history.pack(side="left", padx=(2, 0))

        # --- 3. Continue Stopped Deck (Mark button removed; auto-tracks last stopped line) ---
        self._continue_wrap, self.btn_continue_stopped = make_tactile_3d_button(
            self.checkpoint_deck,
            text=" Continue",
            image=self._icon("continue", "#A4ADBD", 12),
            compound="left",
            font=nav_btn_font,
            face_color="#272D39",
            hover_color="#323947",
            lip_color="#161A22",
            text_color="#A4ADBD",
            width=80,
            height=34,
            corner_radius=12,
            state="disabled",
            command=self._handle_continue_stopped
        )
        self._continue_wrap.pack(side="left", padx=(2, 0))

        # --- 4. Unified Estimated Time Capsule: [🕒 est: hh mm | upto] [10] [hr Today/Tmrw hh mm AM/PM] ---
        self.est_capsule = ctk.CTkFrame(
            self.est_deck,
            fg_color="#152232",
            corner_radius=12,
            border_width=2,
            border_color="#38BDF8",
            height=34
        )
        self.est_capsule.pack(side="left")

        self.btn_est_prefix = ctk.CTkButton(
            self.est_capsule,
            text=" est: 00h 00m | upto",
            image=self._icon("clock", "#36CFC9", 13),
            compound="left",
            font=ctk.CTkFont(family="Consolas", size=11, weight="bold"),
            fg_color="transparent",
            hover_color="#1D3047",
            text_color="#E8ECF4",
            border_width=0,
            corner_radius=8,
            width=0,
            height=26,
            cursor="hand2",
            command=self._handle_calc_time
        )
        self.btn_est_prefix.pack(side="left", padx=(4, 2), pady=3)

        self.ent_upto_hours = ctk.CTkEntry(
            self.est_capsule,
            width=32,
            height=24,
            fg_color="#0D1522",
            border_width=1,
            border_color="#2A4A6F",
            text_color="#38BDF8",
            font=ctk.CTkFont(family="Consolas", size=11, weight="bold"),
            justify="center"
        )
        hr_init = f"{int(self._upto_hours)}" if float(self._upto_hours).is_integer() else f"{self._upto_hours:g}"
        self.ent_upto_hours.insert(0, hr_init)
        self.ent_upto_hours.pack(side="left", padx=2, pady=4)
        self.ent_upto_hours.bind("<KeyRelease>", lambda _e: self._on_upto_hours_changed(commit=False))
        self.ent_upto_hours.bind("<Return>", lambda _e: self._on_upto_hours_changed(commit=True))
        self.ent_upto_hours.bind("<FocusOut>", lambda _e: self._on_upto_hours_changed(commit=True))

        self.btn_est_time = ctk.CTkButton(
            self.est_capsule,
            text="hr --:--",
            font=ctk.CTkFont(family="Consolas", size=11, weight="bold"),
            fg_color="transparent",
            hover_color="#1D3047",
            text_color="#E8ECF4",
            border_width=0,
            corner_radius=8,
            width=0,
            height=26,
            cursor="hand2",
            command=self._handle_calc_time
        )
        self.btn_est_time.pack(side="left", padx=(1, 5), pady=3)

        # --- 5. Hotkeys Pill Deck ---
        hotkey_pills = []
        for hk_label, hk_key, hk_desc in [
            ("Start", "F5", "Start typing automation (global shortcut F5)"),
            ("Pause", "F6", "Pause typing at current character (global shortcut F6)"),
            ("Stop", "F8", "Stop typing safely & save stopped line (global shortcut F8)"),
        ]:
            pill = ctk.CTkFrame(
                self.hotkeys_deck,
                fg_color="#222733",
                corner_radius=8,
                border_width=1,
                border_color="#343B49",
                height=30
            )
            pill.pack(side="left", padx=2)
            ctk.CTkLabel(
                pill,
                text=hk_label,
                font=ctk.CTkFont(family="Segoe UI", size=11),
                text_color="#A4ADBD"
            ).pack(side="left", padx=(5, 2), pady=2)
            ctk.CTkLabel(
                pill,
                text=hk_key,
                font=ctk.CTkFont(family="Consolas", size=11, weight="bold"),
                fg_color="#272D39",
                text_color="#E8ECF4",
                corner_radius=4,
                padx=4,
                pady=1
            ).pack(side="left", padx=(0, 5), pady=2)
            hotkey_pills.append((pill, hk_desc))

        # --- 6. Utilities (Rest + Auto Pause/Resume Guard), Guide & Settings Toggle Deck ---
        self.btn_rest_pause = make_pill_button(
            self.util_deck,
            text=" Rest: ON" if self._random_pause_enabled else " Rest: OFF",
            image=self._icon("coffee", "#22C55E" if self._random_pause_enabled else "#A4ADBD", 13),
            compound="left",
            font=nav_btn_font,
            width=72,
            height=34,
            corner_radius=12,
            border_width=2,
            fill_color="#162B22" if self._random_pause_enabled else "#222733",
            hover_color="#1E3D2F" if self._random_pause_enabled else "#2D3445",
            text_color="#22C55E" if self._random_pause_enabled else "#A4ADBD",
            border_color="#22C55E" if self._random_pause_enabled else "#343B49",
            command=self._handle_toggle_rest_pause
        )
        self.btn_rest_pause.pack(side="left", padx=(0, 2))

        self.btn_auto_pause = make_pill_button(
            self.util_deck,
            text=" Auto Pause/Resume: ON" if self._auto_pause_enabled else " Auto Pause/Resume: OFF",
            image=self._icon("shield", "#C4B5FD" if self._auto_pause_enabled else "#A4ADBD", 13),
            compound="left",
            font=nav_btn_font,
            width=0,
            height=34,
            corner_radius=12,
            border_width=2,
            fill_color="#231D3A" if self._auto_pause_enabled else "#222733",
            hover_color="#2F274F" if self._auto_pause_enabled else "#2D3445",
            text_color="#C4B5FD" if self._auto_pause_enabled else "#A4ADBD",
            border_color="#A78BFA" if self._auto_pause_enabled else "#343B49",
            command=self._handle_toggle_auto_pause
        )
        self.btn_auto_pause.pack(side="left", padx=(0, 2), ipadx=2)

        self.btn_guide = make_pill_button(
            self.util_deck,
            text=" Guide",
            image=self._icon("help", "#A5B4FC", 13),
            compound="left",
            font=nav_btn_font,
            width=62,
            height=34,
            corner_radius=12,
            border_width=2,
            fill_color="#21243B",
            hover_color="#2E3254",
            border_color="#818CF8",
            text_color="#E0E7FF",
            command=self._handle_open_guide
        )
        self.btn_guide.pack(side="left", padx=(0, 2))

        self.btn_settings = make_pill_button(
            self.util_deck,
            text=" Settings",
            image=self._icon("settings", "#FFFFFF", 13),
            compound="left",
            font=nav_btn_font,
            width=74,
            height=34,
            corner_radius=12,
            border_width=2,
            fill_color="#2B3344",
            hover_color="#394359",
            border_color="#4F8CFF",
            text_color="#FFFFFF",
            command=self._handle_toggle_settings_panel
        )
        self.btn_settings.pack(side="left")

        # Attach clear descriptive hover tooltips to every header button & control
        attach_tooltip(self.btn_new, "New Script — Clear editor and create a blank code draft")
        attach_tooltip(self.btn_open, "Open File — Load code from disk smoothly without UI freeze")
        attach_tooltip(self.btn_save, "Save File (F9) — Save current code to disk")
        attach_tooltip(self.btn_history, "Code History — Reopen saved or unsaved pasted code & stopped lines")
        attach_tooltip(self.btn_continue_stopped, "Continue Stopped — Start typing right from the last stopped line")
        attach_tooltip(self.btn_est_prefix, "Estimated Total (hh mm) — Click for full Rest ON vs OFF breakdown")
        attach_tooltip(self.btn_est_time, "Estimated Completion (hh mm & upto custom Nhr Today/Tmrw) — Click for full breakdown")
        attach_tooltip(self.ent_upto_hours, "Custom Target Hours — Edit number right after 'upto' (e.g. 6, 8, 10, 12)")
        attach_tooltip(self.btn_rest_pause, "Rest Break Toggle — Enable/disable automatic human rest pauses")
        attach_tooltip(self.btn_auto_pause, "Auto Pause & Auto Resume — Automatically pauses when leaving VS Code/Notepad and resumes automatically once you refocus VS Code or Notepad")
        attach_tooltip(self.btn_guide, "How to Use Guide — Step-by-step animated button guide")
        attach_tooltip(self.btn_settings, "Toggle Settings Panel (Ctrl+,) — Show or collapse right Settings panel")
        for pill_widget, pill_desc in hotkey_pills:
            attach_tooltip(pill_widget, pill_desc)

        # Initial responsive reflow and window configure/map listeners
        self._navbar_reflow_timer = None
        self._deck_cached_sizes = {}
        self.bind("<Configure>", self._on_window_configure)
        self.bind("<Map>", self._on_window_map)

    def _on_window_map(self, event=None):
        """Re-run navbar reflow cleanly when restoring from minimized state."""
        if event is None or event.widget == self:
            if self._navbar_reflow_timer:
                try:
                    self.after_cancel(self._navbar_reflow_timer)
                except Exception:
                    pass
            self._navbar_reflow_timer = self.after(50, self._reflow_navbar)

    def _on_window_configure(self, event):
        """Debounced window configure event ignoring minimized/iconic geometries."""
        if event.widget == self:
            try:
                if self.state() == "iconic" or event.width < 120:
                    return
            except Exception:
                pass
            if self._navbar_reflow_timer:
                try:
                    self.after_cancel(self._navbar_reflow_timer)
                except Exception:
                    pass
            self._navbar_reflow_timer = self.after(30, self._reflow_navbar)

    def _reflow_navbar(self, event=None):
        """DPI-aware pixel-exact flow layout for toolbar decks; immune to minimize/shrink clipping."""
        if getattr(self, "_closing", False) or not hasattr(self, "toolbar") or not self.toolbar.winfo_exists():
            return
        try:
            if self.state() == "iconic":
                return
        except Exception:
            pass

        self.update_idletasks()
        w = self.toolbar.winfo_width()
        if w < 120:
            w = self.winfo_width()
        if w < 120:
            return

        try:
            scale = max(0.5, float(self.toolbar._get_widget_scaling()))
        except Exception:
            scale = 1.0

        decks = [
            self.brand_deck,
            self.file_deck,
            self.checkpoint_deck,
            self.est_deck,
            self.util_deck,
        ]
        # Show duplicate top hotkeys_deck only when ultra-wide (>1680 logical px) so standard desktop stays single-row
        if w >= int(1680 * scale):
            decks.insert(4, self.hotkeys_deck)
        else:
            try:
                self.hotkeys_deck.place_forget()
            except Exception:
                pass

        pad_x = int(6 * scale)
        pad_y = int(6 * scale)
        gap_x = int(4 * scale)
        gap_y = int(6 * scale)
        cur_x = pad_x
        cur_y = pad_y
        row_h = int(34 * scale)

        for d in decks:
            d.update_idletasks()
            dw = max(48, d.winfo_reqwidth())
            dh = max(int(36 * scale), d.winfo_reqheight())

            if cur_x + dw > (w - pad_x) and cur_x > pad_x:
                cur_x = pad_x
                cur_y += row_h + gap_y

            # Convert physical pixels back to unscaled coordinates for CTkFrame.place
            d.place(x=cur_x / scale, y=cur_y / scale)
            cur_x += dw + gap_x
            row_h = max(row_h, dh)

        new_h_px = cur_y + row_h + pad_y
        self.toolbar.configure(height=new_h_px / scale)

        # Keep statusbar shortcut hints from overlapping progress/elapsed when window is narrow
        if hasattr(self, "lbl_sb_shortcuts") and hasattr(self, "lbl_sb_sep_right"):
            try:
                if w < 1040:
                    self.lbl_sb_shortcuts.pack_forget()
                    self.lbl_sb_sep_right.pack_forget()
                else:
                    if not self.lbl_sb_shortcuts.winfo_ismapped():
                        self.lbl_sb_shortcuts.pack(side="right", padx=8)
                        self.lbl_sb_sep_right.pack(side="right", padx=2)
            except Exception:
                pass

    # =========================================================================
    # 2. MAIN WORKSPACE (ADJUSTABLE SPLIT: LEFT CODE EDITOR | RIGHT SETTINGS)
    # =========================================================================

    def _create_main_workspace(self):
        """Create split resizable workspace: Left Code Editor + Right Inline Settings Panel."""
        self.workspace_panes = tk.PanedWindow(
            self,
            orient="horizontal",
            bg="#111318",
            sashwidth=8,
            sashpad=0,
            bd=0,
            relief="flat",
            opaqueresize=True,
            sashcursor="sb_h_double_arrow"
        )
        self.workspace_panes.grid(row=1, column=0, sticky="nsew", padx=8, pady=8)

        self.left_pane_wrap = tk.Frame(self.workspace_panes, bg="#111318", bd=0)
        self.right_pane_wrap = tk.Frame(self.workspace_panes, bg="#111318", bd=0)

        self.panel_editor = IDECodeEditor(
            self.left_pane_wrap,
            on_code_changed=self._on_editor_code_changed,
            on_new_tab=self._handle_new_file,
            on_toggle_expand=self._handle_toggle_settings_panel,
            on_font_size_changed=self._on_editor_font_size_changed
        )
        self.panel_editor.pack(fill="both", expand=True)

        self.panel_settings = InlineSettingsPanel(
            self.right_pane_wrap,
            config_data=self.config_data,
            on_config_changed=self._on_settings_saved,
            on_start=self._handle_start_automation,
            on_pause=self._handle_pause_automation,
            on_resume=self._handle_resume_automation,
            on_stop=self._handle_stop_automation,
            on_open_guide=self._handle_open_guide,
            on_open_history=self._handle_open_history
        )
        self.panel_settings.pack(fill="both", expand=True)

        self.workspace_panes.add(self.left_pane_wrap, minsize=280, stretch="always")
        self.workspace_panes.add(self.right_pane_wrap, minsize=280, stretch="always")
        self.workspace_panes.bind("<ButtonRelease-1>", self._save_sash_ratio)

        # Expose execution controls and synced selector proxies for state updates & tests
        self.btn_start = self.panel_settings.btn_start
        self.btn_pause = self.panel_settings.btn_pause
        self.btn_resume = self.panel_settings.btn_resume
        self.btn_stop = self.panel_settings.btn_stop
        self.opt_target = self.panel_settings.opt_target
        self.opt_mode = _ModeSyncProxy(self)
        self.opt_speed = _SpeedSyncProxy(self)
        self.opt_countdown = _CountdownSyncProxy(self)

        self.after(60, self._restore_sash_position)

    def _restore_sash_position(self):
        """Restore saved left/right split proportion (~58% editor / ~42% settings)."""
        if getattr(self, "_closing", False) or not hasattr(self, "workspace_panes"):
            return
        if not getattr(self, "_settings_panel_visible", True):
            return
        try:
            self.update_idletasks()
            total_w = self.workspace_panes.winfo_width()
            if total_w > 600:
                ratio = float(self.config_data.get("layout", {}).get("editor_ratio", 0.58))
                ratio = max(0.35, min(0.75, ratio))
                self.workspace_panes.sash_place(0, int(total_w * ratio), 0)
        except Exception:
            pass

    def _save_sash_ratio(self, _event=None):
        """Persist split ratio when user drags the adjustable divider."""
        if getattr(self, "_settings_panel_visible", True) or not hasattr(self, "workspace_panes"):
            pass
        else:
            return
        try:
            total_w = self.workspace_panes.winfo_width()
            if total_w > 600:
                x, _ = self.workspace_panes.sash_coord(0)
                ratio = max(0.30, min(0.80, x / total_w))
                self.config_data.setdefault("layout", {})["editor_ratio"] = round(ratio, 3)
                save_config(self.config_data)
        except Exception:
            pass

    def _handle_toggle_settings_panel(self):
        """Show or collapse the inline right-side Settings Panel cleanly."""
        if not hasattr(self, "workspace_panes") or not hasattr(self, "right_pane_wrap"):
            return
        if self._settings_panel_visible:
            self._save_sash_ratio()
            self.workspace_panes.forget(self.right_pane_wrap)
            self._settings_panel_visible = False
            self.btn_settings.configure(fg_color="#222733", border_color="#343B49")
        else:
            self.workspace_panes.add(self.right_pane_wrap, minsize=280, stretch="always")
            self._settings_panel_visible = True
            self.btn_settings.configure(fg_color="#272D39", border_color="#4F8CFF")
            self.after(30, self._restore_sash_position)

    # =========================================================================
    # 3. BOTTOM STATUS BAR
    # =========================================================================

    def _create_status_bar(self):
        """Construct the clean, readable 12px status bar."""
        self.statusbar = ctk.CTkFrame(
            self,
            height=34,
            corner_radius=0,
            fg_color="#1C2029",
            border_width=1,
            border_color="#343B49"
        )
        self.statusbar.grid(row=2, column=0, sticky="ew")
        self.statusbar.grid_propagate(False)

        # Segment 1: Live execution status with indicator dot
        self.lbl_sb_status = ctk.CTkLabel(
            self.statusbar,
            text=" Ready to automate...",
            image=self._icon("dot", "#22C55E", 12),
            compound="left",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color="#E8ECF4"
        )
        self.lbl_sb_status.pack(side="left", padx=(14, 10))

        ctk.CTkLabel(self.statusbar, text="│", font=ctk.CTkFont(size=12), text_color="#343B49").pack(side="left", padx=2)

        # Segment 2: Current line / total lines
        self.lbl_sb_lines = ctk.CTkLabel(
            self.statusbar,
            text="Line: 1 / 1",
            font=ctk.CTkFont(family="Consolas", size=12),
            text_color="#A4ADBD"
        )
        self.lbl_sb_lines.pack(side="left", padx=10)

        ctk.CTkLabel(self.statusbar, text="│", font=ctk.CTkFont(size=12), text_color="#343B49").pack(side="left", padx=2)

        # Segment 3: Typing progress percentage and char count
        self.lbl_sb_progress = ctk.CTkLabel(
            self.statusbar,
            text="Progress: 0.0% (0 / 0 chars)",
            font=ctk.CTkFont(family="Consolas", size=12),
            text_color="#36CFC9"
        )
        self.lbl_sb_progress.pack(side="left", padx=10)

        # Right far pill: DeskPilot version
        ctk.CTkLabel(
            self.statusbar,
            text=f" DeskPilot v{APP_VERSION} ",
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            fg_color="#272D39",
            text_color="#A4ADBD",
            corner_radius=6,
            padx=8,
            pady=2
        ).pack(side="right", padx=(8, 14), pady=4)

        # Shortcut hints with keyboard icon (auto-hidden when narrow to prevent overlap)
        self.lbl_sb_shortcuts = ctk.CTkLabel(
            self.statusbar,
            text=" F5 Start · F6 Pause · F7 Resume · F8 Stop",
            image=self._icon("keyboard", "#A4ADBD", 14),
            compound="left",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color="#A4ADBD"
        )
        self.lbl_sb_shortcuts.pack(side="right", padx=8)

        self.lbl_sb_sep_right = ctk.CTkLabel(self.statusbar, text="│", font=ctk.CTkFont(size=12), text_color="#343B49")
        self.lbl_sb_sep_right.pack(side="right", padx=2)

        # Segment 4: Elapsed timer only (Estimated time stays unified in Top Toolbar)
        self.lbl_sb_time = ctk.CTkLabel(
            self.statusbar,
            text=" Elapsed: 00:00:00",
            image=self._icon("timer", "#36CFC9", 14),
            compound="left",
            font=ctk.CTkFont(family="Consolas", size=12),
            text_color="#E8ECF4"
        )
        self.lbl_sb_time.pack(side="right", padx=10)

    # =========================================================================
    # 4. EXECUTOR TELEMETRY & LISTENERS
    # =========================================================================

    def _setup_executor_listeners(self):
        """Wire execution engine events to thread-safe UI updates."""
        def on_state(state):
            try:
                state_enum = ExecutionState(state)
            except ValueError:
                state_enum = ExecutionState.IDLE
            self._ui_actions.put(lambda: self._update_ui_state(state_enum))

        def on_countdown(secs):
            self._ui_actions.put(lambda: (
                self.lbl_sb_status.configure(
                    text=f" Countdown: {secs}s (Switch to target window)",
                    image=self._icon("dot", "#F5B942", 12),
                    text_color="#F5B942"
                ),
                self.lbl_sb_time.configure(text=" Elapsed: 00:00:00")
            ))

        def on_progress(current_step, total_steps, pct):
            pass

        def on_typing_telemetry(tel):
            if isinstance(tel, dict):
                idx = tel.get("index", 0)
                tot = tel.get("total", getattr(self, "_cached_total_chars", 1))
                ln = tel.get("line", 1)
                col = tel.get("col", 1)
                ch = tel.get("char", "")
                pct = tel.get("pct", 0.0)

                self._last_typed_index = idx
                self._last_typed_line = ln

                # Ultra-fast O(1) remaining time calculation - zero cross-thread GUI calls
                tot_chars = getattr(self, "_cached_total_chars", tot)
                tot_seconds = getattr(self, "_cached_total_seconds", 0)
                remaining_fraction = max(0.0, 1.0 - (idx / max(1, tot_chars)))
                rem_seconds = int(tot_seconds * remaining_fraction)
                rem_h = rem_seconds // 3600
                rem_m = (rem_seconds % 3600) // 60
                rem_s = rem_seconds % 60
                rem_str = f"{rem_h:02d}:{rem_m:02d}:{rem_s:02d}"

                # Calculate elapsed time
                elapsed_sec = int(max(0, time.monotonic() - getattr(self, "_typing_start_time", time.monotonic())))
                el_h = elapsed_sec // 3600
                el_m = (elapsed_sec % 3600) // 60
                el_s = elapsed_sec % 60
                el_str = f"{el_h:02d}:{el_m:02d}:{el_s:02d}"

                cat = tel.get("category", "")
                if tel.get("is_mistake"):
                    m_status = tel.get("status", "Typo -> Erasing one-by-one...")
                    self._ui_actions.put(lambda s=m_status: self.lbl_sb_status.configure(
                        text=f" {s}",
                        image=self._icon("dot", "#F5B942", 12),
                        text_color="#F5B942"
                    ))
                else:
                    self._ui_actions.put(lambda: self._update_live_telemetry(ln, idx, tot, pct, rem_str, el_str, ch, col, cat))

        def on_action_start(idx, action):
            pass

        def on_completed(total_actions, elapsed_time):
            pass

        def on_kb_action(act_text):
            if act_text and "Moving mouse" in act_text:
                self._ui_actions.put(lambda: self.lbl_sb_status.configure(
                    text=f" {act_text}",
                    image=self._icon("dot", "#36CFC9", 12),
                    text_color="#36CFC9"
                ))
            elif act_text and "Rest Pause" in act_text:
                self._ui_actions.put(lambda: self.lbl_sb_status.configure(
                    text=f" {act_text} • [F7 to Skip]",
                    image=self._icon("dot", "#F5B942", 12),
                    text_color="#F5B942"
                ))

        def on_rest_pause_countdown(rem_secs, tot_secs):
            mm = rem_secs // 60
            ss = rem_secs % 60
            self._ui_actions.put(lambda: self.lbl_sb_status.configure(
                text=f" Rest Pause: auto-resuming in {mm:02d}:{ss:02d}... [F7 to Skip]",
                image=self._icon("dot", "#F5B942", 12),
                text_color="#F5B942"
            ))

        executor.on_status_change = on_state
        executor.on_countdown = on_countdown
        executor.on_progress = on_progress
        executor.on_typing_telemetry = on_typing_telemetry
        executor.on_action_start = on_action_start
        executor.on_completed = on_completed
        executor.on_keyboard_action = on_kb_action
        executor.on_rest_pause_countdown = on_rest_pause_countdown

    def _update_live_telemetry(self, line: int, char_idx: int, total_chars: int, pct: float, rem_time: str, el_time: str, ch: str, col: int, cat: str = ""):
        """Update live status bar numbers, character difficulty HUD, and editor pointer."""
        tot_lines = getattr(self, "_cached_total_lines", 0)
        if tot_lines <= 0:
            tot_lines = self.panel_editor.get_code().count("\n") + 1
        tot_chars = max(1, getattr(self, "_cached_total_chars", total_chars))
        tot_secs = getattr(self, "_cached_total_seconds", 0)
        rem_secs = int(tot_secs * max(0.0, 1.0 - (char_idx / tot_chars)))
        from automation.timing_controller import timing_controller
        rem_hm = timing_controller.format_duration_hh_mm(rem_secs)
        upto_suffix = timing_controller.format_upto_finish_suffix(hours=getattr(self, "_upto_hours", 10.0), compact=True)
        if hasattr(self, "btn_est_prefix"):
            self.btn_est_prefix.configure(text=f" est: {rem_hm} | upto")
        self.btn_est_time.configure(text=f"{upto_suffix} ")
        self.lbl_sb_lines.configure(text=f"Line: {line} / {tot_lines}")
        self.lbl_sb_progress.configure(text=f"Progress: {pct:.1f}% ({char_idx} / {total_chars} chars)")
        self.lbl_sb_time.configure(text=f" Elapsed: {el_time}")
        if self._is_difficulty_mode() and cat and executor.get_state() == ExecutionState.RUNNING:
            disp_c = repr(ch)[1:-1] if ch else ""
            self.lbl_sb_status.configure(
                text=f" Typing '{disp_c}' [{cat}]",
                image=self._icon("dot", "#36CFC9", 12),
                text_color="#E8ECF4"
            )
        self.panel_editor.show_typing_pointer(line, col, ch)

    @staticmethod
    def _set_tactile_colors(btn, face: str, hover: str, lip: str, text_color: str = "#FFFFFF", **extra):
        btn.configure(fg_color=face, hover_color=hover, text_color=text_color, **extra)
        wrap = getattr(btn, "_tactile_wrapper", None)
        if wrap is not None:
            try:
                wrap.configure(fg_color=lip)
            except Exception:
                pass

    def _update_ui_state(self, state: ExecutionState):
        """Synchronize action dock buttons and status text based on execution state."""
        if state == ExecutionState.RUNNING:
            self._set_tactile_colors(self.btn_start, "#193526", "#193526", "#11241A", "#68987B", state="disabled")
            self.btn_pause.configure(state="normal", fg_color="#2D2414", hover_color="#453519", border_color="#F5B942", text_color="#FDE68A")
            self._set_tactile_colors(self.btn_resume, "#1D2A42", "#1D2A42", "#141D2E", "#7D8FA6", text=" Resume", state="disabled")
            self.btn_stop.configure(state="normal", fg_color="#DC2626", hover_color="#EF4444", border_color="#EF4444", text_color="#FFFFFF")
            self.lbl_sb_status.configure(
                text=" Typing...",
                image=self._icon("dot", "#24B4FB", 12),
                text_color="#E8ECF4"
            )

        elif state == ExecutionState.REST_PAUSED:
            self._set_tactile_colors(self.btn_start, "#193526", "#193526", "#11241A", "#68987B", state="disabled")
            self.btn_pause.configure(state="disabled", fg_color="#222733", border_color="#343B49", text_color="#A4ADBD")
            self._set_tactile_colors(self.btn_resume, "#1899D6", "#1CB0F6", "#1175A6", "#FFFFFF", text=" Skip Rest", state="normal")
            self.btn_stop.configure(state="normal", fg_color="#DC2626", hover_color="#EF4444", border_color="#EF4444", text_color="#FFFFFF")
            self.lbl_sb_status.configure(
                text=" Rest Pause: auto-resuming... [F7 to Skip]",
                image=self._icon("dot", "#F5B942", 12),
                text_color="#F5B942"
            )
            if self.config_data.get("safety", {}).get("beep_on_countdown", True):
                threading.Thread(target=self._play_chime, args=("rest",), daemon=True).start()

        elif state == ExecutionState.COUNTDOWN:
            self._set_tactile_colors(self.btn_start, "#193526", "#193526", "#11241A", "#68987B", state="disabled")
            self.btn_pause.configure(state="disabled", fg_color="#222733", border_color="#343B49", text_color="#A4ADBD")
            self._set_tactile_colors(self.btn_resume, "#1D2A42", "#1D2A42", "#141D2E", "#7D8FA6", text=" Resume", state="disabled")
            self.btn_stop.configure(state="normal", fg_color="#DC2626", hover_color="#EF4444", border_color="#EF4444", text_color="#FFFFFF")

        elif state == ExecutionState.PAUSED:
            self._set_tactile_colors(self.btn_start, "#193526", "#193526", "#11241A", "#68987B", state="disabled")
            self.btn_pause.configure(state="disabled", fg_color="#222733", border_color="#343B49", text_color="#A4ADBD")
            self._set_tactile_colors(self.btn_resume, "#1899D6", "#1CB0F6", "#1175A6", "#FFFFFF", text=" Resume", state="normal")
            self.btn_stop.configure(state="normal", fg_color="#DC2626", hover_color="#EF4444", border_color="#EF4444", text_color="#FFFFFF")
            if not getattr(self, "_auto_paused_reason", None):
                self.lbl_sb_status.configure(
                    text=f" Automation Paused at Line {self._last_typed_line}",
                    image=self._icon("dot", "#F5B942", 12),
                    text_color="#F5B942"
                )
            self._auto_paused_reason = None

        else:  # IDLE, STOPPED, COMPLETED, EMERGENCY_STOPPED
            self._set_tactile_colors(self.btn_start, "#16A34A", "#22C55E", "#0F7434", "#FFFFFF", state="normal")
            self.btn_pause.configure(state="disabled", fg_color="#222733", border_color="#343B49", text_color="#A4ADBD")
            self._set_tactile_colors(self.btn_resume, "#1D2A42", "#1D2A42", "#141D2E", "#A4ADBD", text=" Resume", state="disabled")
            self.btn_stop.configure(state="disabled", fg_color="#3B181C", border_color="#6E3438", text_color="#FCA5A5")

            self.panel_editor.clear_typing_pointer()

            if state == ExecutionState.COMPLETED:
                self.lbl_sb_status.configure(
                    text=" Completed Successfully",
                    image=self._icon("dot", "#22C55E", 12),
                    text_color="#22C55E"
                )
                code = self.panel_editor.get_code()
                tot_chars = len(code)
                tot_lines = code.count("\n") + 1
                self.lbl_sb_lines.configure(text=f"Line: {tot_lines} / {tot_lines}")
                self.lbl_sb_progress.configure(text=f"Progress: 100.0% ({tot_chars} / {tot_chars} chars)")
                # Clear checkpoint & stopped marker upon full completion
                self.last_stopped_char_index = None
                self.last_stopped_line = None
                self.panel_editor.clear_stopped_line()
                history_manager.clear_stopped_position()
                self._refresh_continue_button()
                self._clear_checkpoint()
                if self.config_data.get("safety", {}).get("beep_on_countdown", True):
                    threading.Thread(target=self._play_chime, args=("complete",), daemon=True).start()
            elif state == ExecutionState.EMERGENCY_STOPPED:
                self._record_stopped_progress()
                self.lbl_sb_status.configure(
                    text=f" EMERGENCY STOP at Line {self._last_typed_line} (Inputs Released)",
                    image=self._icon("dot", "#EF5350", 12),
                    text_color="#EF5350"
                )
            elif state == ExecutionState.STOPPED:
                self._record_stopped_progress()
                st_line = self.last_stopped_line or self._last_typed_line
                self.lbl_sb_status.configure(
                    text=f" Stopped at Line {st_line} (Click Continue to resume)",
                    image=self._icon("dot", "#F5B942", 12),
                    text_color="#F5B942"
                )
            else:
                self.lbl_sb_status.configure(
                    text=" Ready to automate...",
                    image=self._icon("dot", "#22C55E", 12),
                    text_color="#E8ECF4"
                )

    # =========================================================================
    # 5. AUTOMATION CONTROLS (START, PAUSE, RESUME, STOP, CHECKPOINT)
    # =========================================================================

    def _get_current_speed_cps(self) -> float:
        """Parse typing speed in characters per second from toolbar selector."""
        try:
            val = float(self.opt_speed.get().split()[0])
            return max(0.2, val)
        except Exception:
            return float(self.config_data.get("typing", {}).get("speed_cps", 3.0))

    def _get_current_countdown_seconds(self) -> int:
        """Parse startup countdown delay in seconds from toolbar selector or config."""
        try:
            val_str = self.opt_countdown.get()
            if "instant" in val_str.lower() or val_str.startswith("0"):
                return 0
            val = int(val_str.split()[0].replace("s", ""))
            return max(0, val)
        except Exception:
            return int(self.config_data.get("safety", {}).get("countdown_seconds", 3))

    def _on_countdown_changed(self, choice: str):
        """Handle user changing startup countdown from toolbar."""
        if choice == "Custom...":
            dialog = ctk.CTkInputDialog(
                text="Enter custom startup countdown in seconds (0 = instant start):",
                title="Custom Startup Delay"
            )
            val = dialog.get_input()
            if val is not None:
                try:
                    num_sec = max(0, int(val.strip()))
                    display = f"{num_sec}s" if num_sec > 0 else "0s (Instant)"
                    vals = list(self.opt_countdown.cget("values"))
                    if display not in vals:
                        vals.insert(0, display)
                        self.opt_countdown.configure(values=vals)
                    self.opt_countdown.set(display)
                    self.config_data.setdefault("safety", {})["countdown_seconds"] = num_sec
                    save_config(self.config_data)
                    logger.info("SETTINGS", f"Custom startup countdown set to {num_sec}s.")
                except ValueError:
                    messagebox.showerror("Invalid Input", "Please enter a valid positive integer number of seconds.")
                    curr = self._get_current_countdown_seconds()
                    self.opt_countdown.set(f"{curr}s" if curr > 0 else "0s (Instant)")
            else:
                curr = self._get_current_countdown_seconds()
                self.opt_countdown.set(f"{curr}s" if curr > 0 else "0s (Instant)")
        else:
            num_sec = self._get_current_countdown_seconds()
            self.config_data.setdefault("safety", {})["countdown_seconds"] = num_sec
            save_config(self.config_data)
            logger.info("SETTINGS", f"Startup countdown set to {num_sec}s.")
        self._update_estimated_time()

    def _handle_start_automation(self):
        """
        Validate editor code, build sequential typing task, focus target application,
        and start automated execution with dynamic character difficulty and mouse movements.
        """
        code = self.panel_editor.get_code()
        if not code or not code.strip():
            messagebox.showwarning("Empty Code Editor", "Please enter or paste code into the editor before starting.", parent=self)
            return

        target_app = self.opt_target.get()
        speed_cps = self._get_current_speed_cps()
        countdown = self._get_current_countdown_seconds()

        # Prepare sequential task list (direct typing, no invasive window manipulation)
        tasks = []

        # Checkpoint resume logic
        start_char_idx = 0
        if self.checkpoint_char_index is not None and self.checkpoint_char_index > 0:
            start_char_idx = self.checkpoint_char_index
            logger.info("SYSTEM", f"Resuming automation from checkpoint at char {start_char_idx} (Line {self.checkpoint_line}).")

        # Code typing task (strictly character typing only, natural mouse after every line)
        is_difficulty = self._is_difficulty_mode()
        rp_cfg = self.config_data.get("random_pause", {})
        rp_work_min = float(rp_cfg.get("work_min_minutes", 20.0))
        rp_work_max = float(rp_cfg.get("work_max_minutes", 25.0))
        rp_brk_min = float(rp_cfg.get("break_min_minutes", 3.0))
        rp_brk_max = float(rp_cfg.get("break_max_minutes", 5.0))
        rp_min_l = int(rp_cfg.get("min_interval_lines", 15))
        rp_max_l = int(rp_cfg.get("max_interval_lines", 30))
        rp_min_s = int(round(rp_brk_min * 60))
        rp_max_s = max(rp_min_s, int(round(rp_brk_max * 60)))

        mouse_cfg = self.config_data.get("mouse", {})
        line_mouse_cfg = mouse_cfg.get("line_interaction", {})
        m_enabled = bool(line_mouse_cfg.get("enabled", True))
        m_min_l = int(line_mouse_cfg.get("min_lines", 2))
        m_max_l = int(line_mouse_cfg.get("max_lines", 5))

        mistake_cfg = self.config_data.get("mistakes", {})
        m_sim_enabled = bool(mistake_cfg.get("enabled", True))
        m_sim_chance = float(mistake_cfg.get("chance", 0.02))
        m_sim_mode = str(mistake_cfg.get("mode", "both"))
        smart_indent_enabled = bool(self.config_data.get("typing", {}).get("smart_indent", True))

        tasks.append({
            "type": "type_code",
            "text": code,
            "_resume_char_index": start_char_idx,
            "speed": 1.0 / speed_cps,
            "timing_mode": "difficulty" if is_difficulty else "fixed",
            "use_difficulty": is_difficulty,
            "exact_speed": not is_difficulty,
            "tab_width": getattr(self.panel_editor, "indent_width", 4),
            "line_mouse_enabled": m_enabled,
            "every_line": False,
            "min_lines": m_min_l,
            "max_lines": m_max_l,
            "natural_line_mouse": True,
            "random_pause_enabled": self._random_pause_enabled,
            "work_min_minutes": rp_work_min,
            "work_max_minutes": rp_work_max,
            "break_min_minutes": rp_brk_min,
            "break_max_minutes": rp_brk_max,
            "random_pause_min_lines": rp_min_l,
            "random_pause_max_lines": rp_max_l,
            "random_pause_min_seconds": rp_min_s,
            "random_pause_max_seconds": rp_max_s,
            "smart_indent": smart_indent_enabled,
            "mistake_enabled": m_sim_enabled,
            "mistake_chance": m_sim_chance,
            "mistake_mode": m_sim_mode,
            "target_window": target_app,
            "description": f"Type code ({'Difficulty-Based' if is_difficulty else 'Fixed CPS'} at {speed_cps:.1f} CPS, {len(code)} chars)"
        })

        self._typing_start_time = time.monotonic()
        self._last_typed_index = start_char_idx
        self._last_typed_line = self.checkpoint_line or 1

        # Calculate and show remaining time immediately at working start
        from automation.timing_controller import timing_controller
        remaining_code = code[start_char_idx:]
        tot_chars = len(code)
        tot_lines = code.count("\n") + 1
        curr_line = self.checkpoint_line or 1
        self._cached_total_lines = tot_lines

        tot_secs, est_str = timing_controller.calculate_sequence_estimate(
            text=remaining_code,
            cps=speed_cps,
            countdown_seconds=countdown,
            mouse_move_enabled=m_enabled,
            use_difficulty=is_difficulty,
            random_pause_enabled=self._random_pause_enabled,
            work_interval_minutes=(rp_work_min, rp_work_max),
            break_duration_minutes=(rp_brk_min, rp_brk_max),
            rest_interval_lines=(rp_min_l, rp_max_l),
            rest_duration_seconds=(rp_min_s, rp_max_s)
        )
        self._cached_est_remaining = est_str
        self._last_estimate_calc_time = time.monotonic()
        self._cached_total_chars = tot_chars
        self._cached_total_seconds = tot_secs

        # Display elapsed & unified Est capsule cleanly at working start
        self._auto_paused_by_guard = False
        start_hm = timing_controller.format_duration_hh_mm(tot_secs)
        upto_suffix = timing_controller.format_upto_finish_suffix(hours=getattr(self, "_upto_hours", 10.0), compact=True)
        if hasattr(self, "btn_est_prefix"):
            self.btn_est_prefix.configure(text=f" est: {start_hm} | upto")
        self.btn_est_time.configure(text=f"{upto_suffix} ")
        self.lbl_sb_time.configure(text=" Elapsed: 00:00:00")
        self.lbl_sb_lines.configure(text=f"Line: {curr_line} / {tot_lines}")
        self.lbl_sb_progress.configure(text=f"Progress: 0.0% ({start_char_idx} / {tot_chars} chars)")

        # Instant visual feedback on Start button
        self._update_ui_state(ExecutionState.COUNTDOWN if countdown > 0 else ExecutionState.RUNNING)
        self.update_idletasks()

        logger.info("SYSTEM", f"Starting code typing automation targeting '{target_app}' at {speed_cps:.1f} CPS.")
        if not executor.start(tasks, countdown_seconds=countdown, loop=False):
            logger.warning("SYSTEM", "Execution worker already active; start rejected.")

    def _handle_pause_automation(self):
        """Temporarily pause typing at the current character boundary with instant feedback."""
        self._auto_paused_by_guard = False
        self._auto_paused_reason = None
        self.btn_pause.configure(state="disabled", fg_color="#222733", border_color="#343B49", text_color="#A4ADBD")
        self._set_tactile_colors(self.btn_resume, "#1899D6", "#1CB0F6", "#1175A6", "#FFFFFF", text=" Resume", state="normal")
        self.lbl_sb_status.configure(
            text=f" Automation Paused at Line {self._last_typed_line}",
            image=self._icon("dot", "#F5B942", 12),
            text_color="#F5B942"
        )
        self.update_idletasks()
        executor.pause()

    def _handle_resume_automation(self):
        """Resume typing from the exact paused character position or skip rest pause with instant feedback."""
        self._auto_paused_by_guard = False
        self._auto_paused_reason = None
        self._set_tactile_colors(self.btn_resume, "#1D2A42", "#1D2A42", "#141D2E", "#7D8FA6", text=" Resume", state="disabled")
        self.btn_pause.configure(state="normal", fg_color="#2D2414", hover_color="#453519", border_color="#F5B942", text_color="#FDE68A")
        self.lbl_sb_status.configure(
            text=" Typing...",
            image=self._icon("dot", "#4F8CFF", 12),
            text_color="#E8ECF4"
        )
        self.update_idletasks()
        if executor.get_state() == ExecutionState.REST_PAUSED:
            executor.skip_rest_pause()
        else:
            executor.resume()

    def _handle_toggle_rest_pause(self):
        """Toggle random rest pause on or off with instant UI update."""
        self._random_pause_enabled = not self._random_pause_enabled
        if self._random_pause_enabled:
            self.btn_rest_pause.configure(
                text=" Rest: ON",
                image=self._icon("coffee", "#22C55E", 14),
                fg_color="#162B22",
                hover_color="#1E3D2F",
                text_color="#22C55E",
                border_color="#22C55E"
            )
            logger.info("SYSTEM", "Random Rest Pause enabled (human breaks between work intervals).")
        else:
            self.btn_rest_pause.configure(
                text=" Rest: OFF",
                image=self._icon("coffee", "#A4ADBD", 14),
                fg_color="#222733",
                hover_color="#2D3445",
                text_color="#A4ADBD",
                border_color="#343B49"
            )
            logger.info("SYSTEM", "Random Rest Pause disabled.")
        if hasattr(self, "panel_settings"):
            self.config_data.setdefault("random_pause", {})["enabled"] = self._random_pause_enabled
            save_config(self.config_data)
            self.panel_settings.sync_from_config(self.config_data)
        self.update_idletasks()
        self._update_estimated_time()

    def _handle_toggle_auto_pause(self):
        """Toggle foreground window Auto-Pause & Auto-Resume Focus Guard (VS Code & Notepad)."""
        self._auto_pause_enabled = not self._auto_pause_enabled
        if not self._auto_pause_enabled:
            self._auto_paused_by_guard = False
        if self._auto_pause_enabled:
            self.btn_auto_pause.configure(
                text=" Auto Pause/Resume: ON",
                image=self._icon("shield", "#C4B5FD", 14),
                fg_color="#231D3A",
                hover_color="#2F274F",
                text_color="#C4B5FD",
                border_color="#A78BFA"
            )
            logger.info("SYSTEM", "Auto Pause & Auto Resume enabled (pauses outside VS Code/Notepad and auto-resumes on refocus).")
        else:
            self.btn_auto_pause.configure(
                text=" Auto Pause/Resume: OFF",
                image=self._icon("shield", "#A4ADBD", 14),
                fg_color="#222733",
                hover_color="#2D3445",
                text_color="#A4ADBD",
                border_color="#343B49"
            )
            logger.info("SYSTEM", "Auto Pause & Auto Resume disabled.")
        self.config_data.setdefault("safety", {})["auto_pause_unfocused"] = self._auto_pause_enabled
        save_config(self.config_data)
        self._schedule_navbar_reflow()
        self.update_idletasks()

    def _poll_auto_pause_guard(self):
        """
        Monitor foreground window during active automation:
        - When RUNNING and focus leaves VS Code / Notepad -> Auto-Pause safely.
        - When PAUSED by Auto Guard and user returns to VS Code / Notepad -> Auto-Resume seamlessly.
        Manual F6 pauses are never overridden.
        """
        if getattr(self, "_closing", False) or not self.winfo_exists():
            return
        try:
            if getattr(self, "_auto_pause_enabled", False):
                curr_state = executor.get_state()
                if curr_state == ExecutionState.RUNNING:
                    from utils.window_guard import is_allowed_typing_window
                    allowed, app_label = is_allowed_typing_window()
                    if not allowed:
                        self._auto_paused_by_guard = True
                        self._auto_paused_reason = app_label
                        logger.warning("SAFETY", f"Auto-Paused: Foreground changed to '{app_label}' (outside VS Code / Notepad).")
                        executor.pause()
                        self.lbl_sb_status.configure(
                            text=f" Auto-Paused: '{app_label}' active — Refocus VS Code/Notepad to Auto-Resume",
                            image=self._icon("dot", "#F5B942", 12),
                            text_color="#F5B942"
                        )
                        if self.config_data.get("safety", {}).get("beep_on_countdown", True):
                            threading.Thread(target=self._play_chime, args=("rest",), daemon=True).start()
                elif curr_state == ExecutionState.PAUSED and getattr(self, "_auto_paused_by_guard", False):
                    from utils.window_guard import is_allowed_typing_window
                    allowed, app_label = is_allowed_typing_window()
                    if allowed:
                        self._auto_paused_by_guard = False
                        self._auto_paused_reason = None
                        logger.info("SAFETY", f"Auto-Resumed: Focus returned to '{app_label}'.")
                        executor.resume()
                        self.lbl_sb_status.configure(
                            text=f" Auto-Resumed in {app_label} — Typing...",
                            image=self._icon("dot", "#22C55E", 12),
                            text_color="#22C55E"
                        )
        except Exception:
            pass
        if not getattr(self, "_closing", False) and self.winfo_exists():
            prev_tid = getattr(self, "_auto_pause_after_id", None)
            if prev_tid:
                try:
                    self.after_cancel(prev_tid)
                except Exception:
                    pass
            self._auto_pause_after_id = self.after(250, self._poll_auto_pause_guard)

    def _handle_stop_automation(self):
        """Cancel automation and release all held hardware keys/buttons with instant feedback."""
        self._auto_paused_by_guard = False
        self._update_ui_state(ExecutionState.STOPPED)
        self.update_idletasks()
        executor.stop()

    def _handle_emergency_stop(self):
        """Immediate hardware abort."""
        executor.emergency_stop()

    def _handle_checkpoint(self):
        """
        Record the current execution or cursor position as a safe recovery checkpoint.
        When started, execution will resume from here without duplicating prior text.
        """
        if executor.get_state() in (ExecutionState.RUNNING, ExecutionState.PAUSED):
            self.checkpoint_char_index = self._last_typed_index
            self.checkpoint_line = self._last_typed_line
        else:
            self.checkpoint_char_index = self.panel_editor.get_cursor_char_offset()
            self.checkpoint_line = self.panel_editor.get_cursor_line()

        self.lbl_sb_status.configure(
            text=f" Checkpoint set at Line {self.checkpoint_line} (Char {self.checkpoint_char_index})",
            image=self._icon("dot", "#36CFC9", 12),
            text_color="#36CFC9"
        )
        self._reflow_navbar()
        self.update_idletasks()
        logger.info("SYSTEM", f"Checkpoint set at line {self.checkpoint_line}, character {self.checkpoint_char_index}.")

    def _clear_checkpoint(self):
        """Clear active checkpoint state."""
        self.checkpoint_char_index = None
        self.checkpoint_line = None
        self.lbl_sb_status.configure(
            text=" Checkpoint cleared",
            image=self._icon("dot", "#22C55E", 12),
            text_color="#A4ADBD"
        )
        self._reflow_navbar()
        self.update_idletasks()
        logger.info("SYSTEM", "Checkpoint cleared.")

    # =========================================================================
    # 6. FILE OPERATIONS & ESTIMATE CALCULATION
    # =========================================================================

    def _handle_new_file(self):
        """Reset editor, checkpoint, stopped marker, and estimates."""
        self._clear_checkpoint()
        self.last_stopped_char_index = None
        self.last_stopped_line = None
        self._active_file_saved = False
        self.panel_editor.set_code("", "untitled.py", "Python")
        self._refresh_continue_button()
        history_manager.save_session(code="", filename="untitled.py", language="Python", record_in_history=False)
        self._update_estimated_time()
        self.lbl_sb_status.configure(
            text=" Ready to automate...",
            image=self._icon("dot", "#22C55E", 12),
            text_color="#E8ECF4"
        )

    def _handle_open_file(self):
        """Open source code file asynchronously so large files never freeze or lag UI."""
        file_path = filedialog.askopenfilename(
            title="Open Script File",
            filetypes=[
                ("Source Code", "*.py;*.js;*.html;*.css;*.sql;*.txt"),
                ("Python Files", "*.py"),
                ("JavaScript Files", "*.js"),
                ("All Files", "*.*")
            ],
            parent=self
        )
        if not file_path:
            return
        p = Path(file_path)
        ext = p.suffix.lower()
        lang_map = {".py": "Python", ".js": "JavaScript", ".html": "HTML", ".css": "CSS", ".sql": "SQL"}
        lang = lang_map.get(ext, "Plain Text")

        def _apply_loaded(content: str):
            if getattr(self, "_closing", False) or not self.winfo_exists():
                return
            self._clear_checkpoint()
            self.last_stopped_char_index = None
            self.last_stopped_line = None
            self._active_file_saved = True
            self.panel_editor.set_code(content, p.name, lang)
            history_manager.save_session(
                code=content,
                filename=p.name,
                language=lang,
                last_stopped_char_index=0,
                last_stopped_line=None,
                is_saved=True,
                record_in_history=True
            )
            self._refresh_continue_button()
            self._update_estimated_time()
            self.lbl_sb_status.configure(
                text=f" Loaded {p.name}",
                image=self._icon("dot", "#22C55E", 12),
                text_color="#E8ECF4"
            )
            logger.info("SYSTEM", f"Opened file: {p.name} ({len(content)} chars)")

        try:
            file_size = p.stat().st_size
        except Exception:
            file_size = 0

        if file_size > 128 * 1024:
            self.lbl_sb_status.configure(
                text=f" Loading {p.name}...",
                image=self._icon("dot", "#4F8CFF", 12),
                text_color="#4F8CFF"
            )

            def _bg_read():
                try:
                    content = p.read_text(encoding="utf-8", errors="replace")
                    self._ui_actions.put(lambda c=content: _apply_loaded(c))
                except Exception as exc:
                    self._ui_actions.put(
                        lambda e=exc: messagebox.showerror("File Error", f"Could not read file: {e}", parent=self)
                    )

            threading.Thread(target=_bg_read, daemon=True, name="DeskPilot-FileLoader").start()
        else:
            try:
                content = p.read_text(encoding="utf-8", errors="replace")
                _apply_loaded(content)
            except Exception as e:
                messagebox.showerror("File Error", f"Could not read file: {e}", parent=self)

    def _handle_save_file(self):
        """Save editor code to file."""
        file_path = filedialog.asksaveasfilename(
            title="Save Script File",
            initialfile=self.panel_editor.current_filename,
            filetypes=[
                ("Python Files", "*.py"),
                ("JavaScript Files", "*.js"),
                ("Text Files", "*.txt"),
                ("All Files", "*.*")
            ],
            parent=self
        )
        if file_path:
            p = Path(file_path)
            try:
                code_txt = self.panel_editor.get_code()
                p.write_text(code_txt, encoding="utf-8")
                self.panel_editor.current_filename = p.name
                self.panel_editor.lbl_tab.configure(text=f" {p.name}")
                self._active_file_saved = True
                history_manager.save_session(
                    code=code_txt,
                    filename=p.name,
                    language=getattr(self.panel_editor, "current_language", "Python"),
                    last_stopped_char_index=self.last_stopped_char_index,
                    last_stopped_line=self.last_stopped_line,
                    is_saved=True,
                    record_in_history=True
                )
                logger.info("SYSTEM", f"Saved file: {p.name}")
            except Exception as e:
                messagebox.showerror("File Error", f"Could not save file: {e}", parent=self)

    def _record_stopped_progress(self):
        """Record exact stopped line/char position cleanly for highlighting & Continue."""
        if not hasattr(self, "panel_editor"):
            return
        code = self.panel_editor.get_code()
        idx = int(getattr(self, "_last_typed_index", 0) or 0)
        if code and 0 < idx < len(code):
            line_num = int(getattr(self, "_last_typed_line", 0) or (code[:idx].count("\n") + 1))
            self.last_stopped_char_index = idx
            self.last_stopped_line = line_num
            self.panel_editor.set_stopped_line(line_num)
            history_manager.update_stopped_position(
                code=code,
                filename=getattr(self.panel_editor, "current_filename", "untitled.py"),
                language=getattr(self.panel_editor, "current_language", "Python"),
                stopped_char_index=idx,
                stopped_line=line_num,
            )
            self._refresh_continue_button()

    def _refresh_continue_button(self):
        """Enable/disable and style the Continue toolbar button based on last stopped state."""
        if not hasattr(self, "btn_continue_stopped"):
            return
        idx = int(getattr(self, "last_stopped_char_index", 0) or 0)
        ln = getattr(self, "last_stopped_line", None)
        code = self.panel_editor.get_code() if hasattr(self, "panel_editor") else ""
        if code and 0 < idx < len(code) and ln:
            self.btn_continue_stopped.configure(
                state="normal",
                text=f" Resume L{ln}",
                image=self._icon("continue", "#FFFFFF", 13),
                fg_color="#1899D6",
                hover_color="#1CB0F6",
                text_color="#FFFFFF",
            )
            if hasattr(self, "_continue_wrap"):
                self._continue_wrap.configure(fg_color="#1175A6")
        else:
            self.btn_continue_stopped.configure(
                state="disabled",
                text=" Continue",
                image=self._icon("continue", "#A4ADBD", 14),
                fg_color="#272D39",
                hover_color="#323947",
                text_color="#A4ADBD",
            )
            if hasattr(self, "_continue_wrap"):
                self._continue_wrap.configure(fg_color="#161A22")
        self._schedule_navbar_reflow()

    def _handle_continue_stopped(self):
        """Continue automation directly from the last stopped line/character."""
        code = self.panel_editor.get_code()
        idx = int(getattr(self, "last_stopped_char_index", 0) or 0)
        if not code or idx <= 0 or idx >= len(code):
            messagebox.showinfo(
                "Continue Stopped",
                "No partial stopped session found for the current code. Use Start Automation to begin from Line 1.",
                parent=self
            )
            return
        line_num = self.last_stopped_line or (code[:idx].count("\n") + 1)
        self.checkpoint_char_index = idx
        self.checkpoint_line = line_num
        self._handle_start_automation()

    def _handle_open_history(self):
        """Open Code Session History modal dialog."""
        self._flush_active_draft(record_in_history=True)

        def _on_pick_entry(entry: dict, auto_continue: bool):
            code = entry.get("code", "")
            fname = entry.get("filename", "untitled.py")
            lang = entry.get("language", "Python")
            stopped_idx = int(entry.get("last_stopped_char_index") or 0)
            stopped_ln = entry.get("last_stopped_line")
            self._clear_checkpoint()
            self._active_file_saved = bool(entry.get("saved", False))
            self.panel_editor.set_code(code, fname, lang)
            if 0 < stopped_idx < len(code):
                self.last_stopped_char_index = stopped_idx
                self.last_stopped_line = int(stopped_ln) if stopped_ln else (code[:stopped_idx].count("\n") + 1)
                self.panel_editor.set_stopped_line(self.last_stopped_line)
            else:
                self.last_stopped_char_index = None
                self.last_stopped_line = None
            history_manager.save_session(
                code=code,
                filename=fname,
                language=lang,
                last_stopped_char_index=self.last_stopped_char_index,
                last_stopped_line=self.last_stopped_line,
                is_saved=self._active_file_saved,
                record_in_history=False
            )
            self._refresh_continue_button()
            self._update_estimated_time()
            if auto_continue and self.last_stopped_char_index:
                self._handle_continue_stopped()

        HistoryDialog(self, on_open_entry=_on_pick_entry)

    def _handle_open_guide(self):
        """Open Interactive Button Guide & Animated Walkthrough popup."""
        HowToUseDialog(self)

    def _flush_active_draft(self, record_in_history: bool = True):
        """Persist current editor buffer (saved or pasted/unsaved) cleanly to disk."""
        if not hasattr(self, "panel_editor"):
            return
        code = self.panel_editor.get_code()
        history_manager.save_session(
            code=code,
            filename=getattr(self.panel_editor, "current_filename", "untitled.py"),
            language=getattr(self.panel_editor, "current_language", "Python"),
            last_stopped_char_index=self.last_stopped_char_index,
            last_stopped_line=self.last_stopped_line,
            is_saved=getattr(self, "_active_file_saved", False),
            record_in_history=record_in_history,
        )

    def _handle_calc_time(self):
        """Show full estimated time breakdown dialog."""
        self.panel_editor.calculate_estimated_time(show_dialog=True)

    def _on_editor_code_changed(self, code: str):
        """Update line counts, estimated time, and auto-save pasted draft when editor text changes."""
        if not hasattr(self, "panel_editor"):
            return
        self._active_file_saved = False
        if self.last_stopped_char_index and len(code) <= self.last_stopped_char_index:
            self.last_stopped_char_index = None
            self.last_stopped_line = None
            self.panel_editor.clear_stopped_line()
        self._refresh_continue_button()
        self._update_estimated_time()
        if getattr(self, "_draft_save_after_id", None):
            try:
                self.after_cancel(self._draft_save_after_id)
            except Exception:
                pass
        if not getattr(self, "_closing", False) and self.winfo_exists():
            self._draft_save_after_id = self.after(700, lambda: self._flush_active_draft(record_in_history=True))

    def _handle_open_settings(self):
        """Ensure inline Settings panel is visible and focused (Ctrl+,)."""
        if not getattr(self, "_settings_panel_visible", True):
            self._handle_toggle_settings_panel()
        if hasattr(self, "panel_settings"):
            self.panel_settings.focus_set()

    def _on_settings_saved(self, new_config: dict):
        """Callback when settings are changed in InlineSettingsPanel or SettingsDialog."""
        self.config_data = new_config
        self._random_pause_enabled = bool(new_config.get("random_pause", {}).get("enabled", True))
        if self._random_pause_enabled:
            self.btn_rest_pause.configure(
                text=" Rest: ON",
                image=self._icon("coffee", "#22C55E", 14),
                fg_color="#162B22",
                hover_color="#1E3D2F",
                text_color="#22C55E",
                border_color="#22C55E"
            )
        else:
            self.btn_rest_pause.configure(
                text=" Rest: OFF",
                image=self._icon("coffee", "#A4ADBD", 14),
                fg_color="#222733",
                hover_color="#2D3445",
                text_color="#A4ADBD",
                border_color="#343B49"
            )

        # Update editor indent, font size & badge
        editor_cfg = new_config.get("editor", {})
        indent_val = int(editor_cfg.get("indent_width", 4))
        self.panel_editor.indent_width = indent_val
        if hasattr(self.panel_editor, "opt_indent_width"):
            self.panel_editor.opt_indent_width.set(str(indent_val))
        if hasattr(self.panel_editor, "lbl_encoding"):
            lang = getattr(self.panel_editor, "current_language", "Python")
            self.panel_editor.lbl_encoding.configure(
                text=f"Spaces: {indent_val}    UTF-8    LF    {lang} "
            )
        font_val = int(editor_cfg.get("font_size", 10))
        if getattr(self.panel_editor, "font_size", 10) != font_val:
            self.panel_editor.set_font_size(font_val, persist=False)

        # Update failsafe
        safety.set_failsafe(bool(new_config.get("safety", {}).get("failsafe", True)))

        self._update_estimated_time()
        speed_val = float(new_config.get("typing", {}).get("speed_cps", 3.0))
        logger.info("SETTINGS", f"Applied updated settings: Speed {speed_val} CPS, Rest Pause {'ON' if self._random_pause_enabled else 'OFF'}.")

    def _on_editor_font_size_changed(self, size: int):
        """Sync font size selected in Editor Header into config and inline settings panel."""
        self.config_data.setdefault("editor", {})["font_size"] = int(size)
        if hasattr(self, "panel_settings"):
            self.panel_settings.sync_from_config(self.config_data)

    def _play_chime(self, chime_type: str = "complete"):
        """Play non-blocking Windows notification chime."""
        try:
            import winsound
            if chime_type == "complete":
                winsound.MessageBeep(winsound.MB_ICONASTERISK)
            else:
                winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
        except Exception:
            pass

    def _on_speed_changed(self, val: str):
        """Update estimates and editor target config when speed changes."""
        if val == "Custom...":
            from tkinter import simpledialog
            try:
                curr = self._get_current_speed_cps()
                custom_val = simpledialog.askfloat(
                    "Custom Typing Speed",
                    "Enter custom typing speed in Characters Per Second (CPS):\n(e.g., 1.8, 3.2, 5.0)",
                    initialvalue=curr,
                    minvalue=0.2,
                    maxvalue=20.0,
                    parent=self
                )
                if custom_val is not None:
                    txt = f"{int(custom_val)} CPS" if custom_val.is_integer() else f"{custom_val:.1f} CPS"
                    curr_vals = list(self.opt_speed.cget("values"))
                    if txt not in curr_vals:
                        curr_vals.insert(0, txt)
                        self.opt_speed.configure(values=curr_vals)
                    self.opt_speed.set(txt)
                    self.config_data.setdefault("typing", {})["speed_cps"] = custom_val
                    save_config(self.config_data)
                else:
                    curr_speed = float(self.config_data.get("typing", {}).get("speed_cps", 3.0))
                    self.opt_speed.set(f"{curr_speed:.1f} CPS")
            except Exception:
                pass
        else:
            try:
                cps = float(val.split()[0])
                self.config_data.setdefault("typing", {})["speed_cps"] = cps
                save_config(self.config_data)
            except Exception:
                pass

        if not hasattr(self, "panel_editor"):
            return
        speed_cps = self._get_current_speed_cps()
        self.panel_editor._speed_cps = speed_cps
        self._update_estimated_time()

    def _on_mode_changed(self, mode_val: str):
        """Update typing difficulty mode and recalculate estimated time."""
        is_diff = self._is_difficulty_mode()
        if hasattr(self, "panel_editor"):
            self.panel_editor._use_difficulty = is_diff
        self._update_estimated_time()
        logger.info("UI", f"Typing mode set to: {'Difficulty-Based' if is_diff else 'Fixed CPS'}")

    def _on_mouse_move_toggled(self):
        """Compatibility hook for mouse move toggle."""
        if not hasattr(self, "panel_editor"):
            return
        self.panel_editor._line_mouse_enabled = True
        self._update_estimated_time()

    def _update_estimated_time(self):
        """Recalculate and update the estimated time badge and status bar stats."""
        if not hasattr(self, "panel_editor"):
            return
        code = self.panel_editor.get_code()
        chars = len(code)
        newlines = code.count("\n")
        lines = newlines + 1 if code else 0
        speed_cps = self._get_current_speed_cps()
        is_difficulty = self._is_difficulty_mode()

        self.panel_editor._speed_cps = speed_cps
        self.panel_editor._line_mouse_enabled = True
        self.panel_editor._use_difficulty = is_difficulty

        rp_cfg = self.config_data.get("random_pause", {})
        rp_work_min = float(rp_cfg.get("work_min_minutes", 20.0))
        rp_work_max = float(rp_cfg.get("work_max_minutes", 25.0))
        rp_brk_min = float(rp_cfg.get("break_min_minutes", 3.0))
        rp_brk_max = float(rp_cfg.get("break_max_minutes", 5.0))
        rest_interval = (int(rp_cfg.get("min_interval_lines", 15)), int(rp_cfg.get("max_interval_lines", 30)))
        rest_duration = (int(rp_cfg.get("min_duration_seconds", 180)), int(rp_cfg.get("max_duration_seconds", 360)))

        from automation.timing_controller import timing_controller
        cd_secs = self._get_current_countdown_seconds() if hasattr(self, "_get_current_countdown_seconds") else 3
        tot_on, str_on = timing_controller.calculate_sequence_estimate(
            text=code,
            cps=speed_cps,
            countdown_seconds=cd_secs,
            mouse_move_enabled=True,
            use_difficulty=is_difficulty,
            random_pause_enabled=True,
            work_interval_minutes=(rp_work_min, rp_work_max),
            break_duration_minutes=(rp_brk_min, rp_brk_max),
            rest_interval_lines=rest_interval,
            rest_duration_seconds=rest_duration
        )
        tot_off, str_off = timing_controller.calculate_sequence_estimate(
            text=code,
            cps=speed_cps,
            countdown_seconds=cd_secs,
            mouse_move_enabled=True,
            use_difficulty=is_difficulty,
            random_pause_enabled=False,
        )
        rest_is_on = bool(getattr(self, "_random_pause_enabled", True))
        tot_secs = tot_on if rest_is_on else tot_off
        est_time_str = str_on if rest_is_on else str_off

        self._cached_est_on = (tot_on, str_on)
        self._cached_est_off = (tot_off, str_off)
        self._cached_est_seconds_idle = tot_secs
        self._cached_est_str_idle = est_time_str
        self._refresh_est_time_badge(code)

        if executor.get_state() in (ExecutionState.IDLE, ExecutionState.STOPPED):
            self.lbl_sb_lines.configure(text=f"Line: 1 / {max(1, lines)}")
            self.lbl_sb_progress.configure(text=f"Progress: 0.0% (0 / {chars} chars)")
            self.lbl_sb_time.configure(text=" Elapsed: 00:00:00")
        self._schedule_navbar_reflow()

    def _on_upto_hours_changed(self, commit: bool = False):
        """Update custom 'upto Nhr' completion window live from toolbar numeric input."""
        if not hasattr(self, "ent_upto_hours"):
            return
        raw = self.ent_upto_hours.get().strip()
        try:
            val = float(raw)
            if val <= 0:
                raise ValueError
            clamped = max(0.5, min(168.0, val))
            self._upto_hours = float(int(clamped)) if clamped.is_integer() else round(clamped, 1)
            self._refresh_est_time_badge()
            if commit:
                norm = f"{int(self._upto_hours)}" if float(self._upto_hours).is_integer() else f"{self._upto_hours:g}"
                if self.ent_upto_hours.get().strip() != norm:
                    self.ent_upto_hours.delete(0, "end")
                    self.ent_upto_hours.insert(0, norm)
                self.config_data.setdefault("typing", {})["upto_hours"] = self._upto_hours
                save_config(self.config_data)
            self._schedule_navbar_reflow()
        except ValueError:
            if commit:
                norm = f"{int(self._upto_hours)}" if float(self._upto_hours).is_integer() else f"{self._upto_hours:g}"
                self.ent_upto_hours.delete(0, "end")
                self.ent_upto_hours.insert(0, norm)
                self._refresh_est_time_badge()

    def _get_est_full_text(self) -> str:
        """Return unified combined Est capsule text e.g. 'est: 01h 15m | upto 10hr Tmrw 5:15 AM'."""
        p = self.btn_est_prefix.cget("text").strip() if hasattr(self, "btn_est_prefix") else "est: 00h 00m | upto"
        h = self.ent_upto_hours.get().strip() if hasattr(self, "ent_upto_hours") else "10"
        s = self.btn_est_time.cget("text").strip() if hasattr(self, "btn_est_time") else "hr --:--"
        return f"{p} {h}{s}"

    def _refresh_est_time_badge(self, code: Optional[str] = None):
        """Render toolbar Est capsule as [est: hh mm | upto] [N] [hr Today/Tmrw hh mm AP/PM] with Rest ON/OFF in tooltip."""
        if not hasattr(self, "btn_est_time"):
            return
        from automation.timing_controller import timing_controller
        if code is None:
            code = self.panel_editor.get_code() if hasattr(self, "panel_editor") else ""
        upto_h = getattr(self, "_upto_hours", 10.0)
        upto_suffix = timing_controller.format_upto_finish_suffix(hours=upto_h, compact=True)
        ten_hr_full = timing_controller.format_ten_hour_window(compact=False, hours=upto_h)

        if not code.strip():
            if hasattr(self, "btn_est_prefix"):
                self.btn_est_prefix.configure(text=" est: 00h 00m | upto")
            self.btn_est_time.configure(text=f"{upto_suffix} ")
            for w_tip in (getattr(self, "btn_est_prefix", None), self.btn_est_time):
                tip = getattr(w_tip, "_deskpilot_tooltip", None) if w_tip is not None else None
                if tip is not None:
                    tip.text = f"Estimated Total & Custom Hours Window\n• est: 00h 00m\n• {ten_hr_full}"
            return

        tot_on, _ = getattr(self, "_cached_est_on", (0, "00:00:00"))
        tot_off, _ = getattr(self, "_cached_est_off", (0, "00:00:00"))
        rest_is_on = bool(getattr(self, "_random_pause_enabled", True))

        hm_on = timing_controller.format_duration_hh_mm(tot_on)
        hm_off = timing_controller.format_duration_hh_mm(tot_off)
        active_hm = hm_on if rest_is_on else hm_off

        if hasattr(self, "btn_est_prefix"):
            self.btn_est_prefix.configure(text=f" est: {active_hm} | upto")
        self.btn_est_time.configure(text=f"{upto_suffix} ")

        full_on = timing_controller.format_day_clock(tot_on, compact=False)
        full_off = timing_controller.format_day_clock(tot_off, compact=False)
        tip_msg = (
            f"Estimated Total (hh mm) — Active: Rest {'ON' if rest_is_on else 'OFF'} (click for breakdown)\n"
            f"• Rest ON:   {hm_on} -> {full_on}\n"
            f"• Rest OFF:  {hm_off} -> {full_off}\n"
            f"• {ten_hr_full}"
        )
        for w_tip in (getattr(self, "btn_est_prefix", None), self.btn_est_time):
            tip = getattr(w_tip, "_deskpilot_tooltip", None) if w_tip is not None else None
            if tip is not None:
                tip.text = tip_msg

    def _schedule_navbar_reflow(self):
        if getattr(self, "_closing", False):
            return
        if getattr(self, "_navbar_reflow_timer", None):
            try:
                self.after_cancel(self._navbar_reflow_timer)
            except Exception:
                pass
        try:
            if self.winfo_exists():
                self._navbar_reflow_timer = self.after(15, self._reflow_navbar)
        except Exception:
            pass

    def _schedule_clock_refresh(self):
        """Keep predicted AM/PM completion clock (both Rest ON & OFF) fresh every 20 seconds when idle."""
        if getattr(self, "_closing", False) or not self.winfo_exists():
            return
        if executor.get_state() in (ExecutionState.IDLE, ExecutionState.STOPPED):
            self._refresh_est_time_badge()
        self._clock_refresh_after_id = self.after(20000, self._schedule_clock_refresh)

    # =========================================================================
    # 7. HOTKEYS (F5–F10 + GLOBAL/WINDOW HOOKS)
    # =========================================================================

    def _register_global_hotkeys(self):
        """Register low-level global hotkeys that ignore injected events and do not conflict with VS Code."""
        bindings = [
            ("f5", lambda: self._queue_command("start")),
            ("f6", lambda: self._queue_command("pause")),
            ("f7", lambda: self._queue_command("resume")),
            ("f8", lambda: self._queue_command("stop")),
            ("f9", lambda: self._queue_command("save")),
            ("f10", lambda: self._queue_command("checkpoint")),
            (
                self.config_data.get("safety", {}).get("emergency_hotkey", "ctrl+alt+esc"),
                safety.trigger_emergency_stop
            )
        ]
        self.hotkey_manager.configure(bindings)

    def _bind_local_hotkeys(self):
        """Bind window-level hotkeys for when DeskPilot has focus."""
        self.bind("<F5>", lambda _e: self._handle_start_automation())
        self.bind("<F6>", lambda _e: self._handle_pause_automation())
        self.bind("<F7>", lambda _e: self._handle_resume_automation())
        self.bind("<F8>", lambda _e: self._handle_stop_automation())
        self.bind("<F9>", lambda _e: self._handle_save_file())
        self.bind("<F10>", lambda _e: self._handle_checkpoint())
        self.bind("<Control-comma>", lambda _e: self._handle_open_settings())

    def _queue_command(self, cmd: str):
        self._ui_actions.put(cmd)

    def _drain_ui_actions(self):
        """Process queued thread-safe UI actions cleanly without failing on shutdown/Ctrl+C."""
        if getattr(self, "_closing", False):
            return
        while True:
            try:
                action = self._ui_actions.get_nowait()
            except queue.Empty:
                break
            try:
                if action == "close":
                    self._on_close()
                    return
                elif action == "start":
                    self._handle_start_automation()
                elif action == "pause":
                    self._handle_pause_automation()
                elif action == "resume":
                    self._handle_resume_automation()
                elif action == "stop":
                    self._handle_stop_automation()
                elif action == "save":
                    self._handle_save_file()
                elif action == "checkpoint":
                    self._handle_checkpoint()
                elif callable(action):
                    action()
            except KeyboardInterrupt:
                self._on_close()
                return
            except Exception as exc:
                logger.error_detailed("UI", f"Queued UI action failed: {exc}", error_type=type(exc).__name__)

        if not self._closing:
            try:
                if self.winfo_exists():
                    self._ui_drain_after_id = self.after(16, self._drain_ui_actions)
            except (tk.TclError, KeyboardInterrupt, RuntimeError):
                pass

    # =========================================================================
    # 8. BACKWARD-COMPATIBILITY METHODS (UNIT TEST COMPATIBILITY)
    # =========================================================================

    def _format_hotkey_hint(self) -> str:
        """Format active hotkey bindings string for test compatibility."""
        hotkeys = self.config_data.get("hotkeys", {})
        actions = [
            ("start", "Start", "f5"),
            ("pause", "Pause", "f6"),
            ("resume", "Resume", "f7"),
            ("stop", "Stop", "f8")
        ]
        chords = [
            (str(hotkeys.get(key, default)).upper().split("+"), label)
            for key, label, default in actions
        ]
        shared_prefix = [parts[:-1] for parts, _ in chords]
        if all(prefix == shared_prefix[0] for prefix in shared_prefix) and shared_prefix[0]:
            prefix = "+".join(shared_prefix[0])
            bindings = " • ".join(
                f"{parts[-1]} {label}" for parts, label in chords
            )
            return f"Hotkeys: {prefix}+{bindings}"
        return "Hotkeys: " + " • ".join(
            f"{'+'.join(parts)} {label}" for parts, label in chords
        )

    def _save_workspace_sizes(self, _event=None):
        """Persist layout sizing if panes exist (compatibility with test suite)."""
        if not hasattr(self, "workspace_panes"):
            return
        if _event is not None and _event.widget is not self.workspace_panes:
            return
        try:
            explorer_width = self.panel_explorer.winfo_width()
            quickinput_width = self.workspace_quickinput.winfo_width()
            if explorer_width <= 1 or quickinput_width <= 1:
                return
            config_data = load_config()
            config_data.setdefault("layout", {}).update({
                "explorer_width": explorer_width,
                "quickinput_width": quickinput_width
            })
            save_config(config_data)
        except Exception:
            pass

    def _run_input_task(self, label: str, operation: Callable[[], Any]):
        """Run single input operation in background worker (compatibility)."""
        def worker():
            try:
                succeeded = operation()
            except Exception as exc:
                logger.error_detailed("INPUT", f"{label} failed: {exc}", error_type=type(exc).__name__)
                return
            message = f"{label} {'completed' if succeeded else 'failed'}"
            self._ui_actions.put(lambda: self.lbl_sb_status.configure(text=message))

        threading.Thread(target=worker, daemon=True, name="DeskPilot-QuickInput").start()

    def _handle_quick_key(self):
        """Handle quick keyboard send (compatibility)."""
        if executor.get_state() in (
            ExecutionState.RUNNING,
            ExecutionState.COUNTDOWN,
            ExecutionState.PAUSED
        ):
            if hasattr(self, "lbl_sb_status"):
                self.lbl_sb_status.configure(
                    text="Quick keyboard shortcuts are disabled during automation."
                )
            return
        if not hasattr(self, "ent_quick_key"):
            return
        keys = self.ent_quick_key.get().strip()
        if not keys:
            return
        if "+" in keys:
            operation = lambda: keyboard_ctrl.press_hotkey(keys)
        else:
            operation = lambda: keyboard_ctrl.press_key(keys)
        self._run_input_task(f"Keyboard {keys.upper()}", operation)

    # =========================================================================
    # 9. SHUTDOWN & CLEANUP
    # =========================================================================

    def destroy(self):
        self._closing = True
        for timer_attr in ("_ui_drain_after_id", "_auto_pause_after_id", "_navbar_reflow_timer", "_draft_save_after_id", "_clock_refresh_after_id"):
            tid = getattr(self, timer_attr, None)
            if tid:
                try:
                    self.after_cancel(tid)
                except Exception:
                    pass
                setattr(self, timer_attr, None)
        try:
            super().destroy()
        except tk.TclError:
            pass

    def _on_close(self):
        """Clean shutdown persisting code/stopped state and releasing hotkeys, workers, and hardware states."""
        if getattr(self, "_already_closing", False):
            return
        self._already_closing = True
        self._closing = True
        for timer_attr in ("_ui_drain_after_id", "_auto_pause_after_id", "_navbar_reflow_timer", "_draft_save_after_id", "_clock_refresh_after_id"):
            tid = getattr(self, timer_attr, None)
            if tid:
                try:
                    self.after_cancel(tid)
                except Exception:
                    pass
                setattr(self, timer_attr, None)
        try:
            if executor.get_state() in (ExecutionState.RUNNING, ExecutionState.PAUSED, ExecutionState.REST_PAUSED, ExecutionState.COUNTDOWN):
                self._record_stopped_progress()
            else:
                self._flush_active_draft(record_in_history=True)
        except Exception:
            pass
        try:
            self.hotkey_manager.unregister()
            executor.stop()
            executor.wait_for_idle(timeout=2.0)
            safety.reset_hardware_state()
            if not input_dispatcher.shutdown(timeout=2.0):
                logger.warning("SYSTEM", "Input dispatcher did not stop before UI shutdown.")
        except Exception as e:
            logger.error_detailed("SYSTEM", f"Shutdown error: {e}", error_type=type(e).__name__)
        try:
            self.quit()
        except Exception:
            pass
        self.destroy()


def main():
    import signal
    app = DeskPilotApp()

    def _sigint_handler(_sig, _frame):
        try:
            app._closing = True
            app._ui_actions.put("close")
            app.quit()
        except Exception:
            pass

    try:
        signal.signal(signal.SIGINT, _sigint_handler)
    except Exception:
        pass

    try:
        app.mainloop()
    except (KeyboardInterrupt, SystemExit):
        pass
    finally:
        try:
            app._on_close()
        except Exception:
            pass


if __name__ == "__main__":
    main()
