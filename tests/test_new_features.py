"""
DeskPilot – Comprehensive Feature Regression & Upgrade Test Suite
Covers:
  1. DJ taskbar/window icon assets & Pillow rendering.
  2. Template selector removal & header button tooltips.
  3. Wall-clock completion ETA formatting (hh:mm AM/PM) & UI badges.
  4. Python (home.txt pattern) & Multi-Language VS Code alignment without backspace/drift.
  5. Natural human mouse paths (natural_arc, s_curve, drift_glide, gentle_meander) without zig-zag or infinity loops.
  6. Asynchronous non-blocking highlighting & large-file set_code responsiveness.
  7. Session history persistence (unsaved drafts + stopped line highlight + Continue feature).
  8. Interactive HowToUseDialog & HistoryDialog UI instantiation and cleanup.
"""

import os
import re
import sys
import time
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from automation.keyboard_controller import keyboard_ctrl
from automation.mouse_controller import mouse_ctrl
from automation.timing_controller import timing_controller
from utils.history_manager import HistoryManager
from ui.icons import get_app_ico_path, get_app_logo_image, get_window_photo_icon
from ui.ide_editor import IDECodeEditor
from ui.guide_dialog import HowToUseDialog, GUIDE_STEPS
from ui.history_dialog import HistoryDialog


