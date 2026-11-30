# DeskPilot – Human-Style Code Typing & Desktop Automation

DeskPilot is a Windows desktop automation studio built with Python and CustomTkinter that types source code character-by-character into target IDEs (VS Code, Notepad, or any active window) with realistic human typing cadence, irregular organic cursor motion, mistake simulation, session recovery, and live execution telemetry.

---

## Key Features

### 1. Human-Like Typing Engine & Speed Controls
- **Dynamic Character Difficulty Mode:** Exclusively powers realistic human typing — varies character delay based on physical keyboard row reach (`home_row`, `top_row`, `bottom_row`, `number_row`), symbol transitions, punctuation pauses, and line endings.
- **Custom Speed & Countdown:** Choose preset speeds (`1.0`–`3.5 CPS`), drag the live slider, or enter any custom speed and custom startup countdown delay (`0s` instant or any custom second count).

### 2. Human Mistake Simulator (Chars & Words)
- **Word Jump-Ahead & Transposition Simulation:** Occasionally types a transposed/partial word or upcoming word with natural burst timing, pauses in cognitive realization, erases letter-by-letter with accelerating Backspaces, and types cleanly.
- **Natural Character Typos:** Simulates adjacent QWERTY key slips, double-taps, and missed-Shift symbol slips, erasing character-by-character before recovering.
- **Configurable Modes:** Switch between `Mixed (Both)`, `Words Only`, and `Chars Only` with adjustable typo chance.

### 3. VS Code & Multi-Language Auto-Indent Alignment
- **Target-Aware VS Code Alignment:** Safely normalizes IDE auto-indentation across line breaks (including multiline Python brackets like `arr = [1, 2, 3, ...`, `if / elif / else` blocks, nested JavaScript `{ ... }`, HTML `<tag>` trees, CSS, and SQL) using safe `Shift+Tab` column-0 resets (never `BackSpace`) and verbatim leading whitespace so code never drifts diagonally.

### 4. Organic Natural Mouse Movement (Zero Clicks)
- **Irregular Organic Hand Trajectories:** Every cursor move starts from the actual pointer location and generates an asymmetric human path (`Organic Wrist Arc`, `Subtle Hand Correction`, `Relaxed Casual Drift`, `Asymmetric Human Glide`) with variable acceleration/deceleration and exact destination settling — without straight lines, circles, zig-zags, or infinity loops.
- **Enter & Consecutive Blank-Line Cadence:** Moves once per line break every **4 to 7 continuous Enters** (customizable in **Settings → Mouse**), plus once automatically when consecutive empty new lines (`\n\n`) appear next to each other.
- **Continuous Demo Cursor Tester (2–33s):** Built directly into **Settings → Mouse** to continuously observe random natural cursor moves at custom `2s–33s` intervals until you click **Stop Demo**.
- **100% Non-Destructive:** Clicking, dragging, and scrolling methods are removed from `MouseController` so IDE focus and caret placement are never disrupted.

### 5. Estimated Time (`est: hh mm | upto [N]hr hh mm ap/pm`)
- **Top Toolbar Est Badge + Custom Hours Box:** Displays total estimated duration in **`est: HHh MMm`** alongside the live **`upto Nhr Today/Tmrw hh:mm AM/PM`** clock time (`est: 02h 15m | upto 10hr Tmrw 5:22 AM`). Edit the `[10] hr` input box right beside the badge to change `10` to any custom hours (persisted automatically), with full **Rest ON vs Rest OFF** comparisons on hover and click.

### 6. Auto Pause & Auto Resume Focus Guard (VS Code & Notepad)
- **Toolbar `Auto Pause/Resume: ON / OFF` Pill:** Located directly beside **Rest** in the top toolbar. When active during typing, monitors foreground focus every 250ms: switching away from **VS Code** or **Notepad** (e.g., **WhatsApp** or **Windows Search**) pauses automatically, and returning focus to **VS Code** or **Notepad** automatically resumes typing right where it paused (manual `F6` pauses stay respected).

