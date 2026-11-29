"""
DeskPilot - Interactive Button Guide & Animated Walkthrough Dialog
Explains every toolbar button, editor control, automation option, mouse style,
and action dock button in order with rich live Canvas animations per step.
"""

import math
import tkinter as tk
from typing import List, Dict, Any
import customtkinter as ctk

from ui.icons import get_icon, get_app_ico_path, get_window_photo_icon
from ui.button_styles import make_pill_button


GUIDE_STEPS: List[Dict[str, Any]] = [
    {
        "id": "file_new_open",
        "title": "1. New & Open Files",
        "icon": "open_file",
        "subtitle": "Toolbar Left · Create Blank Script or Load Smoothly",
        "details": (
            "• New Button: Clears the active buffer, resets any checkpoint or stopped line marker, and prepares an empty untitled script.\n"
            "• Open Button: Supports .py, .js, .html, .css, .sql, and .txt files. Files above 128 KB load off the main UI thread with incremental syntax highlighting so DeskPilot never hangs or says Not Responding.\n"
            "• New Tab (+) Button (Editor Header): Quick shortcut beside the filename badge to start a blank script anytime."
        ),
        "anim": "file_new_open",
    },
    {
        "id": "save_history",
        "title": "2. Save (F9) & Session History",
        "icon": "history",
        "subtitle": "Toolbar Left · Disk Save + Automatic Draft & Pasted Recovery",
        "details": (
            "• Save Button (F9): Saves your current editor content to disk and updates the active filename tab.\n"
            "• Auto-Persist Drafts: Even if you paste code without saving and close DeskPilot, reopening automatically restores your last code buffer.\n"
            "• History Button: Opens the Code Session History window listing up to 25 saved and pasted drafts with timestamps, language badges, and last stopped lines so you can reopen or continue with one click."
        ),
        "anim": "save_history",
    },
    {
        "id": "auto_pause_guard",
        "title": "3. Auto Pause Focus Guard (VS Code & Notepad)",
        "icon": "shield",
        "subtitle": "Toolbar Right Beside Rest · Prevents Typing Into Other Apps",
        "details": (
            "• Auto Pause: ON / OFF Toggle: Positioned directly beside the Rest button in the toolbar.\n"
            "• Focus Protection: When enabled during live typing, DeskPilot checks the active foreground window every 250ms. If you switch away from VS Code or Notepad (for example, opening WhatsApp, a browser, or Windows Search), typing pauses automatically so code is never sent into the wrong window.\n"
            "• Safe Resume: Refocus VS Code or Notepad and press F7 (or Resume) to continue from the exact paused character."
        ),
        "anim": "auto_pause",
    },
    {
        "id": "continue_stopped",
        "title": "4. Continue Last Stopped Line",
        "icon": "continue",
        "subtitle": "Toolbar Center · Highlighted Amber Line Recovery",
        "details": (
            "• Automatic Stopped Marker: Whenever you Stop (F8) or close DeskPilot mid-run, the exact character offset and line number are saved and highlighted in warm amber in the editor and gutter.\n"
            "• Resume L<N> Tactile Button: Turns bright blue whenever a partial session is available. Clicking it automatically sets your checkpoint to the stopped position and launches automation cleanly from that exact line.\n"
            "• Auto-Clears on Completion: Once typing reaches 100%, the stopped highlight clears automatically."
        ),
        "anim": "continue_stopped",
    },
    {
        "id": "estimated_clock",
        "title": "5. Estimated Time & Finish Clock",
        "icon": "clock",
        "subtitle": "Toolbar Badge · Rest ON vs OFF Comparison + 10h+ Date ETA",
        "details": (
            "• Unified Toolbar Badge: Displays estimated duration (HH:MM:SS) plus wall-clock finish time (e.g. 11:48 PM, or +1d / Tomorrow date automatically for runs >= 10 hours).\n"
            "• Rest ON vs Rest OFF Comparison: Shows side-by-side finish times for BOTH Rest Breaks ON and Rest Breaks OFF in the toolbar pill, hover tooltip, and click popup breakdown.\n"
            "• Smart Sampling: Accounts for your active CPS speed, Dynamic Character Difficulty, 4–7 Enter mouse pauses, Rest Breaks, and Startup Countdown — staying fast even on 100k+ char files."
        ),
        "anim": "clock_eta",
    },
    {
        "id": "rest_guide_settings",
        "title": "6. Rest Toggle, Auto Pause, Guide & Split Panel",
        "icon": "settings",
        "subtitle": "Toolbar Right · Break Toggle, Focus Guard & Resizable Workspace",
        "details": (
            "• Rest: ON / OFF Pill: Toggles automatic human coffee/rest breaks directly from the toolbar without opening Settings.\n"
            "• Auto Pause: ON / OFF Pill: Protects active typing by pausing automatically if focus leaves VS Code or Notepad.\n"
            "• Guide Button: Opens this interactive animated button reference anytime.\n"
            "• Settings Button (Ctrl+,) & Expand (Editor Header): Shows or collapses the right-side Settings Panel. Drag the vertical center divider left or right to resize Editor vs Settings widths."
        ),
        "anim": "split_panel",
    },
    {
        "id": "editor_controls",
        "title": "7. Language, Indent, Font Size & Copy",
        "icon": "code_file",
        "subtitle": "Editor Header · Syntax Highlighting & Visual Comfort",
        "details": (
            "• Language Selector: Switch between Python, JavaScript, HTML, CSS, SQL, and Plain Text Pygments syntax lexers.\n"
            "• Indent Width (2 / 4 / 8): Controls spaces inserted per Tab key and smart-indent alignment tab width.\n"
            "• Font Size Dropdown (10px–Custom...): Synchronizes editor code font size (default 10px) and line-number gutter width immediately (range 10px–32px).\n"
            "• Copy Code Icon: Copies the entire editor text to your clipboard with green confirmation flash."
        ),
        "anim": "editor_controls",
    },
    {
        "id": "speed_cadence",
        "title": "8. Speed, Presets & Difficulty Mode",
        "icon": "bolt",
        "subtitle": "Settings → Auto Tab · Custom CPS & Realistic Rhythm",
        "details": (
            "• Typing Speed Slider & Presets (1.0–3.5 CPS or Custom): Set any exact characters-per-second rate or pick quick chips.\n"
            "• Dynamic Character Difficulty: Exclusively active cadence mode — scales each keystroke naturally by physical QWERTY keyboard row (Home Row fastest, Top/Bottom slower, Numbers/Symbols slowest) plus natural punctuation pauses.\n"
            "• Fine Delays: Tune exact millisecond pauses after punctuation and newlines."
        ),
        "anim": "speed_difficulty",
    },
    {
        "id": "mistakes_alignment",
        "title": "9. Human Mistakes & VS Code Alignment",
        "icon": "keyboard",
        "subtitle": "Settings → Auto Tab · Authentic Typos & Zero-Drift Indent",
        "details": (
            "• Human Mistake Simulator: Choose Both (Words + Chars), Words Only (types an upcoming word, pauses, erases char-by-char), or Chars Only (adjacent QWERTY key slips erased 1-by-1).\n"
            "• Smart VS Code Alignment: When targeting VS Code, resets unpredictable IDE auto-indent cleanly to column 0 using safe Shift+Tab presses (never Backspace), then types exact source indentation verbatim — fixing multiline bracket drift (e.g. arr = [1,2,...) across Python, JS, HTML, CSS & SQL."
        ),
        "anim": "typing_typo",
    },
    {
        "id": "mouse_organic_enter",
        "title": "10. Organic Mouse & 4–7 Enter Rules",
        "icon": "mouse",
        "subtitle": "Settings → Mouse Tab · Irregular Human Cursor Paths (Zero Clicks)",
        "details": (
            "• Pure Organic Paths: Generates irregular asymmetric wrist arcs, subtle mid-flight hand corrections, and relaxed casual drifts with variable acceleration/deceleration — never straight lines, circles, zig-zags, or infinity loops.\n"
            "• 4–7 Continuous Enters: Moves naturally once after a random 4 to 7 Enters (fully customizable in Settings).\n"
            "• Consecutive Blank Lines: Automatically adds a subtle natural cursor move when multiple empty new lines appear next to each other.\n"
            "• Safe Margin Clamping & Zero Clicks: Never clicks, drags, or triggers corner failsafe."
        ),
        "anim": "organic_mouse",
    },
    {
        "id": "demo_tester",
        "title": "11. Styles & 2–33s Continuous Demo",
        "icon": "timer",
        "subtitle": "Settings → Mouse Tab · Live Cursor Style Verification",
        "details": (
            "• Natural Style Selector: Test all styles mixed randomly or isolate Organic Wrist Arc, Subtle Hand Correction, Relaxed Casual Drift, or Asymmetric Human Glide.\n"
            "• Single Natural Move Test: Click to run one live cursor movement toward safe X/Y target coordinates (or use Pick Pos with a 2s capture countdown).\n"
            "• Continuous Demo Tester (2–33s Gap): Set custom min/max second gaps and click Start Continuous Demo to observe natural mouse moves repeating until you click Stop Demo."
        ),
        "anim": "demo_tester",
    },
    {
        "id": "action_dock_safety",
        "title": "12. Action Dock (F5–F8) & Safety",
        "icon": "shield",
        "subtitle": "Bottom Dock · Tactile Execution Controls & Emergency Stop",
        "details": (
            "• START (F5): Runs your configured Startup Countdown (0s instant or custom delay in General Tab), then types into the target window.\n"
            "• Pause (F6) / Resume (F7): Pauses cleanly at the exact character boundary, releases all keys, and resumes without losing a single character (F7 also skips an active Rest Break).\n"
            "• Stop (F8): Safely halts typing, records History & amber Stopped Line highlight, and resets held keys.\n"
            "• Emergency Abort (Ctrl+Alt+Esc or Top-Left Corner): Immediately stops all threads and releases hardware inputs."
        ),
        "anim": "action_dock",
    },
]