class TestNewDeskPilotFeatures(unittest.TestCase):
    """Tests covering all newly added DeskPilot usability, alignment, mouse & session features."""

    def test_dj_icon_assets_and_loaders(self):
        """Verify taskbar uses photos.ico while dj_icon.png stays intact and renders properly."""
        ico = get_app_ico_path()
        self.assertIsNotNone(ico)
        self.assertTrue(Path(ico).is_file())
        self.assertEqual(Path(ico).name, "photos.ico")
        png_path = Path(ico).parent / "dj_icon.png"
        self.assertTrue(png_path.is_file())
        logo = get_app_logo_image(26)
        self.assertIsNotNone(logo)

    def test_wall_clock_completion_time_format(self):
        """Verify format_completion_clock produces hh:mm AM/PM strings."""
        clock_str = timing_controller.format_completion_clock(125)
        self.assertRegex(clock_str, r"^\d{1,2}:\d{2}\s(AM|PM)$")

    def test_vscode_python_home_txt_and_multilang_alignment(self):
        """Verify VS Code target normalizes multiline bracket / if-elif / JS / HTML indent cleanly without backspace."""
        python_home_sample = (
            "arr = [1,2,3,4,5,\n"
            "6,7,8,9,10]\n"
            "print(arr)\n"
            "if a == 3:\n"
            "    print('a=3')\n"
            "elif a == 2:\n"
            "    print('a=2')\n"
        )
        typed = []
        hotkey_calls = []
        press_calls = []
        with patch.object(keyboard_ctrl, "type_character", side_effect=lambda ch, **kw: typed.append(ch) or True), \
             patch("automation.keyboard_controller.pyautogui.hotkey", side_effect=lambda *a: hotkey_calls.append(a)), \
             patch("automation.keyboard_controller.pyautogui.press", side_effect=lambda *a: press_calls.append(a)), \
             patch("automation.safety.safety.interruptible_sleep", return_value=True):
            ok = keyboard_ctrl.type_text(
                python_home_sample,
                speed_cps=100.0,
                exact_speed=True,
                base_delay=0.0,
                smart_indent=True,
                target_window="VS Code",
            )
            self.assertTrue(ok)

        self.assertEqual("".join(typed), python_home_sample)
        # Must use Shift+Tab clears after Enter over lines where VS Code auto-indents, never Backspace
        self.assertTrue(any(c == ("shift", "tab") for c in hotkey_calls))
        self.assertFalse(any(c == ("backspace",) for c in press_calls))

        html_sample = (
            "<div>\n"
            "    <p>Hello</p>\n"
            "</div>\n"
        )
        typed_html = []
        with patch.object(keyboard_ctrl, "type_character", side_effect=lambda ch, **kw: typed_html.append(ch) or True), \
             patch("automation.keyboard_controller.pyautogui.hotkey"), \
             patch("automation.keyboard_controller.pyautogui.press"), \
             patch("automation.safety.safety.interruptible_sleep", return_value=True):
            self.assertTrue(
                keyboard_ctrl.type_text(
                    html_sample,
                    speed_cps=100.0,
                    exact_speed=True,
                    base_delay=0.0,
                    smart_indent=True,
                    target_window="VS Code",
                )
            )
        self.assertEqual("".join(typed_html), html_sample)

    def test_mouse_varied_shapes_stay_in_bounds_and_never_click(self):
        """Verify natural organic mouse trajectories vary across identical points, settle cleanly, and forbid zigzag/infinity."""
        natural_styles = ("organic_arc", "subtle_correction", "casual_drift", "asym_glide")
        for shape in natural_styles:
            pts_a = mouse_ctrl._build_shape_waypoints(200, 200, 1200, 750, 1920, 1080, 45, shape)
            pts_b = mouse_ctrl._build_shape_waypoints(200, 200, 1200, 750, 1920, 1080, 45, shape)
            self.assertEqual(len(pts_a), 45)
            # Every trip between identical endpoints must vary slightly like a human hand
            self.assertNotEqual(pts_a, pts_b)
            # Final waypoint converges cleanly near destination without overshoot
            fx, fy = pts_a[-1]
            self.assertLessEqual(abs(fx - 1200), 6)
            self.assertLessEqual(abs(fy - 750), 6)
            for px, py in pts_a:
                self.assertGreaterEqual(px, 12)
                self.assertLessEqual(px, 1908)
                self.assertGreaterEqual(py, 12)
                self.assertLessEqual(py, 1068)

        for _ in range(30):
            step = timing_controller.generate_line_mouse_step(500, 500, 1920, 1080)
            self.assertIn(step.get("shape"), natural_styles)
            self.assertNotIn(step.get("shape"), ("zigzag", "infinity", "house_fly"))

    def test_executor_4_to_7_enter_and_consecutive_empty_line_mouse_triggers(self):
        """Verify mouse triggers once every 4-7 enters and also when consecutive blank lines appear."""
        from automation.sequence_executor import SequenceExecutor
        exec_inst = SequenceExecutor()

        # 1. Consecutive empty lines trigger
        moves_blank = []
        action_blank = {
            "type": "type_code",
            "text": "x = 1\n\n\ny = 2\n",
            "speed": 0.001,
            "use_difficulty": False,
            "exact_speed": True,
            "line_mouse_enabled": True,
            "min_lines": 4,
            "max_lines": 7,
            "natural_line_mouse": True,
            "random_pause_enabled": False,
            "smart_indent": False,
        }
        with patch.object(keyboard_ctrl, "type_character", return_value=True), \
             patch("automation.keyboard_controller.safety.interruptible_sleep", return_value=True), \
             patch.object(mouse_ctrl, "natural_line_mouse_move", side_effect=lambda: moves_blank.append(True) or True):
            self.assertTrue(exec_inst._execute_single_action(action_blank))
        self.assertGreaterEqual(len(moves_blank), 1, "Consecutive empty lines must trigger a natural mouse move.")

        # 2. Continuous 12 lines with default 4..7 enter interval -> 1..3 moves (never on every line)
        moves_cont = []
        action_cont = {
            "type": "type_code",
            "text": "\n".join(f"v_{i} = {i}" for i in range(1, 13)) + "\n",
            "speed": 0.001,
            "use_difficulty": False,
            "exact_speed": True,
            "line_mouse_enabled": True,
            "min_lines": 4,
            "max_lines": 7,
            "natural_line_mouse": True,
            "random_pause_enabled": False,
            "smart_indent": False,
        }
        with patch.object(keyboard_ctrl, "type_character", return_value=True), \
             patch("automation.keyboard_controller.safety.interruptible_sleep", return_value=True), \
             patch.object(mouse_ctrl, "natural_line_mouse_move", side_effect=lambda: moves_cont.append(True) or True):
            self.assertTrue(exec_inst._execute_single_action(action_cont))
        self.assertGreaterEqual(len(moves_cont), 1)
        self.assertLessEqual(len(moves_cont), 3)

    def test_history_manager_persists_unsaved_drafts_and_stopped_line(self):
        """Verify HistoryManager persists unsaved pasted code, stopped char/line, and survives reload."""
        with tempfile.TemporaryDirectory() as tmp:
            hist_file = Path(tmp) / "history.json"
            hm1 = HistoryManager(history_path=hist_file)
            sample = "line1 = 1\nline2 = 2\nline3 = 3\nline4 = 4\n"
            hm1.save_session(sample, filename="pasted.py", language="Python", is_saved=False)
            idx_line3 = sample.index("line3")
            hm1.update_stopped_position(sample, "pasted.py", "Python", idx_line3, 3)

            # Simulate app restart
            hm2 = HistoryManager(history_path=hist_file)
            active = hm2.get_active_session()
            self.assertIsNotNone(active)
            self.assertEqual(active["code"], sample)
            self.assertEqual(active["last_stopped_char_index"], idx_line3)
            self.assertEqual(active["last_stopped_line"], 3)
            self.assertGreaterEqual(len(hm2.get_history_items()), 1)

            hm2.clear_stopped_position()
            cleared = hm2.get_active_session()
            self.assertEqual(cleared["last_stopped_char_index"], 0)
            self.assertIsNone(cleared["last_stopped_line"])

    def test_app_ui_features_tooltips_template_removed_clock_and_dialogs(self):
        """Verify DeskPilotApp removes template selector, attaches tooltips, highlights stopped line, and opens Guide/History."""
        from main import DeskPilotApp

        app = DeskPilotApp()
        app.update()

        # 1. Template selector removed
        self.assertFalse(hasattr(app.panel_editor, "opt_template"), "Template selector must be removed.")

        # 2. Header tooltips attached (Mark button removed in favor of auto Continue Stopped; Auto Pause beside Rest)
        for btn_name in ("btn_new", "btn_open", "btn_save", "btn_history", "btn_continue_stopped",
                         "btn_est_time", "btn_rest_pause", "btn_auto_pause", "btn_guide", "btn_settings"):
            widget = getattr(app, btn_name, None)
            self.assertIsNotNone(widget, f"Expected button '{btn_name}' on DeskPilotApp.")
            self.assertIsNotNone(getattr(widget, "_deskpilot_tooltip", None), f"Tooltip missing on {btn_name}.")
        self.assertFalse(hasattr(app, "btn_checkpoint"), "Mark checkpoint button should be removed from toolbar.")
        self.assertEqual(app.title(), "DeskPilot")

        # 3. Single unified Est time badge in Top Toolbar (no duplicate in editor footer, elapsed-only statusbar)
        app.panel_editor.set_code("x = 1\ny = 2\n", "check.py", "Python")
        app._update_estimated_time()
        est_text = app.btn_est_time.cget("text")
        self.assertRegex(est_text, r"(AM|PM)", f"Expected AM/PM finish time in badge, got: {est_text}")
        self.assertFalse(hasattr(app.panel_editor, "lbl_est_time"), "Duplicate editor footer est time must be removed.")
        self.assertFalse(hasattr(app.panel_editor, "btn_calc_time"), "Duplicate editor footer calc btn must be removed.")
        self.assertIn("Elapsed:", app.lbl_sb_time.cget("text"))
        self.assertNotIn("Ends", app.lbl_sb_time.cget("text"))

        # 4. Stopped line highlight & continue button enable
        code_txt = "a = 1\nb = 2\nc = 3\nd = 4\n"
        app.panel_editor.set_code(code_txt, "stop_test.py", "Python")
        app._last_typed_index = code_txt.index("c = 3")
        app._last_typed_line = 3
        app._record_stopped_progress()
        app.update()
        self.assertEqual(app.panel_editor.gutter.stopped_line, 3)
        self.assertGreater(len(app.panel_editor.text_widget.tag_ranges("stopped_line")), 0)
        self.assertEqual(str(app.btn_continue_stopped.cget("state")), "normal")

        # 5. Open 12-step Animated Guide dialog cleanly, cycle steps & animations, then close
        guide = HowToUseDialog(app)
        app.update()
        self.assertGreaterEqual(len(GUIDE_STEPS), 12)
        for s_idx in range(len(GUIDE_STEPS)):
            guide._select_step(s_idx)
            guide._draw_anim_frame()
        app.update()
        guide._on_close()

        # 6. Open History dialog cleanly & close
        hist_dlg = HistoryDialog(app, on_open_entry=lambda e, c: None)
        app.update()
        hist_dlg.destroy()

        # 7. Mouse tab demo gaps (2-33s default), natural style selector, and start/stop lifecycle
        import copy
        from config import DEFAULT_CONFIG
        from ui.settings_panel import InlineSettingsPanel

        self.assertEqual(DEFAULT_CONFIG["mouse"]["demo_min_seconds"], 2)
        self.assertEqual(DEFAULT_CONFIG["mouse"]["demo_max_seconds"], 33)
        self.assertEqual(DEFAULT_CONFIG["mouse"]["line_interaction"]["min_lines"], 4)
        self.assertEqual(DEFAULT_CONFIG["mouse"]["line_interaction"]["max_lines"], 7)

        fresh_panel = InlineSettingsPanel(app, config_data=copy.deepcopy(DEFAULT_CONFIG))
        self.assertEqual(fresh_panel._get_demo_gap_bounds(), (2, 33))
        self.assertTrue(hasattr(app.panel_settings, "opt_mouse_style"))
        self.assertTrue(hasattr(app.panel_settings, "btn_demo_mouse"))
        with patch.object(mouse_ctrl, "human_move_random", return_value=True):
            fresh_panel._start_demo_mouse()
            self.assertTrue(fresh_panel._demo_running)
            fresh_panel._stop_demo_mouse()
            self.assertFalse(fresh_panel._demo_running)
        fresh_panel.destroy()

        app.destroy()

    def test_est_time_over_10_hours_and_rest_on_off_comparison(self):
        """Verify >=10hr runs show date/day context and toolbar displays Rest ON vs Rest OFF comparison."""
        from datetime import datetime
        from automation.timing_controller import timing_controller
        from main import DeskPilotApp

        # 12 hours (43,200s): guaranteed >=10h (shows Today or Tomorrow/+1d depending on local hour)
        clk_12h_full = timing_controller.format_completion_clock(43200, compact=False)
        clk_12h_cmp = timing_controller.format_completion_clock(43200, compact=True)
        self.assertRegex(clk_12h_full, r"(Today|Tomorrow|\+\d+d)")
        self.assertRegex(clk_12h_full, r"(AM|PM)")
        self.assertRegex(clk_12h_cmp, r"(Today|\+\d+d|\w{3} \d{2})")

        # 36 hours (129,600s): guaranteed calendar day crossover
        clk_36h = timing_controller.format_completion_clock(129600, compact=True)
        self.assertRegex(clk_36h, r"(\+1d|\+2d|\w{3} \d{2})")

        # Long code on DeskPilotApp displays 'est: hh mm | upto Nhr Today/Tmrw hh:mm AM/PM' & custom numeric input + version 2.0.0
        from config import APP_VERSION
        self.assertEqual(APP_VERSION, "2.0.0")
        app = DeskPilotApp()
        app.update()
        long_code = "for i in range(100): print('DeskPilot timing check @#$')\n" * 60
        app.panel_editor.set_code(long_code, "long_run.py", "Python")
        with patch("main.save_config", return_value=True):
            app.ent_upto_hours.delete(0, "end")
            app.ent_upto_hours.insert(0, "10")
            app._on_upto_hours_changed(commit=True)
            app._update_estimated_time()
            app.update()
            badge_txt = app._get_est_full_text()
            self.assertRegex(badge_txt, r"^est:\s+\d{2}h \d{2}m \| upto 10hr (Today|Tmrw|\w{3} \d{2}) \d{1,2}:\d{2} (AM|PM)$")
            # Verify visual widget pack order: btn_est_prefix ('upto') -> ent_upto_hours -> btn_est_time ('hr hh:mm AM/PM')
            children = list(app.est_capsule.winfo_children())
            self.assertLess(children.index(app.btn_est_prefix), children.index(app.ent_upto_hours))
            self.assertLess(children.index(app.ent_upto_hours), children.index(app.btn_est_time))
            tip = getattr(app.btn_est_time, "_deskpilot_tooltip", None)
            self.assertIsNotNone(tip)
            self.assertIn("Rest ON:", tip.text)
            self.assertIn("Rest OFF:", tip.text)
            self.assertIn("upto 10hr", tip.text)

            # Custom hours numeric input changes '10' dynamically right between 'upto' and 'hr hh:mm AM/PM'
            app.ent_upto_hours.delete(0, "end")
            app.ent_upto_hours.insert(0, "8")
            app._on_upto_hours_changed(commit=True)
            app.update()
            badge_8h = app._get_est_full_text()
            self.assertIn("upto 8hr", badge_8h)

        # Verify timing_controller helpers directly (including custom hours)
        self.assertEqual(timing_controller.format_duration_hh_mm(4500), "01h 15m")
        self.assertRegex(timing_controller.format_day_clock(36000, compact=True), r"^(Today|Tmrw|\w{3} \d{2}) \d{1,2}:\d{2} (AM|PM)$")
        self.assertRegex(timing_controller.format_ten_hour_window(compact=True), r"^upto 10hr (Today|Tmrw|\w{3} \d{2}) \d{1,2}:\d{2} (AM|PM)$")
        self.assertRegex(timing_controller.format_ten_hour_window(compact=True, hours=6), r"^upto 6hr (Today|Tmrw|\w{3} \d{2}) \d{1,2}:\d{2} (AM|PM)$")

        # Verify start_deskpilot.bat resilient permission/package guards and valid requirements.txt bounds
        from pathlib import Path
        bat_txt = (Path(__file__).resolve().parent.parent / "start_deskpilot.bat").read_text(encoding="utf-8")
        self.assertIn("WindowsApps", bat_txt)
        self.assertIn("LOCALAPPDATA", bat_txt)
        self.assertIn("USER_SITE_FALLBACK", bat_txt)
        self.assertIn("ensurepip", bat_txt)
        self.assertIn("--prefer-binary", bat_txt)
        req_txt = (Path(__file__).resolve().parent.parent / "requirements.txt").read_text(encoding="utf-8")
        self.assertIn("customtkinter>=5.2.0", req_txt)
        app.destroy()

    def test_auto_pause_focus_guard_allows_only_vscode_and_notepad(self):
        """Verify Auto Pause + Auto Resume Focus Guard pauses on WhatsApp/Search and auto-resumes on VS Code."""
        from utils.window_guard import is_allowed_typing_window
        from automation.sequence_executor import ExecutionState, executor
        from main import DeskPilotApp

        with patch("utils.window_guard.get_active_window_info", return_value=(1001, "Code.exe", "main.py - Visual Studio Code")):
            ok, lbl = is_allowed_typing_window()
            self.assertTrue(ok)
            self.assertEqual(lbl, "VS Code")

        with patch("utils.window_guard.get_active_window_info", return_value=(1002, "notepad.exe", "notes.txt - Notepad")):
            ok, lbl = is_allowed_typing_window()
            self.assertTrue(ok)
            self.assertEqual(lbl, "Notepad")

        with patch("utils.window_guard.get_active_window_info", return_value=(1003, "WhatsApp.exe", "WhatsApp")):
            ok, lbl = is_allowed_typing_window()
            self.assertFalse(ok)
            self.assertIn("WhatsApp", lbl)

        with patch("utils.window_guard.get_active_window_info", return_value=(1004, "SearchHost.exe", "Search")):
            ok, lbl = is_allowed_typing_window()
            self.assertFalse(ok)
            self.assertIn("Search", lbl)

        app = DeskPilotApp()
        app.update()
        app._auto_pause_enabled = True

        # 1. Switch away to WhatsApp while RUNNING -> Auto-Pauses & marks _auto_paused_by_guard=True
        with patch.object(executor, "get_state", return_value=ExecutionState.RUNNING):
            with patch.object(executor, "pause") as mock_pause:
                with patch("utils.window_guard.get_active_window_info", return_value=(1005, "WhatsApp.exe", "WhatsApp")):
                    app._poll_auto_pause_guard()
                    mock_pause.assert_called_once()
                    self.assertTrue(app._auto_paused_by_guard)

        # 2. Switch back to VS Code while PAUSED by guard -> Auto-Resumes & clears flag
        with patch.object(executor, "get_state", return_value=ExecutionState.PAUSED):
            with patch.object(executor, "resume") as mock_resume:
                with patch("utils.window_guard.get_active_window_info", return_value=(1006, "Code.exe", "app.py - Visual Studio Code")):
                    app._poll_auto_pause_guard()
                    mock_resume.assert_called_once()
                    self.assertFalse(app._auto_paused_by_guard)

        # 3. Manual Pause (_auto_paused_by_guard=False) must NOT be auto-resumed
        with patch.object(executor, "get_state", return_value=ExecutionState.PAUSED):
            with patch.object(executor, "resume") as mock_resume:
                with patch("utils.window_guard.get_active_window_info", return_value=(1006, "Code.exe", "app.py - Visual Studio Code")):
                    app._poll_auto_pause_guard()
                    mock_resume.assert_not_called()
        app.destroy()

    def test_default_10px_font_and_difficulty_only_settings(self):
        """Verify 10px default editor font size and Difficulty-only InlineSettingsPanel."""
        import copy
        from config import DEFAULT_CONFIG
        from ui.ide_editor import IDECodeEditor
        from main import DeskPilotApp

        self.assertEqual(DEFAULT_CONFIG["editor"]["font_size"], 10)
        app = DeskPilotApp()
        app.update()
        with patch("ui.ide_editor.load_config", return_value=copy.deepcopy(DEFAULT_CONFIG)):
            fresh_ed = IDECodeEditor(app)
            self.assertEqual(fresh_ed.font_size, 10)
            fresh_ed.destroy()
        self.assertEqual(app.panel_settings.mode_var.get(), "Difficulty-Based")
        app.destroy()



if __name__ == "__main__":
    unittest.main()
