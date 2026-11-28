"""
DeskPilot - Mouse Controller Module
Implements smooth, human-like mouse cursor movements only (Bézier curves,
eased movements, line-interval transitions).
All non-movement mouse operations (clicks, right-click, double-click,
drag-and-drop, and scrolling) are strictly removed to protect the target
editor from unwanted interactions, focus loss, or caret misplacement.
"""

import time
import math
import random
from typing import Tuple, Optional, Callable, Dict, Any
import pyautogui
from utils.logger import logger
from automation.safety import safety
from automation.input_dispatcher import serialized_input


class MouseController:
    """Automates mouse positioning and smooth human-like movement only."""

    EASING_MAP = {
        "easeInOutQuad": pyautogui.easeInOutQuad,
        "easeInQuad": pyautogui.easeInQuad,
        "easeOutQuad": pyautogui.easeOutQuad,
        "linear": pyautogui.linear,
    }

    def __init__(self):
        # Optional visual indicator callback: on_move(x, y), on_target_ping(x, y)
        self.on_cursor_ping: Optional[Callable[[int, int], None]] = None
        self.last_target_position: Tuple[int, int] = (0, 0)

    def get_position(self) -> Tuple[int, int]:
        """Return the current mouse coordinates (X, Y)."""
        try:
            pos = pyautogui.position()
            return int(pos.x), int(pos.y)
        except Exception:
            return 0, 0

    def get_screen_size(self) -> Tuple[int, int]:
        """Return the screen resolution (width, height)."""
        try:
            size = pyautogui.size()
            return int(size.width), int(size.height)
        except Exception:
            return 1920, 1080

    def is_within_screen_bounds(self, x: int, y: int) -> bool:
        """Validate if (x, y) resides inside the active display dimensions."""
        w, h = self.get_screen_size()
        return 0 <= x <= w and 0 <= y <= h

    NATURAL_STYLES = ("organic_arc", "subtle_correction", "casual_drift", "asym_glide")

    def _build_shape_waypoints(
        self,
        start_x: int,
        start_y: int,
        target_x: int,
        target_y: int,
        w: int,
        h: int,
        num_steps: int,
        shape: str
    ):
        """
        Generate smooth, irregular, strictly non-geometric natural human hand trajectories:
        - 'organic_arc': asymmetric multi-anchor forearm sweep with uneven curvature
        - 'subtle_correction': slight off-axis initial aim followed by natural mid-flight adjustment
        - 'casual_drift': relaxed human sweep with smoothed Brownian directional variation
        - 'asym_glide': skewed velocity incomplete-arc glide settling cleanly at exact target
        Never produces circles, semicircles, straight-line interpolation, zig-zags, or infinity loops.
        Never overshoots or misses destination (endpoints match start & target exactly).
        """
        vec_x = target_x - start_x
        vec_y = target_y - start_y
        dist = max(1.0, math.hypot(vec_x, vec_y))
        norm_x = -vec_y / dist
        norm_y = vec_x / dist
        ux = vec_x / dist
        uy = vec_y / dist

        style = (shape or "").strip().lower()
        if style not in self.NATURAL_STYLES:
            style = random.choice(self.NATURAL_STYLES)

        side = random.choice([-1, 1])
        # Asymmetric velocity warp (natural human acceleration/deceleration skew)
        time_skew = random.uniform(0.76, 1.32)

        # Build 4 control points (start -> c1 -> c2 -> target) with style-specific organic asymmetry
        if style == "subtle_correction":
            # Initial hand aim drifts slightly sideways before a gentle mid-path course correction
            lat1 = side * dist * random.uniform(0.11, 0.24)
            lat2 = -side * dist * random.uniform(0.03, 0.11)
            f1 = random.uniform(0.28, 0.42)
            f2 = random.uniform(0.66, 0.80)
        elif style == "casual_drift":
            # Uneven incomplete curve with a relaxed forearm bend
            lat1 = side * dist * random.uniform(0.07, 0.19)
            lat2 = side * dist * random.uniform(0.09, 0.23)
            f1 = random.uniform(0.22, 0.36)
            f2 = random.uniform(0.58, 0.76)
        elif style == "asym_glide":
            # Early deeper curve that flattens out gently onto the exact target
            lat1 = side * dist * random.uniform(0.14, 0.28)
            lat2 = side * dist * random.uniform(0.02, 0.09)
            f1 = random.uniform(0.24, 0.35)
            f2 = random.uniform(0.72, 0.86)
        else:  # organic_arc
            lat1 = side * dist * random.uniform(0.09, 0.25)
            lat2 = side * dist * random.uniform(0.04, 0.17) * random.choice([0.6, 1.0, 1.25])
            f1 = random.uniform(0.25, 0.39)
            f2 = random.uniform(0.61, 0.78)

        c1_x = start_x + f1 * vec_x + lat1 * norm_x + random.uniform(-6, 6)
        c1_y = start_y + f1 * vec_y + lat1 * norm_y + random.uniform(-6, 6)
        c2_x = start_x + f2 * vec_x + lat2 * norm_x + random.uniform(-5, 5)
        c2_y = start_y + f2 * vec_y + lat2 * norm_y + random.uniform(-5, 5)

        c1_x = max(12.0, min(w - 12.0, c1_x))
        c1_y = max(12.0, min(h - 12.0, c1_y))
        c2_x = max(12.0, min(w - 12.0, c2_x))
        c2_y = max(12.0, min(h - 12.0, c2_y))

        # Smoothed Brownian low-frequency hand wander (subtle curvature variation, zero excessive shake)
        raw_dx = [0.0]
        raw_dy = [0.0]
        drift_scale = max(1.2, min(7.0, dist * 0.012))
        cur_dx, cur_dy = 0.0, 0.0
        for _ in range(num_steps):
            cur_dx = cur_dx * 0.82 + random.uniform(-drift_scale, drift_scale) * 0.22
            cur_dy = cur_dy * 0.82 + random.uniform(-drift_scale, drift_scale) * 0.22
            raw_dx.append(cur_dx)
            raw_dy.append(cur_dy)

        # Box-smooth the wander & taper strictly to 0 at start (s=0) and exact target (s=1)
        points = []
        for i in range(1, num_steps + 1):
            s = i / float(num_steps)
            s_skew = s ** time_skew
            # Smooth minimum-jerk progress along warped time axis (strictly monotonic 0 -> 1, zero overshoot)
            t = 10 * (s_skew ** 3) - 15 * (s_skew ** 4) + 6 * (s_skew ** 5)
            u = 1.0 - t

            bx = (u ** 3) * start_x + 3 * (u ** 2) * t * c1_x + 3 * u * (t ** 2) * c2_x + (t ** 3) * target_x
            by = (u ** 3) * start_y + 3 * (u ** 2) * t * c1_y + 3 * u * (t ** 2) * c2_y + (t ** 3) * target_y

            # Windowed hand variation: peaks gently in middle, fades smoothly to 0 near target
            taper = math.sin(s * math.pi) ** 1.3
            lo = max(0, i - 2)
            hi = min(len(raw_dx), i + 3)
            sm_dx = sum(raw_dx[lo:hi]) / max(1, hi - lo)
            sm_dy = sum(raw_dy[lo:hi]) / max(1, hi - lo)

            px = bx + (sm_dx * norm_x + sm_dy * ux * 0.4) * taper
            py = by + (sm_dx * norm_y + sm_dy * uy * 0.4) * taper
            points.append((max(12, min(w - 12, int(round(px)))), max(12, min(h - 12, int(round(py))))))

        return points

    @serialized_input
    def human_move_to(
        self,
        x: int,
        y: int,
        duration: Optional[float] = None,
        shape: Optional[str] = None
    ) -> bool:
        """
        Move the cursor from current position to exact destination (x, y) using
        irregular, asymmetric natural human trajectories and variable speed.
        Zero clicks, zero geometric loops, zero destination overshoot.
        """
        if safety.is_emergency_stopped():
            return False

        if not self.is_within_screen_bounds(x, y):
            w, h = self.get_screen_size()
            logger.error_detailed(
                "MOUSE",
                f"Target coordinates ({x}, {y}) are outside display bounds ({w}x{h}).",
                error_type="CoordinateOutOfBoundsError",
                action_type="human_move_to",
                action_params={"x": x, "y": y, "duration": duration},
                coordinates=(x, y),
                suggestion=f"Provide coordinates between (0, 0) and ({w}, {h})."
            )
            return False

        try:
            start_x, start_y = self.get_position()
            dist = math.hypot(x - start_x, y - start_y)
            w, h = self.get_screen_size()

            if dist < 2:
                pyautogui.moveTo(x, y)
                self.last_target_position = (x, y)
                if self.on_cursor_ping:
                    try:
                        self.on_cursor_ping(x, y)
                    except Exception:
                        pass
                return True

            if duration is None or duration <= 0:
                duration = max(0.18, min(0.92, 0.16 + (dist / 1750.0) * 0.40 + random.uniform(-0.04, 0.08)))

            chosen_shape = shape if (shape in self.NATURAL_STYLES) else random.choice(self.NATURAL_STYLES)
            logger.action("MOUSE", f"Human cursor moving ({start_x}, {start_y}) -> ({x}, {y}) [dist: {int(dist)}px, time: {duration:.2f}s, style: {chosen_shape}]")

            num_steps = max(22, int(duration * 90))
            step_delay = duration / num_steps
            waypoints = self._build_shape_waypoints(start_x, start_y, x, y, w, h, num_steps, chosen_shape)

            # Varied acceleration & deceleration profile along the trajectory
            speed_phase = random.uniform(-0.35, 0.35)
            for idx, (curr_x, curr_y) in enumerate(waypoints, start=1):
                if safety.is_emergency_stopped():
                    safety.reset_hardware_state()
                    return False

                pyautogui.moveTo(curr_x, curr_y, _pause=False)

                s = idx / float(len(waypoints))
                s_shifted = max(0.01, min(0.99, s + speed_phase * math.sin(s * math.pi)))
                speed_envelope = 0.52 + math.sin(s_shifted * math.pi) * 0.78
                step_jitter = random.uniform(-0.0018, 0.0018)
                actual_step_delay = max(0.001, step_delay / max(0.32, speed_envelope) + step_jitter)
                time.sleep(actual_step_delay)

            # Settle onto exact destination coordinate (never misses/overshoots)
            pyautogui.moveTo(x, y, _pause=False)
            self.last_target_position = (x, y)

            if self.on_cursor_ping:
                try:
                    self.on_cursor_ping(x, y)
                except Exception:
                    pass

            return True

        except pyautogui.FailSafeException:
            logger.error_detailed(
                "MOUSE",
                "Fail-safe triggered by mouse movement to screen corner.",
                error_type="FailSafeException",
                coordinates=(x, y),
                suggestion="Mouse reached screen corner. Emergency stop engaged."
            )
            safety.trigger_emergency_stop()
            return False
        except Exception as e:
            logger.error_detailed(
                "MOUSE",
                f"Error in human cursor movement to ({x}, {y}): {e}",
                error_type=type(e).__name__,
                coordinates=(x, y)
            )
            return False

    @serialized_input
    def human_move_random(
        self,
        min_duration: float = 0.25,
        max_duration: float = 0.88,
        min_length: int = 80,
        max_length: int = 520,
        style: Optional[str] = None
    ) -> bool:
        """
        Move the cursor for a random time and random length in a deeply human way.
        Uses variable speed, multi-segment paths, and occasional overshoot/correction.
        Move only: does not click, drag, or trigger unwanted cursor operations.
        Safely stays away from screen corners and bounds.
        """
        if safety.is_emergency_stopped():
            return False

        curr_x, curr_y = self.get_position()
        w, h = self.get_screen_size()

        # Occasionally do a multi-segment move (humans rarely move in one straight arc)
        num_segments = random.choices([1, 2, 3], weights=[0.50, 0.35, 0.15])[0]

        for seg in range(num_segments):
            if safety.is_emergency_stopped():
                return False

            curr_x, curr_y = self.get_position()

            # Random length per segment; later segments are shorter (fatigue-like)
            seg_factor = 1.0 if seg == 0 else random.uniform(0.3, 0.6)
            length = random.uniform(min_length * seg_factor, max_length * seg_factor)

            # Random direction with slight bias toward interesting screen areas
            angle = random.uniform(0, 2 * math.pi)

            target_x = int(curr_x + length * math.cos(angle))
            target_y = int(curr_y + length * math.sin(angle))

            # Safe margins from screen corners and edges (keep away from top tabs)
            margin_x = max(120, min(180, w // 7))
            margin_y = max(140, min(220, h // 6))

            # If outside safe margins, steer naturally toward screen center
            if not (margin_x <= target_x <= w - margin_x and margin_y <= target_y <= h - margin_y):
                center_x = w // 2
                center_y = h // 2
                angle_to_center = math.atan2(center_y - curr_y, center_x - curr_x)
                angle = angle_to_center + random.uniform(-math.pi / 3, math.pi / 3)
                target_x = int(curr_x + length * math.cos(angle))
                target_y = int(curr_y + length * math.sin(angle))

            # Clamp safely
            target_x = max(margin_x, min(w - margin_x, target_x))
            target_y = max(margin_y, min(h - margin_y, target_y))

            # Random duration per segment – earlier segments faster, later slower
            seg_dur_range = (min_duration / num_segments, max_duration / num_segments)
            if min_duration >= 0.25:
                seg_dur_range = (max(0.25, seg_dur_range[0]), max(0.5, seg_dur_range[1]))
            duration = random.uniform(seg_dur_range[0], max(seg_dur_range[0], seg_dur_range[1]))

            logger.action(
                "MOUSE",
                f"Human cursor random motion [seg {seg+1}/{num_segments}]: ~{int(length)}px over {duration:.2f}s to ({target_x}, {target_y})"
            )

            ok = self.human_move_to(target_x, target_y, duration=duration, shape=style)
            if not ok:
                return False

            # Between segments: tiny hesitation as if reconsidering direction
            if seg < num_segments - 1:
                pause = random.uniform(0.05, 0.25)
                time.sleep(pause)

        return True

    @serialized_input
    def move_with_profile(
        self,
        x: int,
        y: int,
        profile: str = "curved",
        duration: Optional[float] = None,
        easing_name: str = "easeInOutQuad"
    ) -> bool:
        """
        Move the cursor using a configurable movement profile:
        - 'direct': straight-line predictable movement.
        - 'smooth': eased movement using configured acceleration/deceleration curves.
        - 'curved': natural curved demonstration movement using cubic Bézier paths.
        """
        profile = (profile or "curved").lower().strip()
        if profile in ("curved", "bezier", "demonstration"):
            return self.human_move_to(x, y, duration=duration)
        elif profile in ("smooth", "eased"):
            return self.move_to(x, y, duration=duration or 0.45, easing_name=easing_name, use_human_curves=False)
        elif profile in ("direct", "linear"):
            return self.move_to(x, y, duration=duration or 0.15, easing_name="linear", use_human_curves=False)
        else:
            # Default to curved demonstration
            return self.human_move_to(x, y, duration=duration)

    @serialized_input
    def natural_line_mouse_move(
        self,
        duration: Optional[float] = None,
        pause: Optional[float] = None,
        step_override: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        Perform varied, smooth human-like mouse movement after a completed line of code.
        Variations include:
          - Movement length: short, medium, or long.
          - Direction: left, right, up, down, diagonal.
          - Speed/Duration: fast, medium, slow.
          - Path: curved Bézier trajectory or smooth easing.
          - Pauses before and after movement.
        Strictly guarantees:
          - Safely bounded away from screen corners, taskbar, destructive controls.
          - Does not click, does not steal focus, does not interfere with caret.
          - Completes 100% before returning.
        """
        if safety.is_emergency_stopped():
            return False

        from automation.timing_controller import timing_controller

        sw, sh = self.get_screen_size()
        curr_x, curr_y = self.get_position()

        # If mouse is in extreme top-left corner, re-center to avoid PyAutoGUI FailSafe corner
        if curr_x < 50 and curr_y < 50:
            curr_x = max(200, sw // 2)
            curr_y = max(200, sh // 2)
            try:
                pyautogui.moveTo(curr_x, curr_y, _pause=False)
            except Exception:
                pass

        step = step_override or timing_controller.generate_line_mouse_step(curr_x, curr_y, sw, sh)
        target_x = int(step["target_x"])
        target_y = int(step["target_y"])
        dur = float(duration if duration is not None else step["duration"])
        pre_p = float(step.get("pre_pause", 0.05)) if pause is None else 0.0
        post_p = float(pause if pause is not None else step.get("post_pause", 0.12))
        prof = str(step.get("profile", "curved"))

        # Pre-movement pause
        if pre_p > 0:
            if not safety.interruptible_sleep(pre_p):
                return False

        logger.action(
            "MOUSE",
            f"Line mouse movement [{step.get('length_category', 'med')}, {step.get('speed_category', 'med')}]: "
            f"({curr_x}, {curr_y}) -> ({target_x}, {target_y}) [{dur:.2f}s, {prof}]"
        )

        # Execute smooth move with chosen profile & optional random shape
        if prof == "curved":
            if "shape" in step:
                ok = self.human_move_to(target_x, target_y, duration=dur, shape=step["shape"])
            else:
                ok = self.human_move_to(target_x, target_y, duration=dur)
        else:
            ok = self.move_to(target_x, target_y, duration=dur, easing_name="easeInOutQuad", use_human_curves=False)

        # Post-movement pause
        if post_p > 0:
            safety.interruptible_sleep(post_p)

        return ok

    @serialized_input
    def move_to(
        self,
        x: int,
        y: int,
        duration: float = 0.45,
        easing_name: str = "easeInOutQuad",
        use_human_curves: bool = True
    ) -> bool:
        """
        Move the cursor to target (x, y) with human dynamics and bounds validation.
        """
        if safety.is_emergency_stopped():
            return False

        if not self.is_within_screen_bounds(x, y):
            w, h = self.get_screen_size()
            logger.error_detailed(
                "MOUSE",
                f"Target coordinates ({x}, {y}) are outside display bounds ({w}x{h}).",
                error_type="CoordinateOutOfBoundsError",
                action_type="move_to",
                action_params={"x": x, "y": y, "duration": duration},
                coordinates=(x, y),
                suggestion=f"Provide coordinates between (0, 0) and ({w}, {h})."
            )
            return False

        if use_human_curves:
            return self.human_move_to(x, y, duration=duration)

        try:
            easing = self.EASING_MAP.get(easing_name, pyautogui.easeInOutQuad)
            logger.action("MOUSE", f"Moving cursor to ({x}, {y}) over {duration:.2f}s")
            
            # Notify visual indicator if registered
            if self.on_cursor_ping:
                try:
                    self.on_cursor_ping(x, y)
                except Exception:
                    pass

            self.last_target_position = (x, y)
            pyautogui.moveTo(x, y, duration=duration, tween=easing)
            return True
        except pyautogui.FailSafeException:
            logger.error_detailed(
                "MOUSE",
                "Fail-safe triggered by mouse movement to screen corner.",
                error_type="FailSafeException",
                coordinates=(x, y),
                suggestion="Mouse reached (0, 0) screen corner. Emergency stop engaged."
            )
            safety.trigger_emergency_stop()
            return False
        except Exception as e:
            logger.error_detailed(
                "MOUSE",
                f"Error moving mouse to ({x}, {y}): {e}",
                error_type=type(e).__name__,
                coordinates=(x, y)
            )
            return False

    def __getattr__(self, name: str):
        if name in (
            "click", "right_click", "double_click", "triple_click",
            "scroll", "mouse_down", "mouse_up", "drag_and_drop",
            "select_text_by_drag", "select_word_at", "select_line_at",
            "deselect_text", "select_all"
        ):
            raise AttributeError(
                f"Mouse function '{name}' has been removed from DeskPilot. "
                "Only mouse cursor movement is supported."
            )
        raise AttributeError(f"'{self.__class__.__name__}' object has no attribute '{name}'")


# Singleton instance
mouse_ctrl = MouseController()