class HowToUseDialog(ctk.CTkToplevel):
    """Interactive ordered button walkthrough with live Canvas animations."""

    def __init__(self, parent):
        super().__init__(parent)
        self.title("DeskPilot – Complete Button Guide & Animations")
        self.geometry("960x660")
        self.minsize(760, 540)
        self.configure(fg_color="#111318")
        self.transient(parent)

        try:
            ico = get_app_ico_path()
            if ico:
                self.after(20, lambda: self.iconbitmap(ico))
            self._icon_ref = get_window_photo_icon(master=self)
            self.iconphoto(False, self._icon_ref)
        except Exception:
            pass

        self._current_step = 0
        self._tick = 0
        self._anim_after_id = None
        self._step_buttons: List[ctk.CTkButton] = []

        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(1, weight=1)

        self._build_header()
        self._build_sidebar()
        self._build_content()
        self._select_step(0)
        self._run_animation_loop()

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_header(self):
        hdr = ctk.CTkFrame(self, fg_color="#1C2029", corner_radius=0, border_width=1, border_color="#343B49", height=58)
        hdr.grid(row=0, column=0, columnspan=2, sticky="ew")

        ctk.CTkLabel(
            hdr,
            text=" DeskPilot Button-by-Button Guide & Live Animations",
            image=get_icon("help", "#24B4FB", 19, master=self),
            compound="left",
            font=ctk.CTkFont(family="Segoe UI", size=16, weight="bold"),
            text_color="#E8ECF4"
        ).pack(side="left", padx=16, pady=12)

        make_pill_button(
            hdr,
            text=" Close",
            image=get_icon("close", "#E8ECF4", 12, master=self),
            compound="left",
            fill_color="#1D2330",
            hover_color="#0071E2",
            border_color="#24B4FB",
            text_color="#E8ECF4",
            width=86,
            height=32,
            corner_radius=12,
            command=self._on_close
        ).pack(side="right", padx=16, pady=12)

    def _build_sidebar(self):
        side_wrap = ctk.CTkFrame(self, fg_color="#171A21", corner_radius=10, border_width=1, border_color="#343B49", width=300)
        side_wrap.grid(row=1, column=0, sticky="nsew", padx=(14, 7), pady=14)
        side_wrap.grid_propagate(False)
        side_wrap.grid_rowconfigure(1, weight=1)
        side_wrap.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            side_wrap,
            text="All Buttons & Features (Ordered)",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            text_color="#A4ADBD"
        ).grid(row=0, column=0, sticky="w", padx=14, pady=(12, 6))

        side = ctk.CTkScrollableFrame(
            side_wrap,
            fg_color="transparent",
            scrollbar_button_color="#343B49",
            scrollbar_button_hover_color="#24B4FB"
        )
        side.grid(row=1, column=0, sticky="nsew", padx=4, pady=(0, 8))

        for idx, step in enumerate(GUIDE_STEPS):
            btn = ctk.CTkButton(
                side,
                text=f" {step['title']}",
                image=get_icon(step["icon"], "#A4ADBD", 15, master=self),
                compound="left",
                anchor="w",
                height=38,
                corner_radius=10,
                font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
                fg_color="#222733",
                hover_color="#2D3546",
                text_color="#E8ECF4",
                command=lambda i=idx: self._select_step(i)
            )
            btn.pack(fill="x", padx=6, pady=3)
            self._step_buttons.append(btn)

    def _build_content(self):
        main_card = ctk.CTkFrame(self, fg_color="#1C2029", corner_radius=10, border_width=1, border_color="#343B49")
        main_card.grid(row=1, column=1, sticky="nsew", padx=(7, 14), pady=14)
        main_card.grid_rowconfigure(1, weight=1)
        main_card.grid_columnconfigure(0, weight=1)

        top_info = ctk.CTkFrame(main_card, fg_color="transparent")
        top_info.grid(row=0, column=0, sticky="ew", padx=18, pady=(16, 8))

        self.lbl_step_title = ctk.CTkLabel(
            top_info,
            text="",
            font=ctk.CTkFont(family="Segoe UI", size=18, weight="bold"),
            text_color="#E8ECF4"
        )
        self.lbl_step_title.pack(anchor="w")

        self.lbl_step_sub = ctk.CTkLabel(
            top_info,
            text="",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color="#24B4FB"
        )
        self.lbl_step_sub.pack(anchor="w", pady=(2, 0))

        anim_wrap = ctk.CTkFrame(main_card, fg_color="#111318", corner_radius=10, border_width=1, border_color="#343B49")
        anim_wrap.grid(row=1, column=0, sticky="nsew", padx=18, pady=8)

        self.canvas = tk.Canvas(
            anim_wrap,
            bg="#111318",
            highlightthickness=0,
            bd=0,
            height=225
        )
        self.canvas.pack(fill="both", expand=True, padx=6, pady=6)

        self.lbl_details = ctk.CTkLabel(
            main_card,
            text="",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            text_color="#E8ECF4",
            justify="left",
            anchor="nw",
            wraplength=560
        )
        self.lbl_details.grid(row=2, column=0, sticky="ew", padx=18, pady=(8, 12))

        nav = ctk.CTkFrame(main_card, fg_color="transparent")
        nav.grid(row=3, column=0, sticky="ew", padx=18, pady=(0, 14))

        self.btn_prev = make_pill_button(
            nav, text="Previous", fill_color="#1D2330", hover_color="#0071E2",
            border_color="#24B4FB", text_color="#E8ECF4", width=112, height=34,
            command=lambda: self._select_step((self._current_step - 1) % len(GUIDE_STEPS))
        )
        self.btn_prev.pack(side="left")

        self.lbl_pager = ctk.CTkLabel(
            nav, text="", font=ctk.CTkFont(family="Consolas", size=12), text_color="#A4ADBD"
        )
        self.lbl_pager.pack(side="left", padx=16)

        self.btn_next = make_pill_button(
            nav, text="Next Button", fill_color="#24B4FB", hover_color="#0071E2",
            border_color="#24B4FB", text_color="#FFFFFF", width=132, height=34,
            command=lambda: self._select_step((self._current_step + 1) % len(GUIDE_STEPS))
        )
        self.btn_next.pack(side="right")

    def _select_step(self, index: int):
        self._current_step = index
        self._tick = 0
        step = GUIDE_STEPS[index]
        self.lbl_step_title.configure(text=step["title"])
        self.lbl_step_sub.configure(text=step["subtitle"])
        self.lbl_details.configure(text=step["details"])
        self.lbl_pager.configure(text=f"Step {index + 1} / {len(GUIDE_STEPS)}")

        for i, btn in enumerate(self._step_buttons):
            ic_name = GUIDE_STEPS[i]["icon"]
            if i == index:
                btn.configure(
                    fg_color="#1899D6",
                    text_color="#FFFFFF",
                    image=get_icon(ic_name, "#FFFFFF", 15, master=self)
                )
            else:
                btn.configure(
                    fg_color="#222733",
                    text_color="#A4ADBD",
                    image=get_icon(ic_name, "#A4ADBD", 15, master=self)
                )

    def _run_animation_loop(self):
        if not self.winfo_exists():
            return
        try:
            self._draw_anim_frame()
        except Exception:
            pass
        self._tick += 1
        self._anim_after_id = self.after(55, self._run_animation_loop)

    def _draw_anim_frame(self):
        c = self.canvas
        c.delete("all")
        w = max(420, c.winfo_width())
        h = max(190, c.winfo_height())
        t = self._tick
        anim_kind = GUIDE_STEPS[self._current_step]["anim"]

        if anim_kind == "file_new_open":
            phase = (t // 40) % 2
            c.create_text(w * 0.5, 20, text="New Script Reset & Non-Blocking Async File Loader", fill="#24B4FB", font=("Segoe UI", 11, "bold"))
            b1 = "#24B4FB" if phase == 0 else "#222733"
            b2 = "#24B4FB" if phase == 1 else "#222733"
            c.create_rectangle(42, 46, 150, 82, fill=b1, outline="#24B4FB", width=2)
            c.create_text(96, 64, text="New", fill="#FFFFFF", font=("Segoe UI", 11, "bold"))
            c.create_rectangle(166, 46, 278, 82, fill=b2, outline="#24B4FB", width=2)
            c.create_text(222, 64, text="Open File", fill="#FFFFFF", font=("Segoe UI", 11, "bold"))
            c.create_rectangle(42, 98, w - 42, h - 22, fill="#171A21", outline="#343B49", width=2)
            if phase == 0:
                c.create_text(60, 128, anchor="w", text="// Ready: untitled.py (cleared cleanly)", fill="#A4ADBD", font=("Consolas", 12))
            else:
                pct = ((t % 40) / 40.0)
                c.create_rectangle(60, 118, w - 60, 134, fill="#222733", outline="#343B49")
                c.create_rectangle(62, 120, 62 + (w - 124) * pct, 132, fill="#22C55E", outline="")
                c.create_text(60, 154, anchor="w", text=f"Streaming large_module.py off UI thread... {int(pct * 100)}%", fill="#36CFC9", font=("Consolas", 11, "bold"))

        elif anim_kind == "save_history":
            c.create_text(w * 0.5, 20, text="Save (F9) + Persistent Saved & Pasted Session History", fill="#36CFC9", font=("Segoe UI", 11, "bold"))
            cards = [
                ("api_worker.py", "Stopped L24 · Resume Ready", "#F5B942"),
                ("pasted_snippet.py", "Unsaved Draft Auto-Restored", "#24B4FB"),
                ("deploy.js", "Saved & Completed", "#22C55E"),
            ]
            sel = (t // 24) % len(cards)
            for i, (fn, badge, col) in enumerate(cards):
                y = 44 + i * 48
                c.create_rectangle(40, y, w - 40, y + 38, fill="#222733", outline=col if i == sel else "#343B49", width=2 if i == sel else 1)
                c.create_text(58, y + 19, anchor="w", text=fn, fill="#E8ECF4", font=("Segoe UI", 12, "bold"))
                c.create_text(w - 58, y + 19, anchor="e", text=badge, fill=col, font=("Segoe UI", 11, "bold"))

        elif anim_kind == "auto_pause":
            c.create_text(w * 0.5, 20, text="Auto Pause Focus Guard — Only Types Into VS Code or Notepad", fill="#C4B5FD", font=("Segoe UI", 11, "bold"))
            other_active = (t // 24) % 2 == 1
            # Left box: VS Code / Notepad
            c.create_rectangle(36, 52, w * 0.46, 134, fill="#162B22" if not other_active else "#171A21",
                               outline="#22C55E" if not other_active else "#343B49", width=2)
            c.create_text(w * 0.25, 82, text="VS Code / Notepad", fill="#22C55E" if not other_active else "#A4ADBD", font=("Segoe UI", 12, "bold"))
            c.create_text(w * 0.25, 110, text="TYPING ACTIVE" if not other_active else "Unfocused", fill="#E8ECF4", font=("Segoe UI", 10))
            # Right box: WhatsApp / Windows Search
            c.create_rectangle(w * 0.54, 52, w - 36, 134, fill="#382A16" if other_active else "#171A21",
                               outline="#F5B942" if other_active else "#343B49", width=2)
            c.create_text(w * 0.75, 82, text="WhatsApp / Search", fill="#F5B942" if other_active else "#A4ADBD", font=("Segoe UI", 12, "bold"))
            c.create_text(w * 0.75, 110, text="AUTO-PAUSED!" if other_active else "Inactive", fill="#FDE68A" if other_active else "#64748b", font=("Segoe UI", 10, "bold"))
            c.create_text(w * 0.5, 170, text="Switch away -> instant Pause · Return & press F7 to Resume safely", fill="#A4ADBD", font=("Segoe UI", 11))

        elif anim_kind == "continue_stopped":
            c.create_text(w * 0.5, 20, text="Amber Stopped Highlight -> One-Click Continue Recovery", fill="#F5B942", font=("Segoe UI", 11, "bold"))
            lines = ["def pipeline():", "    load_env()", "    sync_records()", "    emit_report()"]
            step_t = t % 48
            cur = 2 if step_t < 20 else min(3, 2 + (step_t - 20) // 14)
            for i, ln in enumerate(lines):
                y = 48 + i * 28
                if i == 2 and step_t < 20:
                    c.create_rectangle(36, y - 10, w - 36, y + 14, fill="#382A16", outline="#F5B942", width=2)
                elif i == cur and step_t >= 20:
                    c.create_rectangle(36, y - 10, w - 36, y + 14, fill="#162D42", outline="#1CB0F6", width=2)
                c.create_text(52, y + 2, anchor="w", text=f"{i+1}  {ln}", fill="#E8ECF4", font=("Consolas", 12))
            depress = 3 if 15 <= step_t <= 22 else 0
            c.create_rectangle(w * 0.5 - 95, 162, w * 0.5 + 95, 198, fill="#1175A6", outline="")
            c.create_rectangle(w * 0.5 - 95, 158 + depress, w * 0.5 + 95, 192 + depress, fill="#1899D6", outline="#1CB0F6")
            c.create_text(w * 0.5, 175 + depress, text="Resume L3", fill="#FFFFFF", font=("Segoe UI", 12, "bold"))

        elif anim_kind == "clock_eta":
            c.create_text(w * 0.5, 20, text="Rest ON vs Rest OFF Completion + 10h+ Calendar Date ETA", fill="#38BDF8", font=("Segoe UI", 11, "bold"))
            pct = ((t * 2) % 100) / 100.0
            c.create_rectangle(44, 46, w - 44, 96, fill="#152232", outline="#38BDF8", width=2)
            rem_h = 10 + int((1.0 - pct) * 2)
            rem_m = int((1.0 - pct) * 55) % 60
            c.create_text(w * 0.5, 63, text=f"{rem_h:02d}:{rem_m:02d}:12 · ON +1d 8:42 AM | OFF +1d 7:18 AM", fill="#E8ECF4", font=("Consolas", 12, "bold"))
            c.create_text(w * 0.5, 84, text="Includes +1d / Today date automatically for 10+ hr runs", fill="#36CFC9", font=("Segoe UI", 10))
            c.create_rectangle(56, 118, w - 56, 138, fill="#171A21", outline="#343B49", width=2)
            c.create_rectangle(58, 120, 58 + (w - 116) * pct, 136, fill="#16A34A", outline="")
            c.create_text(w * 0.5, 166, text="Click Est Time badge anytime for Rest ON vs Rest OFF breakdown", fill="#A4ADBD", font=("Segoe UI", 11))

        elif anim_kind == "split_panel":
            c.create_text(w * 0.5, 20, text="Resizable Split Divider + Rest Break Countdown Toggle", fill="#22C55E", font=("Segoe UI", 11, "bold"))
            split_x = w * (0.48 + 0.14 * math.sin(t * 0.08))
            c.create_rectangle(36, 48, split_x - 4, h - 24, fill="#171A21", outline="#343B49", width=2)
            c.create_text((36 + split_x) * 0.5, h * 0.54, text="Code Editor", fill="#36CFC9", font=("Segoe UI", 13, "bold"))
            c.create_rectangle(split_x - 2, 54, split_x + 2, h - 30, fill="#24B4FB", outline="")
            c.create_rectangle(split_x + 6, 48, w - 36, h - 24, fill="#1C2029", outline="#343B49", width=2)
            c.create_text((split_x + w - 36) * 0.5, h * 0.54, text="Settings Panel", fill="#E8ECF4", font=("Segoe UI", 13, "bold"))

        elif anim_kind == "editor_controls":
            sz = 12 + int(4 * (0.5 + 0.5 * math.sin(t * 0.15)))
            langs = [("Python", "def run(x): return x * 2", "#facc15"), ("JavaScript", "const res = await fetch(url);", "#f59e0b"), ("HTML", "<main class='app'>Hello</main>", "#f97316")]
            l_name, code_sample, l_col = langs[(t // 35) % len(langs)]
            c.create_text(w * 0.5, 20, text=f"Language: {l_name}   ·   Dynamic Font: {sz}px   ·   Copy Flash", fill="#36CFC9", font=("Segoe UI", 11, "bold"))
            c.create_rectangle(36, 48, w - 36, h - 24, fill="#171A21", outline=l_col, width=2)
            c.create_text(58, h * 0.55, anchor="w", text=code_sample, fill="#E8ECF4", font=("Consolas", sz, "bold"))

        elif anim_kind == "speed_difficulty":
            c.create_text(w * 0.5, 20, text="Dynamic Character Difficulty Pacing (Active Mode)", fill="#24B4FB", font=("Segoe UI", 11, "bold"))
            pos = (t % 45) / 45.0
            c.create_text(54, 66, anchor="w", text="Home Row:", fill="#22C55E", font=("Segoe UI", 11, "bold"))
            for i in range(6):
                col = "#22C55E" if i / 6.0 <= pos else "#222733"
                c.create_rectangle(170 + i * 32, 54, 196 + i * 32, 78, fill=col, outline="#22C55E")
            c.create_text(54, 120, anchor="w", text="Symbols:", fill="#36CFC9", font=("Segoe UI", 11, "bold"))
            widths = [46, 38, 52, 42, 48, 56]
            x_cur = 170
            for i, bw in enumerate(widths):
                col = "#36CFC9" if i / 6.0 <= pos else "#222733"
                c.create_rectangle(x_cur, 108, x_cur + bw, 132, fill=col, outline="#36CFC9")
                x_cur += bw + 6
            c.create_text(w * 0.5, 168, text="Easy letters type quickly · Number-row & symbols pause naturally", fill="#A4ADBD", font=("Segoe UI", 11))

        elif anim_kind == "typing_typo":
            c.create_text(w * 0.5, 20, text="Human Word/Char Mistake -> Backspace 1-by-1 + VS Code Alignment", fill="#F5B942", font=("Segoe UI", 11, "bold"))
            seq = [
                ("arr = [1, 2,", "#E8ECF4"), ("arr = [1, 2, wron", "#EF5350"),
                ("arr = [1, 2, wro", "#F5B942"), ("arr = [1, 2, wr", "#F5B942"),
                ("arr = [1, 2, ", "#F5B942"), ("arr = [1, 2, 3]\nprint(arr)", "#22C55E"),
            ]
            txt, col = seq[(t // 9) % len(seq)]
            c.create_rectangle(36, 48, w - 36, h - 24, fill="#171A21", outline="#343B49", width=2)
            cursor = "|" if (t // 4) % 2 == 0 else ""
            c.create_text(56, h * 0.55, anchor="w", text=txt + cursor, fill=col, font=("Consolas", 14, "bold"))

        elif anim_kind == "organic_mouse":
            mode = (t // 55) % 4
            cy = h * 0.55
            names = ["Organic Wrist Arc", "Subtle Hand Correction", "Relaxed Casual Drift", "Asymmetric Human Glide"]
            c.create_text(w * 0.5, 20, text=f"{names[mode]} · 4–7 Continuous Enters & Consecutive Blank Lines", fill="#36CFC9", font=("Segoe UI", 11, "bold"))
            pts = []
            max_i = (t % 55) + 4
            for i in range(max_i):
                u = i / 55.0
                prog = 10 * (u ** 3) - 15 * (u ** 4) + 6 * (u ** 5)
                px = 52 + (w - 104) * prog
                if mode == 0:
                    py = cy - math.sin(u * math.pi) * 42 * (1.0 - 0.25 * u)
                elif mode == 1:
                    py = cy + (math.sin(u * math.pi) * 30 - math.sin(u * 2.0 * math.pi) * 16)
                elif mode == 2:
                    py = cy + math.sin(u * math.pi) * 28 + math.sin(u * 3.1) * 7
                else:
                    py = cy - (math.sin((u ** 0.7) * math.pi) * 44)
                pts.append((px, py))
            for i in range(1, len(pts)):
                c.create_line(pts[i - 1][0], pts[i - 1][1], pts[i][0], pts[i][1], fill="#24B4FB", width=2)
            hx, hy = pts[-1]
            c.create_oval(hx - 7, hy - 7, hx + 7, hy + 7, fill="#22C55E", outline="#FFFFFF", width=2)

        elif anim_kind == "demo_tester":
            c.create_text(w * 0.5, 20, text="Continuous Demo Cursor Tester (2–33s Custom Gaps Until Stop)", fill="#22C55E", font=("Segoe UI", 11, "bold"))
            cycle = t % 60
            if cycle < 32:
                u = cycle / 32.0
                prog = 10 * (u ** 3) - 15 * (u ** 4) + 6 * (u ** 5)
                cx = 70 + (w - 140) * prog
                cy = 105 - math.sin(u * math.pi) * 35
                c.create_text(w * 0.5, 56, text="Moving cursor naturally along random safe path...", fill="#36CFC9", font=("Segoe UI", 12, "bold"))
                c.create_oval(cx - 8, cy - 8, cx + 8, cy + 8, fill="#1CB0F6", outline="#FFFFFF", width=2)
            else:
                rem = max(1, 14 - (cycle - 32) // 2)
                c.create_text(w * 0.5, 96, text=f"Waiting {rem}s before next random natural move...", fill="#F5B942", font=("Consolas", 13, "bold"))
            c.create_rectangle(w * 0.5 - 80, 148, w * 0.5 + 80, 182, fill="#D94343", outline="#EF5350", width=2)
            c.create_text(w * 0.5, 165, text="Stop Demo", fill="#FFFFFF", font=("Segoe UI", 11, "bold"))

        else:  # action_dock
            c.create_text(w * 0.5, 20, text="F5 START · F6 Pause · F7 Resume · F8 Stop · Ctrl+Alt+Esc Abort", fill="#24B4FB", font=("Segoe UI", 11, "bold"))
            states = [("F5 START", "#1899D6"), ("F6 Pause", "#24B4FB"), ("F7 Resume", "#1CB0F6"), ("F8 Stop", "#D94343")]
            idx = (t // 20) % len(states)
            bw = (w - 110) / 4
            for i, (lbl, col) in enumerate(states):
                x0 = 40 + i * (bw + 10)
                active = (i == idx)
                c.create_rectangle(x0, 72, x0 + bw, 134, fill=col if active else "#222733", outline=col, width=2)
                c.create_text(x0 + bw * 0.5, 103, text=lbl, fill="#FFFFFF" if active else "#E8ECF4", font=("Segoe UI", 11, "bold"))

    def _on_close(self):
        if self._anim_after_id:
            try:
                self.after_cancel(self._anim_after_id)
            except Exception:
                pass
            self._anim_after_id = None
        self.destroy()
