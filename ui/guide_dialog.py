"""
DeskPilot - Interactive Button Guide & Animated Walkthrough Dialog
Explains every toolbar button, editor control, and automation setting in order
with live animated Canvas demonstrations for each step.
"""

import math
import tkinter as tk
from typing import List, Dict, Any
import customtkinter as ctk

from ui.icons import get_icon, get_app_ico_path, get_window_photo_icon


GUIDE_STEPS: List[Dict[str, Any]] = [
    {
        "id": "file_controls",
        "title": "1. New, Open, Save & History",
        "subtitle": "Top Left Toolbar Controls",
        "details": (
            "• New: Clears the editor and starts a fresh untitled script.\n"
            "• Open: Loads .py, .js, .html, .css, .sql, or .txt files asynchronously so large files never freeze.\n"
            "• Save (F9): Writes your current code to disk cleanly.\n"
            "• History: Opens all previously pasted, unsaved, and saved code snippets, keeping track of where you last stopped."
        ),
        "anim": "file_history",
    },
    {
        "id": "checkpoint_continue",
        "title": "2. Checkpoint (F10) & Continue",
        "subtitle": "Resume Exact Line Recovery",
        "details": (
            "• Checkpoint (F10): Marks your active cursor line (or active typing line) so DeskPilot starts from that exact character next time.\n"
            "• Clear Checkpoint: Resets the start marker back to Line 1.\n"
            "• Continue: Automatically highlights and resumes from your last stopped line — even if you closed and reopened DeskPilot!"
        ),
        "anim": "checkpoint",
    },
    {
        "id": "estimated_clock",
        "title": "3. Estimated Time & Finish Clock",
        "subtitle": "Duration + Wall-Clock AM/PM ETA",
        "details": (
            "• Estimated Time Badge: Calculates exact completion duration (HH:MM:SS) from character difficulty, CPS speed, mouse movements, and rest pauses.\n"
            "• Clock ETA (hh:mm AM/PM): Displays the exact local clock time typing will finish if started right now.\n"
            "• Click the badge anytime for a full breakdown dialog."
        ),
        "anim": "clock_eta",
    },
    {
        "id": "rest_settings",
        "title": "4. Rest Toggle, Guide & Settings",
        "subtitle": "Top Right Utilities & Split Panel",
        "details": (
            "• Rest (ON / OFF): Toggles natural automatic human coffee/rest breaks between typing sessions.\n"
            "• Guide (?): Opens this animated step-by-step button reference.\n"
            "• Settings (Ctrl+,): Shows or collapses the adjustable right-side Settings Panel. Drag the center divider to resize Editor vs Settings width."
        ),
        "anim": "rest_break",
    },
    {
        "id": "editor_controls",
        "title": "5. Code Editor, Language & Font Size",
        "subtitle": "Centerpiece Workspace & Smart VS Code Sync",
        "details": (
            "• Language Picker: Selects Python, JavaScript, HTML, CSS, SQL, or Plain Text syntax highlighting.\n"
            "• Indent Width (2 / 4 / 8): Sets spaces per indent level.\n"
            "• Font Size Dropdown (12px–Custom): Resizes editor code and line numbers instantly.\n"
            "• Copy (⧉) & Expand (⤢): Copies full code to clipboard or maximizes editor width.\n"
            "• Auto-Highlight: Last stopped line stays highlighted in warm amber."
        ),
        "anim": "editor_zoom",
    },
    {
        "id": "speed_cadence",
        "title": "6. Speed, Difficulty & Human Mistakes",
        "subtitle": "Settings → Automation Tab",
        "details": (
            "• Typing Speed (0.5–3.5+ CPS): Slider + preset chips + custom numeric box.\n"
            "• Dynamic Difficulty vs Fixed CPS: Varies per-character timing based on finger reach/symbols, or types at steady pace.\n"
            "• Human Mistake Simulator: Randomly types adjacent character typos OR whole look-ahead words, pauses briefly, and backspaces one-by-one before typing the real code!"
        ),
        "anim": "typing_typo",
    },
    {
        "id": "mouse_shapes",
        "title": "7. Natural Human Mouse & Demo Tester",
        "subtitle": "Settings → Mouse Tab",
        "details": (
            "• Zero Clicks Guaranteed: DeskPilot never clicks, scrolls, or drags so your IDE focus never breaks.\n"
            "• Pure Natural Hand Motion: Irregular wrist arcs, subtle mid-course hand corrections, and relaxed drifts with variable speeds (zero circles, straight lines, zig-zags, or loops).\n"
            "• Smart Enter Triggers: Moves once every 4–7 continuous Enters (customizable) and after consecutive blank Enters.\n"
            "• Continuous Demo Tester: Runs random natural moves every 2–33 seconds until you click Stop."
        ),
        "anim": "mouse_shapes",
    },
    {
        "id": "action_dock",
        "title": "8. Start, Pause, Resume, Stop & Hotkeys",
        "subtitle": "Bottom Action Dock + Global Keys (F5–F10)",
        "details": (
            "• Start Automation (F5): Counts down briefly so you can focus VS Code, then begins typing line-by-line.\n"
            "• Pause (F6) / Resume (F7): Pauses at the exact character boundary (or skips an active Rest Break).\n"
            "• Stop (F8): Stops safely, releases all keys, saves your last stopped line for Continue, and records History.\n"
            "• Emergency Abort (Ctrl+Alt+Esc) or moving mouse to top-left corner stops immediately."
        ),
        "anim": "action_dock",
    },
]