### 7. Code History, Unsaved Recovery & Continue Stopped Line
- **Automatic Draft & File History:** Even if you paste code without saving to disk and close DeskPilot, reopening restores your last buffer automatically.
- **Stopped Line Highlight & Resume Button:** Stopping mid-file highlights the last stopped line in amber in the editor and enables the tactile **Resume `L<N>`** button to continue straight from that exact character.
- **History Browser:** Browse up to 25 saved and pasted sessions in **HistoryDialog**, inspect stopped lines, and reopen or continue directly.

### 8. DeskPilot v2.0.0 Flat Icons, Responsive Split UI & 12-Step Animated Guide
- **Flat Vector Icon Set & Custom Windows Taskbar Icon:** Uses crisp 8× supersampled flat icons (`ui/icons.py`), pill-bordered hover controls and 3D tactile action buttons (`ui/button_styles.py`), plus multi-size `ui/assets/photos.ico` taskbar integration.
- **Non-Blocking Large File Open:** Reads files over 128 KB off the UI thread with incremental chunked highlighting so the window stays responsive.
- **12-Step Interactive Animated Button Guide:** Open **Guide** in the top toolbar (or **Settings → General → How to Use Guide**) for a sequential, button-by-button explanation paired with live animated Canvas previews for every control.
- **Random Rest Breaks:** Optional human work/break cycles (`20–25m` work, `3–5m` break) with automatic hardware release and auto-resume (`F7` to skip).

---

## Complete UI & Button Reference

### Top Toolbar
- **New:** Clear editor and create a blank draft (`untitled.py`).
- **Open:** Open `.py`, `.js`, `.html`, `.css`, `.sql`, or `.txt` files asynchronously.
- **Save (`F9`):** Save current editor code to disk and update History.
- **History:** Open saved/pasted snippet history and jump straight to stopped lines.
- **Resume / Continue:** Enabled automatically whenever code was stopped mid-run; resumes directly from the highlighted stopped line.
- **Time Badge (`est: hh mm | upto [N]hr Today/Tmrw hh:mm AM/PM`):** Unified duration + custom `[10] hr` completion badge; edit the hours input or hover/click for full Rest ON vs Rest OFF breakdown.
- **Rest: ON / OFF:** Toggle automatic human rest pauses cleanly from the header.
- **Auto Pause/Resume: ON / OFF:** Focus guard beside **Rest** that auto-pauses typing outside VS Code/Notepad and auto-resumes when refocused.
- **Guide:** Open the 12-step animated Button Guide (`HowToUseDialog`).
- **Settings (`Ctrl+,`):** Show or collapse the resizable right-side Settings Panel.

### Editor Header & Settings Panel
- **Language / Indent Width (`2/4/8`) / Font Size (`10–32px`, default `10px`) / Copy / Expand:** Switch syntax lexer, tab width, scaled code + gutter font size, copy full code, or maximize editor width.
- **Settings Tabs (`Auto`, `Rest`, `Mouse`, `General`):** Configure CPS speed, Dynamic Character Difficulty cadence, typo simulation, smart VS Code indent, rest intervals, 4–7 Enter mouse rules, movement styles, 2–33s Continuous Demo Tester, and Startup Countdown.
- **Action Dock (`START F5`, `Pause F6`, `Resume F7`, `Stop F8`):** Function-coded emerald/amber/cobalt/crimson tactile & pill execution controls that adapt automatically between 1×4 and 2×2 layouts when resized.

---

## Global Hotkeys & Shortcuts

| Key | Action |
|---|---|
| `F5` | Start Automation |
| `F6` | Pause at exact character |
| `F7` | Resume (or Skip active Rest Break) |
| `F8` | Stop safely & save stopped line |
| `F9` | Save current code to file |
| `F10` | Mark Recovery Checkpoint at cursor / typing line |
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
   The launcher detects Python, creates `venv\`, upgrades `pip` / `setuptools` / `wheel`, installs `requirements.txt`, and launches DeskPilot.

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

If PowerShell blocks script activation, run DeskPilot directly with the virtual environment Python:

```powershell
.\venv\Scripts\python.exe main.py
```

---

## Running Automated Tests

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v
```
