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
        """Verify bundled DJ .ico/.png assets exist and render properly."""
        ico = get_app_ico_path()
        self.assertIsNotNone(ico)
        self.assertTrue(Path(ico).is_file())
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
        """Verify natural human mouse movement styles generate bounded points without zig-zag or infinity loops."""
        natural_styles = ("natural_arc", "s_curve", "drift_glide", "gentle_meander")
        for shape in natural_styles:
            pts = mouse_ctrl._build_shape_waypoints(200, 200, 1200, 750, 1920, 1080, 45, shape)
            self.assertEqual(len(pts), 45)
            for px, py in pts:
                self.assertGreaterEqual(px, 12)
                self.assertLessEqual(px, 1908)
                self.assertGreaterEqual(py, 12)
                self.assertLessEqual(py, 1068)
            xs = {p[0] for p in pts}
            ys = {p[1] for p in pts}
            self.assertGreater(len(xs), 10)
            self.assertGreater(len(ys), 10)

        for _ in range(30):
            step = timing_controller.generate_line_mouse_step(500, 500, 1920, 1080)
            self.assertIn(step.get("shape"), natural_styles)
            self.assertNotIn(step.get("shape"), ("zigzag", "infinity", "house_fly"))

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

        # 2. Header tooltips attached
        for btn_name in ("btn_new", "btn_open", "btn_save", "btn_history", "btn_checkpoint",
                         "btn_continue_stopped", "btn_est_time", "btn_rest_pause", "btn_guide", "btn_settings"):
            widget = getattr(app, btn_name, None)
            self.assertIsNotNone(widget, f"Expected button '{btn_name}' on DeskPilotApp.")
            self.assertIsNotNone(getattr(widget, "_deskpilot_tooltip", None), f"Tooltip missing on {btn_name}.")

        # 3. Est time badge shows hh:mm AM/PM when code exists
        app.panel_editor.set_code("x = 1\ny = 2\n", "check.py", "Python")
        app._update_estimated_time()
        est_text = app.btn_est_time.cget("text")
        self.assertRegex(est_text, r"(AM|PM)", f"Expected AM/PM finish time in badge, got: {est_text}")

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

        # 5. Open Guide dialog cleanly & close
        guide = HowToUseDialog(app)
        app.update()
        self.assertEqual(len(GUIDE_STEPS), 8)
        guide._select_step(6)
        app.update()
        guide._on_close()

        # 6. Open History dialog cleanly & close
        hist_dlg = HistoryDialog(app, on_open_entry=lambda e, c: None)
        app.update()
        hist_dlg.destroy()

        app.destroy()


if __name__ == "__main__":
    unittest.main()