class HowToUseDialog(ctk.CTkToplevel):
    """Interactive ordered button walkthrough with live Canvas animations."""

    def __init__(self, parent):
        super().__init__(parent)
        self.title("DeskPilot – How to Use & Button Guide")
        self.geometry("880x610")
        self.minsize(720, 500)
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
        hdr = ctk.CTkFrame(self, fg_color="#1C2029", corner_radius=0, border_width=1, border_color="#343B49", height=56)
        hdr.grid(row=0, column=0, columnspan=2, sticky="ew")

        ctk.CTkLabel(
            hdr,
            text=" DeskPilot Button Guide & Animated Walkthrough",
            image=get_icon("help", "#4F8CFF", 18, master=self),
            compound="left",
            font=ctk.CTkFont(family="Segoe UI", size=16, weight="bold"),
            text_color="#E8ECF4"
        ).pack(side="left", padx=16, pady=12)

        ctk.CTkButton(
            hdr,
            text="Close",
            width=80,
            height=30,
            fg_color="#272D39",
            hover_color="#323947",
            text_color="#E8ECF4",
            border_width=1,
            border_color="#343B49",
            corner_radius=6,
            command=self._on_close
        ).pack(side="right", padx=16, pady=12)

    def _build_sidebar(self):
        side = ctk.CTkFrame(self, fg_color="#171A21", corner_radius=10, border_width=1, border_color="#343B49", width=270)
        side.grid(row=1, column=0, sticky="nsew", padx=(14, 7), pady=14)
        side.grid_propagate(False)

        ctk.CTkLabel(
            side,
            text="Ordered Controls",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            text_color="#A4ADBD"
        ).pack(anchor="w", padx=14, pady=(12, 8))

        for idx, step in enumerate(GUIDE_STEPS):
            btn = ctk.CTkButton(
                side,
                text=step["title"],
                anchor="w",
                height=38,
                corner_radius=8,
                font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
                fg_color="#222733",
                hover_color="#2D3546",
                text_color="#E8ECF4",
                command=lambda i=idx: self._select_step(i)
            )
            btn.pack(fill="x", padx=10, pady=4)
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
            font=ctk.CTkFont(family="Segoe UI", size=17, weight="bold"),
            text_color="#E8ECF4"
        )
        self.lbl_step_title.pack(anchor="w")

        self.lbl_step_sub = ctk.CTkLabel(
            top_info,
            text="",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color="#36CFC9"
        )
        self.lbl_step_sub.pack(anchor="w", pady=(2, 0))

        # Live Animation Canvas
        anim_wrap = ctk.CTkFrame(main_card, fg_color="#111318", corner_radius=8, border_width=1, border_color="#343B49")
        anim_wrap.grid(row=1, column=0, sticky="nsew", padx=18, pady=8)

        self.canvas = tk.Canvas(
            anim_wrap,
            bg="#111318",
            highlightthickness=0,
            bd=0,
            height=210
        )
        self.canvas.pack(fill="both", expand=True, padx=6, pady=6)

        self.lbl_details = ctk.CTkLabel(
            main_card,
            text="",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            text_color="#E8ECF4",
            justify="left",
            anchor="nw",
            wraplength=520
        )
        self.lbl_details.grid(row=2, column=0, sticky="ew", padx=18, pady=(8, 10))

        nav = ctk.CTkFrame(main_card, fg_color="transparent")
        nav.grid(row=3, column=0, sticky="ew", padx=18, pady=(0, 14))

        self.btn_prev = ctk.CTkButton(
            nav, text="← Previous", width=110, height=34,
            fg_color="#272D39", hover_color="#323947", text_color="#E8ECF4",
            border_width=1, border_color="#343B49", corner_radius=8,
            command=lambda: self._select_step((self._current_step - 1) % len(GUIDE_STEPS))
        )
        self.btn_prev.pack(side="left")

        self.lbl_pager = ctk.CTkLabel(
            nav, text="", font=ctk.CTkFont(family="Consolas", size=12), text_color="#A4ADBD"
        )
        self.lbl_pager.pack(side="left", padx=16)

        self.btn_next = ctk.CTkButton(
            nav, text="Next Button →", width=130, height=34,
            fg_color="#4F8CFF", hover_color="#3B7BE8", text_color="#FFFFFF",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"), corner_radius=8,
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
            if i == index:
                btn.configure(fg_color="#4F8CFF", text_color="#FFFFFF")
            else:
                btn.configure(fg_color="#222733", text_color="#A4ADBD")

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
        w = max(360, c.winfo_width())
        h = max(180, c.winfo_height())
        t = self._tick
        anim_kind = GUIDE_STEPS[self._current_step]["anim"]

        if anim_kind == "mouse_shapes":
            # Animate cycling through natural human wrist arcs, S-curve adjustments, and relaxed drift glides
            mode = (t // 55) % 3
            cx, cy = w * 0.5, h * 0.54
            names = ["Natural Wrist Arc", "Smooth S-Curve Glide", "Relaxed Hand Drift"]
            c.create_text(w * 0.5, 20, text=f"Natural Motion Demo: {names[mode]} (Zero Clicks)", fill="#36CFC9", font=("Segoe UI", 11, "bold"))
            pts = []
            max_i = (t % 55) + 4
            for i in range(max_i):
                u = i / 55.0
                prog = 10 * (u ** 3) - 15 * (u ** 4) + 6 * (u ** 5)
                px = 55 + (w - 110) * prog
                if mode == 0:  # gentle single-sided wrist arc
                    py = cy - math.sin(u * math.pi) * 44
                elif mode == 1:  # natural S-curve hand correction
                    py = cy + math.sin(u * 2.0 * math.pi) * 28
                else:  # relaxed minimum-jerk drift glide
                    py = cy + math.sin(u * math.pi) * 32
                pts.append((px, py))
            for i in range(1, len(pts)):
                c.create_line(pts[i - 1][0], pts[i - 1][1], pts[i][0], pts[i][1], fill="#4F8CFF", width=2)
            hx, hy = pts[-1]
            c.create_oval(hx - 7, hy - 7, hx + 7, hy + 7, fill="#22C55E", outline="#FFFFFF", width=2)

        elif anim_kind == "typing_typo":
            # Show simulated typing -> wrong word/char -> one-by-one erase -> real word
            c.create_text(w * 0.5, 22, text="Live Simulation: Wrong Word -> Backspace 1-by-1 -> Correct Word", fill="#F5B942", font=("Segoe UI", 11, "bold"))
            seq = [
                ("const ", "#E8ECF4"), ("const re", "#E8ECF4"), ("const resp", "#E8ECF4"),
                ("const await", "#EF5350"), ("const awai", "#F5B942"), ("const awa", "#F5B942"),
                ("const aw", "#F5B942"), ("const a", "#F5B942"), ("const ", "#F5B942"),
                ("const resp = await", "#22C55E"),
            ]
            txt, col = seq[(t // 7) % len(seq)]
            c.create_rectangle(36, 52, w - 36, h - 26, fill="#171A21", outline="#343B49", width=2)
            cursor = "|" if (t // 4) % 2 == 0 else ""
            c.create_text(56, h * 0.56, anchor="w", text=txt + cursor, fill=col, font=("Consolas", 15, "bold"))

        elif anim_kind == "checkpoint":
            c.create_text(w * 0.5, 20, text="Line Highlight Recovery & Continue from Stopped Line", fill="#F5B942", font=("Segoe UI", 11, "bold"))
            lines = ["def sync():", "    data = fetch()", "    for x in data:", "        process(x)", "    return True"]
            active = 2 if (t // 20) % 2 == 0 else (2 + ((t // 6) % 3))
            y0 = 46
            for i, ln in enumerate(lines):
                y = y0 + i * 28
                if i == 2:
                    c.create_rectangle(34, y - 10, w - 34, y + 14, fill="#382A16", outline="#F5B942")
                    c.create_text(44, y + 2, anchor="w", text="▶", fill="#F5B942", font=("Consolas", 11, "bold"))
                elif i == active and active > 2:
                    c.create_rectangle(34, y - 10, w - 34, y + 14, fill="#1D2A42", outline="#4F8CFF")
                c.create_text(68, y + 2, anchor="w", text=f"{i+1}  {ln}", fill="#E8ECF4", font=("Consolas", 12))

        elif anim_kind == "clock_eta":
            c.create_text(w * 0.5, 22, text="Duration + Wall-Clock Finish Prediction (hh:mm AM/PM)", fill="#36CFC9", font=("Segoe UI", 11, "bold"))
            pct = ((t * 2) % 100) / 100.0
            c.create_rectangle(44, 64, w - 44, 92, fill="#171A21", outline="#343B49", width=2)
            c.create_rectangle(46, 66, 46 + (w - 92) * pct, 90, fill="#4F8CFF", outline="")
            rem_s = int((1.0 - pct) * 420)
            c.create_text(w * 0.5, 134, text=f"Remaining: 00:{rem_s // 60:02d}:{rem_s % 60:02d}  |  Ends: 11:48 PM", fill="#E8ECF4", font=("Consolas", 14, "bold"))

        elif anim_kind == "file_history":
            c.create_text(w * 0.5, 20, text="Auto-Saved Drafts + History Restore Across Restarts", fill="#4F8CFF", font=("Segoe UI", 11, "bold"))
            cards = [("demo.py", "Stopped Line 18", "#F5B942"), ("app.js", "Completed", "#22C55E"), ("pasted_draft.py", "Unsaved Auto-Restored", "#36CFC9")]
            sel = (t // 22) % len(cards)
            for i, (fn, badge, col) in enumerate(cards):
                y = 48 + i * 48
                outline = "#4F8CFF" if i == sel else "#343B49"
                c.create_rectangle(44, y, w - 44, y + 38, fill="#222733", outline=outline, width=2 if i == sel else 1)
                c.create_text(60, y + 19, anchor="w", text=fn, fill="#E8ECF4", font=("Segoe UI", 12, "bold"))
                c.create_text(w - 60, y + 19, anchor="e", text=badge, fill=col, font=("Segoe UI", 11, "bold"))

        elif anim_kind == "rest_break":
            c.create_text(w * 0.5, 22, text="Random Human Rest Pause -> Auto-Resume Countdown", fill="#22C55E", font=("Segoe UI", 11, "bold"))
            ang = ((t * 6) % 360)
            cx, cy = w * 0.5, 118
            c.create_oval(cx - 46, cy - 46, cx + 46, cy + 46, outline="#343B49", width=5)
            c.create_arc(cx - 46, cy - 46, cx + 46, cy + 46, start=90, extent=-ang, outline="#F5B942", width=5, style="arc")
            secs = max(0, 180 - ((t * 3) % 180))
            c.create_text(cx, cy, text=f"{secs // 60:02d}:{secs % 60:02d}", fill="#E8ECF4", font=("Consolas", 14, "bold"))

        elif anim_kind == "editor_zoom":
            sz = 12 + int(4 * (0.5 + 0.5 * math.sin(t * 0.15)))
            c.create_text(w * 0.5, 22, text=f"Dynamic Font Size Sync ({sz}px) & Multi-Language Highlight", fill="#36CFC9", font=("Segoe UI", 11, "bold"))
            c.create_rectangle(40, 48, w - 40, h - 22, fill="#171A21", outline="#343B49", width=2)
            c.create_text(58, h * 0.56, anchor="w", text="async function run() { return true; }", fill="#E8ECF4", font=("Consolas", sz, "bold"))

        else:  # action_dock
            c.create_text(w * 0.5, 22, text="F5 Start  ·  F6 Pause  ·  F7 Resume  ·  F8 Stop", fill="#4F8CFF", font=("Segoe UI", 11, "bold"))
            states = [("F5 Start", "#4F8CFF"), ("F6 Pause", "#F5B942"), ("F7 Resume", "#36CFC9"), ("F8 Stop", "#EF5350")]
            idx = (t // 18) % len(states)
            bw = (w - 110) / 4
            for i, (lbl, col) in enumerate(states):
                x0 = 40 + i * (bw + 10)
                active = (i == idx)
                c.create_rectangle(x0, 76, x0 + bw, 134, fill=col if active else "#222733", outline=col, width=2)
                c.create_text(x0 + bw * 0.5, 105, text=lbl, fill="#FFFFFF" if active else "#E8ECF4", font=("Segoe UI", 11, "bold"))

    def _on_close(self):
        if self._anim_after_id:
            try:
                self.after_cancel(self._anim_after_id)
            except Exception:
                pass
            self._anim_after_id = None
        self.destroy()
