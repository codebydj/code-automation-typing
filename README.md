# DeskPilot – Human-Style Code Typing & Desktop Automation

DeskPilot is a Windows desktop automation studio built with Python and CustomTkinter that types source code character-by-character into target IDEs (VS Code, Notepad, or any active window) with natural human cadence, multi-shape cursor motion, typo simulation, session recovery, and live progress telemetry.

---

## Key Features

### 1. Human-Like Typing Engine & Speed Controls
- **Dynamic Character Difficulty Mode:** Varies typing delay per character based on keyboard row reach (`home_row`, `top_row`, `bottom_row`, `number_row`), symbol transitions, punctuation pauses, and line endings.
- **Fixed CPS Mode:** Constant metronomic character cadence (`1 / CPS`) for predictable speed.
- **Custom Speed & Countdown:** Choose quick CPS presets (`1.0`–`3.5 CPS`) or enter any custom speed, plus preset or custom startup countdown delays (`0s` instant up to any custom second count).

### 2. Human Mistake Simulator (Chars & Words)
- **Word Jump-Ahead Simulation:** Occasionally types a nearby upcoming word, pauses briefly like a human noticing the error, deletes character-by-character with Backspace, and continues typing the real word.
- **Adjacent-Key Character Typos:** Simulates realistic neighboring key slips and erases one keystroke at a time.
- **Configurable Modes:** Switch between `Both (Words + Chars)`, `Words Only`, or `Chars Only` with adjustable probability (`chance`).

### 3. VS Code & Multi-Language Auto-Indent Alignment
- **Target-Aware VS Code Alignment:** Safely normalizes IDE auto-indentation across line breaks (including multiline Python brackets like `arr = [1, 2, 3, ...`, `if / elif / else` blocks, nested JavaScript `{ ... }`, HTML `<tag>` trees, CSS, and SQL) using safe `Shift+Tab` column resets and verbatim leading whitespace so code never staircase-drifts.

### 4. Natural Human Mouse Movement (Zero Clicks)
- **Irregular Organic Hand Trajectories:** Every cursor move starts from the actual pointer location and follows a dynamically generated asymmetric human path (`Organic Wrist Arc`, `Subtle Hand Correction`, `Relaxed Casual Drift`, `Asymmetric Human Glide`) with variable acceleration/deceleration and exact destination settling — avoiding circles, straight lines, zig-zags, and infinity loops.
- **Enter & Blank-Line Cadence:** Triggers once per line break every **4 to 7 continuous Enters** (customizable in **Settings → Mouse**), plus once automatically when consecutive empty new lines (`\n\n`) appear together.
- **Continuous Demo Cursor Tester (2–33s):** Built directly into **Settings → Mouse** to continuously test natural cursor styles at customizable `2s–33s` random gaps until you click **Stop**.
- **100% Non-Destructive:** All clicking, dragging, and scrolling methods are removed from `MouseController` so focus, text selection, and caret placement in your IDE are never disturbed.

### 5. Clock Completion ETA (`hh:mm AM/PM`) & Live Telemetry
- **Wall-Clock Finish Prediction:** Displays both total estimated duration (`HH:MM:SS`) and the projected local completion time (`hh:mm AM/PM`, e.g. `11:48 PM`) if automation starts right away.
- **Live Editor Pointer:** Highlights the active line and exact character cursor inside DeskPilot while typing.

### 6. Code History, Unsaved Recovery & Continue Stopped Line
- **Automatic Draft & File History:** Even if you paste code without saving to disk and close DeskPilot, reopening the app restores your latest buffer automatically.
- **Last Stopped Line Highlight & Continue:** Stopping mid-file highlights the last stopped line in amber (`❚`) and enables **Continue**, resuming automation from that exact character without re-typing finished lines.
- **History Browser:** Browse recent pasted, opened, and saved code sessions, inspect stopped lines, and reopen or continue directly.

### 7. Modern Split IDE Workspace & Interactive Button Guide
- **Adjustable Split Screen:** Left-side code editor (with Pygments syntax highlighting, synchronized line numbers, adjustable indent width, and custom font sizing `10px–32px`) alongside a resizable right-side Settings Panel.
- **Non-Blocking Large File Open:** Reads large source files off the UI thread and highlights incrementally so the window stays responsive.
- **Header Tooltips & Animated Guide:** Every toolbar button includes descriptive hover tooltips, plus an interactive **Guide / How to Use** window (`Settings → General` or top-right **Guide** button) with live animated Canvas previews for every control.
- **Random Rest Breaks:** Optional automatic work/break cycles (`20–25m` work, `3–5m` break) with hardware key release and auto-resume (`F7` to skip).

---

## Global Hotkeys & Shortcuts

| Key | Action |
|---|---|
| `F5` | Start Automation |
| `F6` | Pause at exact character |
| `F7` | Resume (or Skip active Rest Break) |
| `F8` | Stop safely & save stopped line |
| `F9` | Save current code to file |
| `F10` | Set Recovery Checkpoint at cursor / typing line |
| `Ctrl+,` | Show / Focus right Settings Panel |
| `Ctrl+G` | Jump to line in editor |
| `Ctrl+F` | Find text in editor |
| `Ctrl+Alt+Esc` | Emergency Stop (or move mouse to top-left screen corner) |

---

## Getting Started (Windows)

### Option A: Quick Setup from GitHub (`start_deskpilot.bat`)

1. **Install Python 3.10 – 3.13** from [python.org/downloads](https://www.python.org/downloads/) and check **"Add python.exe to PATH"** during installation.
2. **Clone the repository:**
   ```bash
   git clone https://github.com/codebydj/code-automation-typing.git
   cd code-automation-typing
   ```
3. **Run the automated launcher:**
   Double-click `start_deskpilot.bat` (or run `start_deskpilot.bat` in Command Prompt / PowerShell).
   The launcher automatically detects Python, creates `venv\`, upgrades `pip` / `setuptools` / `wheel`, installs dependencies from `requirements.txt`, and launches DeskPilot.

---

### Option B: Manual Launch from Terminal (GitHub or Local Source)

```powershell
# 1. Clone the repo (skip if you already have the folder)
git clone https://github.com/codebydj/code-automation-typing.git
cd code-automation-typing

# 2. Create and activate a virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1

# 3. Install required packages
python -m pip install --upgrade pip setuptools wheel
python -m pip install -r requirements.txt

# 4. Launch DeskPilot
python main.py
```

If PowerShell blocks script activation, run the app directly using the virtual environment Python without activating:

```powershell
.\venv\Scripts\python.exe main.py
```

---

## Running Automated Tests

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v
```
