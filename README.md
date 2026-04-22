# game-qa-mvp

Autonomous boundary testing agent for games — 1-day MVP.

A Python agent that attaches to a running game build, walks the character into every navmesh boundary edge, detects floor clips / soft locks / out-of-bounds geometry, and files structured bug reports with screenshots and Claude vision descriptions.

---

## Repo structure

```
game-qa-mvp/
├── agent/                  # Python agent (runnable)
│   ├── agent.py            # Main exploration loop
│   ├── detect.py           # Bug detectors (floor_clip, stuck, oob)
│   └── report.py           # Screenshot + Claude vision + CSV output
├── unity/
│   └── TelemetryBroadcaster.cs   # Drop into any Unity scene
├── dashboard/
│   └── index.html          # Live agent dashboard (browser)
├── bug-report/
│   └── index.html          # Bug report evidence viewer (browser)
└── docs/
    ├── ARCHITECTURE.md     # Full 5-layer architecture notes
    └── CLAUDE_CODE_BRIEF.md  # Brief for Claude Code
```

---

## Quick start

### 1. Unity side
Drop `unity/TelemetryBroadcaster.cs` onto your player GameObject.
It broadcasts `{x, y, z, vel, floor_y}` over UDP on port 9876 at 30Hz.

### 2. Python agent
```bash
pip install pyautogui mss anthropic
export ANTHROPIC_API_KEY=sk-...
python agent/agent.py
```

### 3. Dashboard
Open `dashboard/index.html` in a browser to see the live map + log + bug cards.

### 4. Bug report viewer
Open `bug-report/index.html` to review filed bugs with annotated diagrams.

---

## Output

Each detected bug produces:
- `qa_output/BUG-XXXX.png` — screenshot at detection moment
- `qa_output/report.csv` — all bugs with coordinates, type, repro count, Claude description

---

## What it detects

| Bug type | Detection logic |
|---|---|
| `FLOOR_CLIP` | `y < floor_y - 0.20m` after boundary contact |
| `SOFT_LOCK` | velocity `< 0.1 m/s` for `> 3s` away from spawn |
| `OOB` | position outside level AABB bounds |

---

## Stack
- Python 3.10+
- `pyautogui` — keyboard/mouse injection
- `mss` — fast screenshots
- `anthropic` — Claude vision for bug descriptions
- Unity 2022+ (for the telemetry hook)
