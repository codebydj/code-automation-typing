"""
DeskPilot - Keyboard Controller Module
Provides fixed-cadence letter-by-letter typing, programming symbol preservation,
and standard shortcut execution with character-level pause/resume.
"""

import time
import math
import random
import re
import threading
from typing import Callable, Optional, List, Dict, Any, Union, Tuple
import pyautogui
import pyperclip
import keyboard
from utils.logger import logger
from automation.safety import safety
from automation.input_dispatcher import input_dispatcher, serialized_input
from automation.character_mapper import character_mapper, CharacterCategory, KeyMapping


class KeyboardController:
    """Automates keyboard typing, shortcuts, and key combinations."""

    # Map of supported standard shortcuts
    STANDARD_SHORTCUTS = {
        "ctrl+a": ("ctrl", "a"),
        "ctrl+c": ("ctrl", "c"),
        "ctrl+v": ("ctrl", "v"),
        "ctrl+x": ("ctrl", "x"),
        "ctrl+z": ("ctrl", "z"),
        "ctrl+s": ("ctrl", "s"),
        "home": ("home",),
        "end": ("end",),
        "shift+left": ("shift", "left"),
        "shift+right": ("shift", "right"),
        "shift+up": ("shift", "up"),
        "shift+down": ("shift", "down"),
        "ctrl+left": ("ctrl", "left"),
        "ctrl+right": ("ctrl", "right"),
        "ctrl+shift+left": ("ctrl", "shift", "left"),
        "ctrl+shift+right": ("ctrl", "shift", "right"),
        "shift+home": ("shift", "home"),
        "shift+end": ("shift", "end"),
        "backspace": ("backspace",),
        "delete": ("delete",),
        "enter": ("enter",),
        "tab": ("tab",),
        "esc": ("esc",),
    }

    # Physical QWERTY keyboard adjacency map for authentic human typos
    QWERTY_ADJACENT = {
        'a': ['s', 'q', 'z', 'w'], 'b': ['v', 'g', 'h', 'n'], 'c': ['x', 'd', 'f', 'v'],
        'd': ['s', 'e', 'r', 'f', 'c', 'x'], 'e': ['w', 's', 'd', 'r', '3', '4'],
        'f': ['d', 'r', 't', 'g', 'v', 'c'], 'g': ['f', 't', 'y', 'h', 'b', 'v'],
        'h': ['g', 'y', 'u', 'j', 'n', 'b'], 'i': ['u', 'j', 'k', 'o', '8', '9'],
        'j': ['h', 'u', 'i', 'k', 'm', 'n'], 'k': ['j', 'i', 'o', 'l', ',', 'm'],
        'l': ['k', 'o', 'p', ';', '.'], 'm': ['n', 'j', 'k', ','],
        'n': ['b', 'h', 'j', 'm'], 'o': ['i', 'k', 'l', 'p', '9', '0'],
        'p': ['o', 'l', '[', '-', '0'], 'q': ['1', '2', 'w', 'a'],
        'r': ['e', 'd', 'f', 't', '4', '5'], 's': ['a', 'w', 'e', 'd', 'x', 'z'],
        't': ['r', 'f', 'g', 'y', '5', '6'], 'u': ['y', 'h', 'j', 'i', '7', '8'],
        'v': ['c', 'f', 'g', 'b'], 'w': ['q', 'a', 's', 'e', '2', '3'],
        'x': ['z', 's', 'd', 'c'], 'y': ['t', 'g', 'h', 'u', '6', '7'],
        'z': ['a', 's', 'x'],
        '1': ['2', 'q'], '2': ['1', '3', 'w', 'q'], '3': ['2', '4', 'e', 'w'],
        '4': ['3', '5', 'r', 'e'], '5': ['4', '6', 't', 'r'], '6': ['5', '7', 'y', 't'],
        '7': ['6', '8', 'u', 'y'], '8': ['7', '9', 'i', 'u'], '9': ['8', '0', 'o', 'i'],
        '0': ['9', '-', 'p', 'o'],
        '[': ['p', ']', '{', '='], ']': ['[', '\\', '}', '='],
        '{': ['[', '}', '(', 'p'], '}': [']', '{', ')', 'o'],
        '(': [')', '{', '*', '9'], ')': ['(', '}', '_', '0'],
        ':': [';', '"', 'l'], ';': [':', '\'', 'l', 'p'],
        '\'': ['"', ';', ']', '/'], '"': ['\'', ':', '}', '?'],
        '=': ['-', '+', '0', '['], '+': ['=', '_'],
        '-': ['=', '0', '_', 'p'], '_': ['-', '+'],
        '<': ['>', ',', ';'], '>': ['<', '.', ':'],
        '/': ['.', ';', '\'', '?'], '?': ['/', ':', '"']
    }

    def __init__(self):
        self._is_typing = False
        self.last_char_index = 0
        self.last_total_chars = 0
        self.current_state: Dict[str, Any] = {
            "is_typing": False,
            "char_index": 0,
            "total_chars": 0,
            "current_char": "",
            "line": 1,
            "col": 1,
            "wpm": 0.0,
            "is_paused": False
        }

    @serialized_input
    def type_character(self, ch: str, tab_width: Optional[int] = None, use_numpad: bool = False) -> bool:
        """
        Type a single character using exact character-aware system keyboard events.
        Identifies physical key mapping, required modifier keys (Shift), category,
        and ensures modifier keys are always released.
        Never uses clipboard paste as a replacement for character typing.
        """
        try:
            if ch == "\r":
                return True
            if ch == "\n":
                # Dismiss any IDE autocomplete or suggestion popup before pressing Enter so Enter is never consumed by autocomplete
                pyautogui.press("esc")
                time.sleep(0.02)
                pyautogui.press("enter")
                time.sleep(0.08)
            elif ch == "\t":
                if tab_width is None:
                    pyautogui.press("tab")
                else:
                    if not 1 <= tab_width <= 8:
                        raise ValueError("Tab width must be between 1 and 8 spaces.")
                    for _ in range(tab_width):
                        pyautogui.press("space")
            elif ch == " ":
                pyautogui.press("space")
            else:
                character_mapper.use_numpad = use_numpad
                mapping = character_mapper.get_mapping(ch)
                if mapping:
                    held_mods = []
                    try:
                        for mod in mapping.modifiers:
                            pyautogui.keyDown(mod)
                            input_dispatcher.track_key_down(mod)
                            held_mods.append(mod)
                        pyautogui.press(mapping.primary_key)
                    finally:
                        # Guarantee modifier keys are always released
                        for mod in reversed(held_mods):
                            try:
                                pyautogui.keyUp(mod)
                                input_dispatcher.track_key_up(mod)
                            except Exception:
                                pass
                else:
                    # Direct SendInput unicode for special unicode not in standard layout
                    try:
                        keyboard.write(ch)
                    except Exception:
                        pyautogui.write(ch)
            return True
        except pyautogui.FailSafeException:
            safety.trigger_emergency_stop()
            logger.error_detailed(
                "KEYBOARD",
                "PyAutoGUI FailSafe triggered while typing character.",
                error_type="FailSafeException",
                action_type="type_character",
                action_params={"char": repr(ch)},
                suggestion="Mouse was moved to screen corner. Clear corner or adjust failsafe in Settings."
            )
            return False
        except Exception as e:
            logger.error_detailed(
                "KEYBOARD",
                f"Failed to type character {repr(ch)}: {e}",
                error_type=type(e).__name__,
                action_type="type_character",
                action_params={"char": repr(ch)},
                suggestion="Verify the target window accepts keyboard input and has focus."
            )
            return False

    def _clear_current_line_auto_indent(self) -> bool:
        """
        Safely preserve exact line integrity.
        Destructive selections, clipboard operations, and cursor displacement are disabled
        to prevent scrambled text, jumped lines, and stuck modifier keys.
        """
        return True

    @staticmethod
    def calculate_indent_delta(
        source_indent: int,
        editor_indent: int,
        tab_width: int = 4
    ) -> Tuple[int, int, int]:
        """
        Calculate relative indentation delta between source code and editor state.
        Returns: (spaces_to_type, dedent_tabs_to_press, backspaces_to_press)
        """
        delta = source_indent - editor_indent
        if delta > 0:
            return delta, 0, 0
        elif delta < 0:
            excess = -delta
            dedent_tabs = excess // tab_width
            rem_backspaces = excess % tab_width
            return 0, dedent_tabs, rem_backspaces
        else:
            return 0, 0, 0

    def _simulate_human_word_mistake(
        self,
        current_word: str,
        mistake_word: str,
        tab_width: Optional[int] = None,
        progress_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
        telemetry_base: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        Simulate an authentic human word mistake: jumping ahead or scrambling a partial word,
        typing with irregular burst cadence, hesitating in natural realization ("Wait!"),
        first-backspace hesitation followed by accelerating Backspace erasure, and brief refocus.
        """
        try:
            mistake_to_type = mistake_word[:6] if len(mistake_word) > 6 else mistake_word
            logger.action(
                "KEYBOARD",
                f"Simulating human word mistake: typed '{mistake_to_type}' instead of '{current_word}'"
            )

            # 1. Type mistake characters with realistic variable human burst rhythm
            for i, mc in enumerate(mistake_to_type):
                self.type_character(mc, tab_width=tab_width)
                if progress_callback and telemetry_base:
                    try:
                        t = dict(telemetry_base)
                        t.update({
                            "char": mc,
                            "is_mistake": True,
                            "status": f"Word mistake: typed '{mistake_to_type[:i+1]}' -> Erasing..."
                        })
                        progress_callback(t)
                    except Exception:
                        pass
                # Fast accidental keystrokes with occasional micro-hesitation before noticing
                char_gap = random.uniform(0.048, 0.125)
                if i == len(mistake_to_type) - 1:
                    char_gap += random.uniform(0.02, 0.08)
                safety.interruptible_sleep(char_gap)

            # 2. Natural human double-take realization pause ("Wait, wrong word!")
            if progress_callback and telemetry_base:
                try:
                    t = dict(telemetry_base)
                    t.update({
                        "is_mistake": True,
                        "status": f"Noticed mistake: '{mistake_to_type}' -> Erasing..."
                    })
                    progress_callback(t)
                except Exception:
                    pass
            safety.interruptible_sleep(random.uniform(0.24, 0.54))

            # 3. Erase one-by-one: slower first Backspace reaching key, then accelerating burst
            n_del = len(mistake_to_type)
            for i in range(n_del):
                pyautogui.press("backspace")
                if progress_callback and telemetry_base:
                    try:
                        rem_word = mistake_to_type[:n_del - 1 - i]
                        t = dict(telemetry_base)
                        t.update({
                            "is_mistake": True,
                            "status": f"Erasing: '{rem_word}'..." if rem_word else "Cleared -> Retyping"
                        })
                        progress_callback(t)
                    except Exception:
                        pass
                if i == 0:
                    safety.interruptible_sleep(random.uniform(0.13, 0.24))
                elif i < n_del - 1:
                    safety.interruptible_sleep(random.uniform(0.048, 0.105))
                else:
                    safety.interruptible_sleep(random.uniform(0.07, 0.15))

            # 4. Brief natural breath/re-aim pause before typing the right word
            safety.interruptible_sleep(random.uniform(0.14, 0.30))
            return True
        except Exception as e:
            logger.warning("KEYBOARD", f"Word mistake simulation error: {e}")
            return False

    def _simulate_human_mistake(self, ch: str, tab_width: Optional[int] = None) -> bool:
        """
        Simulate an authentic human typo: adjacent QWERTY slip, accidental double-tap,
        or shifted/unshifted symbol slip, followed by realistic noticing latency and Backspace correction.
        """
        try:
            symbol_slips = {
                "(": "9", ")": "0", "{": "[", "}": "]", "_": "-", "+": "=",
                ":": ";", "\"": "'", "<": ",", ">": ".", "?": "/", "!": "1",
                "@": "2", "#": "3", "$": "4", "%": "5", "&": "7", "*": "8",
            }
            ch_lower = ch.lower()
            wrong_seq = []

            roll = random.random()
            if ch in symbol_slips and roll < 0.45:
                # Common missed-Shift symbol typo (e.g., 9 instead of (, ; instead of :)
                wrong_seq = [symbol_slips[ch]]
            elif ch.isalnum() and roll < 0.22:
                # Accidental quick double-tap / linger slip (e.g., 'tt' or wrong + same char)
                adjacent = self.QWERTY_ADJACENT.get(ch_lower)
                adj_ch = random.choice(adjacent) if adjacent else ch_lower
                if ch.isupper() and adj_ch.isalpha():
                    adj_ch = adj_ch.upper()
                wrong_seq = [ch, adj_ch]
            else:
                adjacent = self.QWERTY_ADJACENT.get(ch_lower)
                wrong_char = random.choice(adjacent) if adjacent else random.choice("abcdefghijklmnopqrstuvwxyz")
                if ch.isupper() and wrong_char.isalpha():
                    wrong_char = wrong_char.upper()
                wrong_seq = [wrong_char]
                # Occasional 2-key overshoot (fat-finger neighbor drag, ~18%)
                if random.random() < 0.18:
                    second_adj = self.QWERTY_ADJACENT.get(wrong_char.lower(), ["e"])
                    second_char = random.choice(second_adj)
                    if ch.isupper() and second_char.isalpha():
                        second_char = second_char.upper()
                    wrong_seq.append(second_char)

            logger.action("KEYBOARD", f"Simulating human typo: accidentally typed '{''.join(wrong_seq)}' instead of '{ch}'")

            # 2. Type wrong character(s) with crisp natural key press gaps
            for idx_w, wc in enumerate(wrong_seq):
                self.type_character(wc, tab_width=tab_width)
                safety.interruptible_sleep(random.uniform(0.05, 0.12) if idx_w == 0 else random.uniform(0.06, 0.15))

            # 3. Natural human reaction / double-take pause before reaching Backspace
            safety.interruptible_sleep(random.uniform(0.18, 0.44))

            # 4. Erase mistake characters one-by-one (first backspace slightly heavier)
            for idx_b in range(len(wrong_seq)):
                pyautogui.press("backspace")
                gap = random.uniform(0.11, 0.20) if idx_b == 0 else random.uniform(0.055, 0.115)
                safety.interruptible_sleep(gap)

            # 5. Brief refocus pause before typing intended character
            safety.interruptible_sleep(random.uniform(0.11, 0.25))
            return True
        except Exception as e:
            logger.warning("KEYBOARD", f"Mistake simulation error: {e}")
            return False

    @serialized_input
    def type_text(
        self,
        text: str,
        speed_cps: float = 3.0,
        timing_mode: str = "fixed",
        exact_speed: bool = True,
        use_jitter: bool = False,
        base_delay: Optional[float] = None,
        min_delay: float = 0.280,
        max_delay: float = 0.380,
        punct_delay: float = 0.150,
        newline_delay: float = 0.250,
        use_numpad: bool = False,
        line_mouse_callback: Optional[Callable[[int], bool]] = None,
        rest_pause_callback: Optional[Callable[[int], bool]] = None,
        start_index: int = 0,
        cursor_movement_on_newline: bool = False,
        smart_indent: bool = False,
        mistake_enabled: bool = False,
        mistake_chance: float = 0.02,
        mistake_mode: str = "both",
        progress_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
        pause_event: Optional[threading.Event] = None,
        stop_event: Optional[threading.Event] = None,
        tab_width: Optional[int] = None,
        use_difficulty: Optional[bool] = None,
        target_window: Optional[str] = None
    ) -> bool:
        """
        Type multiline text at a configurable cadence (Fixed 3 CPS average or
        Variable demonstration timing) with character-level pause/resume,
        exact source code preservation, relative smart indentation, and line-interval mouse coordination.
        """
        if not text:
            return True

        # Clear residual emergency stop flag when starting fresh typing session
        if start_index == 0:
            safety.clear_emergency_stop()

        # Normalize newlines to single \n to guarantee exact line counts and avoid CRLF double-Enter
        text = text.replace("\r\n", "\n").replace("\r", "\n")

        total_chars = len(text)
        self.last_total_chars = total_chars

        if not math.isfinite(speed_cps) or speed_cps <= 0:
            logger.error("KEYBOARD", f"Invalid typing speed: {speed_cps!r} characters per second.")
            return False
        if base_delay is not None and (not math.isfinite(base_delay) or base_delay < 0):
            logger.error("KEYBOARD", f"Invalid per-character delay: {base_delay!r} seconds.")
            return False

        per_char_delay = base_delay if base_delay is not None else (1.0 / speed_cps)
        self._is_typing = True
        start_time = time.monotonic()
        next_char_deadline = start_time
        typed_count = 0

        # Calculate initial line and col up to start_index
        prefix = text[:start_index]
        current_line = prefix.count("\n") + 1
        last_nl = prefix.rfind("\n")
        current_col = len(prefix) - last_nl if last_nl != -1 else len(prefix) + 1

        is_fixed_mode = (timing_mode == "fixed") or exact_speed
        if use_difficulty is None:
            use_difficulty = (base_delay is None) and not is_fixed_mode

        from automation.timing_controller import timing_controller
        effective_cps = max(0.2, speed_cps)
        if not use_difficulty and base_delay is None:
            base_delay = 1.0 / effective_cps

        logger.action(
            "KEYBOARD",
            f"Starting typing ({total_chars} chars, CPS={effective_cps:.1f}, "
            f"difficulty_mode={'ACTIVE' if use_difficulty else 'FIXED'}, start_idx={start_index + 1}, "
            f"mistake_mode={mistake_mode}, smart_indent={smart_indent})."
        )

        # Smart Indentation Tracking (Multi-Language + VS Code IDE Alignment Engine)
        effective_tab_width = tab_width if tab_width is not None and 1 <= tab_width <= 8 else 4
        target_win_lower = str(target_window or "").strip().lower()
        is_vscode_ide = any(tok in target_win_lower for tok in ("vs code", "vscode", "visual studio code"))

        editor_indent = 0
        skip_indent_indices = set()
        line_dedents: Dict[int, Tuple[int, int]] = {}  # line_start_idx -> (dedent_tabs, rem_bk)

        if smart_indent:
            curr_pos = 0
            line_num = 0
            prev_had_possible_indent = False
            max_seen_indent = 0
            unclosed_stack = []

            while curr_pos < total_chars:
                line_nl = text.find("\n", curr_pos)
                if line_nl == -1:
                    line_nl = total_chars
                line_str = text[curr_pos:line_nl]
                line_num += 1

                lead_spaces = 0
                for c in line_str:
                    if c == " ":
                        lead_spaces += 1
                    elif c == "\t":
                        lead_spaces += effective_tab_width
                    else:
                        break
                max_seen_indent = max(max_seen_indent, lead_spaces)
                stripped_line = line_str.strip()

                if is_vscode_ide:
                    # In VS Code, extensions auto-indent after ':' blocks, unclosed '[' / '(' (e.g. arr = [1,2,...),
                    # HTML tags, '{', or carry prior line indent forward unpredictably.
                    # Safely reset the newly opened line to Column 0 with Shift+Tab (never BackSpace) whenever
                    # previous lines could leave IDE indentation, then type exact source leading spaces verbatim.
                    if line_num > 1 and stripped_line and prev_had_possible_indent:
                        clear_tabs = max(3, (max_seen_indent // effective_tab_width) + 2)
                        line_dedents[curr_pos] = (min(8, clear_tabs), 0)
                else:
                    if stripped_line:
                        if stripped_line.startswith(("}", ")", "]", "</", "elif ", "elif:", "else:", "except", "finally:")):
                            editor_indent = max(0, editor_indent - effective_tab_width)

                        delta, dedent_tabs, rem_bk = self.calculate_indent_delta(
                            lead_spaces, editor_indent, effective_tab_width
                        )
                        if curr_pos > 0 and (dedent_tabs > 0 or rem_bk > 0):
                            line_dedents[curr_pos] = (dedent_tabs, rem_bk)

                        if curr_pos > 0:
                            satisfied_spaces = min(lead_spaces, editor_indent)
                            for s_idx in range(curr_pos, curr_pos + satisfied_spaces):
                                skip_indent_indices.add(s_idx)

                # Track bracket stack & language openers to predict next line's IDE auto-indent
                if stripped_line:
                    in_quote = None
                    escaped = False
                    for col_i, ch_tok in enumerate(line_str):
                        if escaped:
                            escaped = False
                            continue
                        if ch_tok == "\\":
                            escaped = True
                            continue
                        if ch_tok in ("'", '"', "`"):
                            if in_quote is None:
                                in_quote = ch_tok
                            elif in_quote == ch_tok:
                                in_quote = None
                            continue
                        if in_quote is not None:
                            continue
                        if ch_tok == "#" or (ch_tok == "/" and col_i + 1 < len(line_str) and line_str[col_i + 1] == "/"):
                            break
                        if ch_tok in ("(", "[", "{"):
                            unclosed_stack.append(col_i + 1)
                        elif ch_tok in (")", "]", "}") and unclosed_stack:
                            unclosed_stack.pop()

                    opens_block = stripped_line.endswith(("{", "(", "[", ":"))
                    opens_html = (
                        stripped_line.startswith("<")
                        and not stripped_line.startswith(("</", "<!", "<?"))
                        and not stripped_line.endswith("/>")
                        and "</" not in stripped_line
                        and stripped_line.endswith(">")
                    )
                    if unclosed_stack:
                        hanging_col = unclosed_stack[-1]
                        max_seen_indent = max(max_seen_indent, hanging_col)
                        editor_indent = max(lead_spaces + effective_tab_width, hanging_col)
                        prev_had_possible_indent = True
                    elif opens_block or opens_html:
                        editor_indent = lead_spaces + effective_tab_width
                        prev_had_possible_indent = True
                    elif stripped_line.startswith(("return", "break", "continue", "pass", "raise")):
                        editor_indent = max(0, lead_spaces - effective_tab_width)
                        prev_had_possible_indent = lead_spaces > 0
                    else:
                        editor_indent = lead_spaces
                        prev_had_possible_indent = lead_spaces > 0
                else:
                    prev_had_possible_indent = prev_had_possible_indent or (editor_indent > 0)

                if line_nl == total_chars:
                    break
                curr_pos = line_nl + 1

        try:
            last_mistake_idx = -50
            for idx in range(start_index, total_chars):
                ch = text[idx]
                human_idx = idx + 1
                self.last_char_index = human_idx

                # Check for stop or emergency stop
                if (stop_event and stop_event.is_set()) or safety.is_emergency_stopped():
                    logger.warning("KEYBOARD", f"Typing aborted at character {human_idx}/{total_chars}.")
                    self._update_state(False, human_idx, total_chars, ch, current_line, current_col, 0.0, False)
                    return False

                # Character-level pause handling: pause immediately before typing next char
                if pause_event and not pause_event.is_set():
                    disp_ch = "\\n" if ch == "\n" else ("\\t" if ch == "\t" else ch)
                    logger.info(
                        "KEYBOARD",
                        f"Typing paused at char {human_idx}/{total_chars} ('{disp_ch}', line {current_line}, col {current_col})."
                    )
                    # Guarantee all modifier keys released during pause
                    safety.reset_hardware_state()
                    self._update_state(True, human_idx, total_chars, ch, current_line, current_col, 0.0, is_paused=True)
                    
                    pause_event.wait()
                    if (stop_event and stop_event.is_set()) or safety.is_emergency_stopped():
                        return False
                    next_char_deadline = time.monotonic()
                    logger.info("KEYBOARD", f"Typing resumed from char {human_idx}/{total_chars}.")

                # Smart indent: if this index is a line start with excess indentation, apply dedents first
                if smart_indent and idx in line_dedents:
                    d_tabs, r_bk = line_dedents.pop(idx)
                    for _ in range(d_tabs):
                        pyautogui.hotkey("shift", "tab")
                        safety.interruptible_sleep(0.04)
                    safety.reset_hardware_state()
                    for _ in range(r_bk):
                        pyautogui.press("backspace")
                        safety.interruptible_sleep(0.03)

                # Smart indent: skip redundant leading spaces already satisfied by editor's auto-indent
                if smart_indent and idx in skip_indent_indices:
                    typed_count += 1
                    current_col += 1
                    continue

                # Human mistake simulation (Word Jump-Ahead Mistake)
                if (mistake_enabled and
                    mistake_mode in ("words", "both") and
                    idx - last_mistake_idx > 30 and
                    (ch.isalnum() or ch == '_') and
                    (idx == 0 or not (text[idx - 1].isalnum() or text[idx - 1] == '_'))):

                    cur_end = idx
                    while cur_end < total_chars and (text[cur_end].isalnum() or text[cur_end] == '_'):
                        cur_end += 1
                    cur_word = text[idx:cur_end]

                    if len(cur_word) >= 3 and random.random() < (mistake_chance * 2.0):
                        last_mistake_idx = idx + len(cur_word)
                        line_end = text.find("\n", cur_end)
                        if line_end == -1:
                            line_end = total_chars
                        line_rest = text[cur_end:line_end]
                        words_ahead = [w for w in re.findall(r'[a-zA-Z0-9_]+', line_rest) if len(w) >= 2]
                        # Mix natural word slips: transposed letters ("teh"/"improt"), partial jump-ahead, or neighbor word
                        slip_roll = random.random()
                        if len(cur_word) >= 4 and slip_roll < 0.42:
                            # Natural letter transposition or premature suffix slip on current word
                            swap_idx = random.randint(0, len(cur_word) - 2)
                            chars_w = list(cur_word)
                            chars_w[swap_idx], chars_w[swap_idx + 1] = chars_w[swap_idx + 1], chars_w[swap_idx]
                            transposed = "".join(chars_w)
                            mistake_word = transposed[:random.randint(3, min(6, len(transposed)))]
                        elif words_ahead:
                            cand = words_ahead[0]
                            cut = random.randint(2, min(6, len(cand))) if len(cand) >= 4 and slip_roll < 0.72 else min(6, len(cand))
                            mistake_word = cand[:cut]
                        else:
                            mistake_word = random.choice(["resp", "awai", "opti", "item", "data", "fetc", "resl", "payl"])

                        telemetry_draft = {
                            "index": human_idx,
                            "total": total_chars,
                            "char": ch,
                            "line": current_line,
                            "col": current_col,
                            "is_mistake": True,
                            "status": f"Word mistake: typed '{mistake_word}' -> Erasing..."
                        }
                        self._simulate_human_word_mistake(
                            cur_word,
                            mistake_word,
                            tab_width=tab_width,
                            progress_callback=progress_callback,
                            telemetry_base=telemetry_draft
                        )
                        if (stop_event and stop_event.is_set()) or safety.is_emergency_stopped():
                            return False

                # Human mistake simulation (Character Typo)
                elif (mistake_enabled and
                    mistake_mode in ("chars", "both") and
                    idx - last_mistake_idx > 25 and
                    current_col > 3 and
                    ch not in ("\n", "\r", "\t", " ") and
                    random.random() < mistake_chance):
                    last_mistake_idx = idx
                    if progress_callback:
                        try:
                            progress_callback({
                                "index": human_idx,
                                "total": total_chars,
                                "char": ch,
                                "line": current_line,
                                "col": current_col,
                                "is_mistake": True,
                                "status": "Typo -> Erasing one-by-one..."
                            })
                        except Exception:
                            pass
                    self._simulate_human_mistake(ch, tab_width=tab_width)
                    if (stop_event and stop_event.is_set()) or safety.is_emergency_stopped():
                        return False

                # Emit actual keystroke event
                if use_numpad:
                    success = self.type_character(ch, tab_width=tab_width, use_numpad=True)
                else:
                    success = self.type_character(ch, tab_width=tab_width)
                if not success:
                    return False

                typed_count += 1
                
                # Update line and column; preserve exact line integrity without destructive backspacing
                if ch == "\n":
                    current_line += 1
                    current_col = 1
                    safety.reset_hardware_state()
                    if smart_indent:
                        self._clear_current_line_auto_indent()

                    # Trigger line-interval mouse interaction if configured
                    if line_mouse_callback:
                        safety.reset_hardware_state()
                        try:
                            line_mouse_callback(current_line - 1)
                        except Exception as cb_err:
                            logger.warning("KEYBOARD", f"Line mouse callback error: {cb_err}")
                        if (stop_event and stop_event.is_set()) or safety.is_emergency_stopped():
                            return False
                        next_char_deadline = time.monotonic()

                    # Trigger random human rest pause (3–6 minutes) if configured and due
                    if rest_pause_callback:
                        safety.reset_hardware_state()
                        try:
                            rest_pause_callback(current_line - 1)
                        except Exception as rp_err:
                            logger.warning("KEYBOARD", f"Rest pause callback error: {rp_err}")
                        if (stop_event and stop_event.is_set()) or safety.is_emergency_stopped():
                            return False
                        next_char_deadline = time.monotonic()
                else:
                    current_col += 1 if ch != "\t" else 4

                # Compute telemetry metrics
                elapsed = max(0.001, time.monotonic() - start_time)
                wpm = round((typed_count / 5.0) / (elapsed / 60.0), 1)
                measured_cps = round(typed_count / elapsed, 2)
                ch_cat = character_mapper.get_category(ch).value

                # Generate preview snippet
                snip_start = max(0, idx - 15)
                snip_end = min(total_chars, idx + 20)
                preview_snippet = text[snip_start:snip_end]

                telemetry = {
                    "index": human_idx,
                    "total": total_chars,
                    "char": ch,
                    "category": ch_cat,
                    "line": current_line,
                    "col": current_col,
                    "pct": round((human_idx / total_chars) * 100, 1),
                    "wpm": wpm,
                    "measured_cps": measured_cps,
                    "preview_snippet": preview_snippet,
                    "chars_remaining": total_chars - human_idx,
                    "elapsed": round(elapsed, 2)
                }

                self._update_state(True, human_idx, total_chars, ch, current_line, current_col, wpm, False)

                # Report progress
                if progress_callback:
                    try:
                        progress_callback(telemetry)
                    except TypeError:
                        try:
                            progress_callback(human_idx, total_chars, ch, current_line)
                        except Exception:
                            pass

                if idx + 1 < total_chars:
                    next_ch = text[idx + 1]

                    if not use_difficulty:
                        # Fixed CPS mode ("as usual"): each character delay is exactly the calibrated CPS base delay
                        delay = base_delay if base_delay is not None else (1.0 / effective_cps)
                    else:
                        # Dynamic Character Difficulty & Natural Rhythm via Central Timing Controller
                        delay = timing_controller.get_character_delay(
                            ch=next_ch,
                            prev_ch=ch,
                            cps=effective_cps,
                            use_jitter=use_jitter
                        )

                    sleep_completed = safety.interruptible_sleep(
                        delay,
                        cancel_check=lambda: (stop_event and stop_event.is_set()) or (pause_event and not pause_event.is_set())
                    )
                    if not sleep_completed and safety.is_emergency_stopped():
                        logger.warning("KEYBOARD", f"Typing immediately stopped by Emergency Stop at char {human_idx}.")
                        return False

            logger.success("KEYBOARD", f"Completed typing {total_chars} characters.")
            if line_mouse_callback and current_line > 1:
                try:
                    from automation.mouse_controller import mouse_ctrl
                    mouse_ctrl.natural_line_mouse_move(duration=0.9)
                except Exception:
                    pass
            self._update_state(False, total_chars, total_chars, "", current_line, current_col, 0.0, False)
            return True

        except pyautogui.FailSafeException:
            logger.error_detailed(
                "KEYBOARD",
                "Fail-safe triggered during typing.",
                error_type="FailSafeException",
                suggestion="Moving mouse to corner aborted typing. Clear mouse corner to avoid triggers."
            )
            safety.trigger_emergency_stop()
            return False
        except Exception as e:
            logger.error_detailed(
                "KEYBOARD",
                f"Unexpected error during typing: {e}",
                error_type=type(e).__name__,
                suggestion="Ensure active focused window can accept text inputs."
            )
            return False
        finally:
            self._is_typing = False
            safety.reset_hardware_state()

    def _update_state(self, is_typing, idx, total, ch, line, col, wpm, is_paused):
        self.current_state = {
            "is_typing": is_typing,
            "char_index": idx,
            "total_chars": total,
            "current_char": ch,
            "line": line,
            "col": col,
            "wpm": wpm,
            "is_paused": is_paused
        }

    @serialized_input
    def press_hotkey(self, *keys: str) -> bool:
        """Execute a keyboard shortcut (e.g., 'ctrl', 's')."""
        try:
            expanded_keys: List[str] = []
            for k in keys:
                for part in k.lower().replace(" ", "").split("+"):
                    expanded_keys.append(part)

            logger.action("KEYBOARD", f"Executing shortcut: {' + '.join(expanded_keys).upper()}")
            pyautogui.hotkey(*expanded_keys)
            return True
        except pyautogui.FailSafeException:
            safety.trigger_emergency_stop()
            return False
        except Exception as e:
            logger.error_detailed(
                "KEYBOARD",
                f"Error executing hotkey {keys}: {e}",
                error_type=type(e).__name__,
                action_type="hotkey",
                action_params={"keys": keys},
                suggestion="Check if specified key names exist and are valid in PyAutoGUI."
            )
            return False

    @serialized_input
    def press_key(self, key: str, presses: int = 1, interval: float = 0.05) -> bool:
        """Press a specific key one or multiple times."""
        try:
            key = key.lower().strip()
            logger.action("KEYBOARD", f"Pressing key [{key.upper()}] x{presses}")
            pyautogui.press(key, presses=presses, interval=interval)
            return True
        except pyautogui.FailSafeException:
            safety.trigger_emergency_stop()
            return False
        except Exception as e:
            logger.error_detailed(
                "KEYBOARD", f"Error pressing key {key}: {e}", error_type=type(e).__name__,
                action_type="press_key", action_params={"key": key, "presses": presses},
                suggestion="Verify the key name is valid."
            )
            return False

    @serialized_input
    def key_down(self, key: str) -> bool:
        """Hold a key down until a matching key_up action is executed."""
        try:
            normalized = key.lower().strip()
            pyautogui.keyDown(normalized)
            input_dispatcher.track_key_down(normalized)
            return True
        except Exception as e:
            logger.error_detailed("KEYBOARD", f"Could not hold key {key}: {e}", error_type=type(e).__name__)
            return False

    @serialized_input
    def key_up(self, key: str) -> bool:
        """Release a previously held key."""
        try:
            normalized = key.lower().strip()
            pyautogui.keyUp(normalized)
            input_dispatcher.track_key_up(normalized)
            return True
        except Exception as e:
            logger.error_detailed("KEYBOARD", f"Could not release key {key}: {e}", error_type=type(e).__name__)
            return False
    @serialized_input
    def select_by_arrows(self, direction: str = "right", count: int = 1, mode: str = "char") -> bool:
        """
        Programmatic text selection using keyboard Shift+Arrow keys.
        
        Args:
            direction: 'left', 'right', 'up', 'down', 'home', 'end'
            count: Number of times to press the navigation key
            mode: 'char' (Shift+Arrow), 'word' (Ctrl+Shift+Arrow), 'line' (Shift+Home/End)
        """
        try:
            direction = direction.lower().strip()
            logger.action("KEYBOARD", f"Selecting text via Shift+{direction.upper()} (mode: {mode}, count: {count})")

            for _ in range(max(1, count)):
                if safety.is_emergency_stopped():
                    return False

                if mode == "word" and direction in ["left", "right"]:
                    pyautogui.hotkey("ctrl", "shift", direction)
                elif mode == "line" and direction in ["home", "end"]:
                    pyautogui.hotkey("shift", direction)
                else:
                    pyautogui.hotkey("shift", direction)

                time.sleep(0.04)

            return True
        except Exception as e:
            logger.error_detailed(
                "KEYBOARD",
                f"Failed to execute arrow text selection: {e}",
                error_type=type(e).__name__,
                action_type="select_arrows",
                action_params={"direction": direction, "count": count, "mode": mode}
            )
            return False

    @serialized_input
    def select_all(self) -> bool:
        """Select all text in focused window using Ctrl+A."""
        logger.action("KEYBOARD", "Selecting all text via Ctrl+A")
        return self.press_hotkey("ctrl", "a")

    @serialized_input
    def copy(self) -> bool:
        """Copy selected text using Ctrl+C."""
        logger.action("KEYBOARD", "Copying selection via Ctrl+C")
        return self.press_hotkey("ctrl", "c")

    @serialized_input
    def paste(self) -> bool:
        """Paste clipboard content using Ctrl+V."""
        logger.action("KEYBOARD", "Pasting via Ctrl+V")
        return self.press_hotkey("ctrl", "v")

    @serialized_input
    def cut(self) -> bool:
        """Cut selected text using Ctrl+X."""
        logger.action("KEYBOARD", "Cutting selection via Ctrl+X")
        return self.press_hotkey("ctrl", "x")

    @serialized_input
    def undo(self) -> bool:
        """Undo last action using Ctrl+Z."""
        logger.action("KEYBOARD", "Undo via Ctrl+Z")
        return self.press_hotkey("ctrl", "z")

    @serialized_input
    def save(self) -> bool:
        """Save file in focused window using Ctrl+S."""
        logger.action("KEYBOARD", "Saving file via Ctrl+S")
        return self.press_hotkey("ctrl", "s")

    @serialized_input
    def navigate_by_arrows(self, direction: str = "right", count: int = 1, mode: str = "char") -> bool:
        """
        Keyboard navigation using arrows, Ctrl+Arrows, Home, End.
        Args:
            direction: 'left', 'right', 'up', 'down', 'home', 'end'
            count: Number of times to press the key
            mode: 'char' (single step), 'word' (Ctrl+Arrow), 'line' (Home/End)
        """
        try:
            direction = direction.lower().strip()
            logger.action("KEYBOARD", f"Navigating cursor via {direction.upper()} (mode: {mode}, count: {count})")
            for _ in range(max(1, count)):
                if safety.is_emergency_stopped():
                    return False
                if mode == "word" and direction in ["left", "right"]:
                    pyautogui.hotkey("ctrl", direction)
                elif mode == "line" and direction in ["home", "end"]:
                    pyautogui.press(direction)
                else:
                    pyautogui.press(direction)
                time.sleep(0.03)
            return True
        except Exception as e:
            logger.error_detailed(
                "KEYBOARD",
                f"Failed arrow navigation: {e}",
                error_type=type(e).__name__,
                action_type="navigate_arrows",
                action_params={"direction": direction, "count": count, "mode": mode}
            )
            return False


# Singleton instance
keyboard_ctrl = KeyboardController()
