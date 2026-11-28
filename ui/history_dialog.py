"""
DeskPilot - Code Session History Dialog
Displays recently pasted, opened, and saved code snippets along with their last stopped line
and allows instant restoring or continuing directly from the stopped line.
"""

from typing import Callable, Optional
import customtkinter as ctk
from tkinter import messagebox

from utils.history_manager import history_manager
from ui.icons import get_icon, get_app_ico_path, get_window_photo_icon


class HistoryDialog(ctk.CTkToplevel):
    """Modal window browsing saved and unsaved pasted session history."""

    def __init__(
        self,
        parent,
        on_open_entry: Callable[[dict, bool], None],
    ):
        super().__init__(parent)
        self.on_open_entry = on_open_entry
        self.title("DeskPilot – Code History & Stopped Sessions")
        self.geometry("760x560")
        self.minsize(620, 420)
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

        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self._build_header()
        self._build_list()
        self._populate()

    def _build_header(self):
        hdr = ctk.CTkFrame(self, fg_color="#1C2029", corner_radius=0, border_width=1, border_color="#343B49", height=58)
        hdr.grid(row=0, column=0, sticky="ew")
        hdr.grid_columnconfigure(0, weight=1)

        title_box = ctk.CTkFrame(hdr, fg_color="transparent")
        title_box.grid(row=0, column=0, sticky="w", padx=16, pady=10)

        ctk.CTkLabel(
            title_box,
            text=" Code Session History",
            image=get_icon("history", "#4F8CFF", 18, master=self),
            compound="left",
            font=ctk.CTkFont(family="Segoe UI", size=16, weight="bold"),
            text_color="#E8ECF4"
        ).pack(anchor="w")

        ctk.CTkLabel(
            title_box,
            text="Auto-saved pasted & opened code (restores last stopped line automatically).",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color="#A4ADBD"
        ).pack(anchor="w")

        btn_clear = ctk.CTkButton(
            hdr,
            text="Clear History",
            height=30,
            width=105,
            fg_color="#2D1D21",
            hover_color="#3B2429",
            text_color="#EF5350",
            border_width=1,
            border_color="#6E3438",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            corner_radius=6,
            command=self._handle_clear_all
        )
        btn_clear.grid(row=0, column=1, padx=16, pady=12)

    def _build_list(self):
        self.scroll = ctk.CTkScrollableFrame(
            self,
            fg_color="#171A21",
            corner_radius=10,
            border_width=1,
            border_color="#343B49",
            scrollbar_button_color="#343B49",
            scrollbar_button_hover_color="#4F8CFF"
        )
        self.scroll.grid(row=1, column=0, sticky="nsew", padx=14, pady=14)
        self.scroll.grid_columnconfigure(0, weight=1)

    def _populate(self):
        for w in self.scroll.winfo_children():
            w.destroy()

        items = history_manager.get_history_items()
        if not items:
            ctk.CTkLabel(
                self.scroll,
                text="No code history recorded yet.\nPaste, open, or run any code in the editor and DeskPilot will remember it automatically.",
                font=ctk.CTkFont(family="Segoe UI", size=13),
                text_color="#A4ADBD",
                justify="center"
            ).pack(pady=60)
            return

        for entry in items:
            self._render_card(entry)

    def _render_card(self, entry: dict):
        card = ctk.CTkFrame(
            self.scroll,
            fg_color="#222733",
            corner_radius=10,
            border_width=1,
            border_color="#343B49"
        )
        card.pack(fill="x", padx=8, pady=6)

        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill="x", padx=14, pady=(10, 4))

        fname = entry.get("filename", "untitled.py")
        lang = entry.get("language", "Python")
        lines = entry.get("line_count", 1)
        chars = entry.get("char_count", len(entry.get("code", "")))
        updated = entry.get("updated_at", "")
        saved_lbl = "Saved" if entry.get("saved") else "Pasted / Draft"
        stopped_line = entry.get("last_stopped_line")
        stopped_idx = int(entry.get("last_stopped_char_index") or 0)

        ctk.CTkLabel(
            top,
            text=f" {fname}",
            image=get_icon("code_file", "#36CFC9", 15, master=self),
            compound="left",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            text_color="#E8ECF4"
        ).pack(side="left")

        ctk.CTkLabel(
            top,
            text=f" {lang} · {lines} lines · {chars} chars · {saved_lbl} ",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            fg_color="#272D39",
            text_color="#A4ADBD",
            corner_radius=6,
            padx=8,
            pady=2
        ).pack(side="left", padx=8)

        if stopped_idx > 0 and stopped_line:
            ctk.CTkLabel(
                top,
                text=f" Stopped at Line {stopped_line} ",
                font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
                fg_color="#382A16",
                text_color="#F5B942",
                corner_radius=6,
                padx=8,
                pady=2
            ).pack(side="left", padx=4)

        ctk.CTkLabel(
            top,
            text=updated,
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color="#7D8799"
        ).pack(side="right")

        preview_lines = (entry.get("code", "") or "").splitlines()[:3]
        preview_txt = "\n".join(preview_lines)
        if len(preview_txt) > 190:
            preview_txt = preview_txt[:190] + "..."

        ctk.CTkLabel(
            card,
            text=preview_txt or "(empty)",
            font=ctk.CTkFont(family="Consolas", size=12),
            text_color="#C5CDD9",
            fg_color="#171A21",
            corner_radius=6,
            anchor="w",
            justify="left",
            padx=10,
            pady=6
        ).pack(fill="x", padx=14, pady=(2, 8))

        btns = ctk.CTkFrame(card, fg_color="transparent")
        btns.pack(fill="x", padx=14, pady=(0, 10))

        ctk.CTkButton(
            btns,
            text="Open in Editor",
            height=30,
            width=120,
            fg_color="#272D39",
            hover_color="#323947",
            text_color="#E8ECF4",
            border_width=1,
            border_color="#4F8CFF",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            corner_radius=6,
            command=lambda e=entry: self._select(e, auto_continue=False)
        ).pack(side="left", padx=(0, 8))

        if stopped_idx > 0 and stopped_line:
            ctk.CTkButton(
                btns,
                text=f"Continue from Line {stopped_line}",
                image=get_icon("continue", "#FFFFFF", 13, master=self),
                compound="left",
                height=30,
                width=175,
                fg_color="#4F8CFF",
                hover_color="#3B7BE8",
                text_color="#FFFFFF",
                font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
                corner_radius=6,
                command=lambda e=entry: self._select(e, auto_continue=True)
            ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            btns,
            text="Delete",
            height=30,
            width=72,
            fg_color="#2D1D21",
            hover_color="#3B2429",
            text_color="#EF5350",
            border_width=1,
            border_color="#6E3438",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            corner_radius=6,
            command=lambda eid=entry.get("id", ""): self._delete_item(eid)
        ).pack(side="right")

    def _select(self, entry: dict, auto_continue: bool):
        self.destroy()
        if self.on_open_entry:
            self.on_open_entry(entry, auto_continue)

    def _delete_item(self, item_id: str):
        history_manager.delete_item(item_id)
        self._populate()

    def _handle_clear_all(self):
        if messagebox.askyesno("Clear Code History", "Remove all saved code history entries?", parent=self):
            history_manager.clear_history()
            self._populate()
