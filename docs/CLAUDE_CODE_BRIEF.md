# CLAUDE CODE BRIEF — game-qa-mvp

This is a 1-day MVP of an autonomous game QA agent that walks a game character
into every navmesh boundary edge, detects bugs, and files structured reports.

---

## What exists already

### agent/ (Python)
- `agent.py` — main exploration loop. Uses a wall-follower heuristic + Go-Explore
  checkpointing to reach every boundary edge. Fires 8 probe angles per edge.
- `detect.py` — three detectors: floor_clip (y drops below floor plane),
  stuck (velocity < 0.1 m/s for 3s), oob (outside level AABB).
- `report.py` — screenshot with mss, Claude vision description, CSV output.

### unity/
- `TelemetryBroadcaster.cs` — drop on player GameObject, broadcasts
  `{x, y, z, vel, floor_y, yaw}` over UDP at 30Hz.

### dashboard/index.html
- Live browser dashboard showing: minimap with agent trail + bug markers,
  terminal log, bug cards with diagrams. Currently a simulation — needs to
  connect to real agent output.

### bug-report/index.html
- Bug evidence viewer: annotated cross-section diagrams for each bug type
  (floor_clip, soft_lock, oob) with metadata and repro steps.
  Three tabs, one per bug. Currently uses hardcoded example data.

---

## What to build next (priority order)

### 1. Wire up the dashboard to real agent output
The dashboard (`dashboard/index.html`) currently simulates the agent.
Replace the simulation with a real WebSocket connection to a local server
that the Python agent writes to.

Suggested approach:
- Add a small `server.py` using `websockets` or Flask-SocketIO
- Agent calls `server.emit_event(type, data)` on each log line / bug found
- Dashboard connects to `ws://localhost:8765` and renders real events

### 2. Navmesh boundary edge extraction
`agent._build_frontier()` currently returns hardcoded offsets.
Replace with real navmesh parsing:
- Export navmesh as JSON from Unity (see Unity docs: `NavMesh.CalculateTriangulation`)
- Parse triangle edges — boundary edges are edges shared by only one triangle
- Sort by distance from agent for efficient traversal

### 3. Teleport / checkpoint restore
`agent._restore_checkpoint()` is stubbed out.
Implement using a Unity console command or a second UDP channel:
- Add a `TeleportReceiver.cs` Unity script that listens on port 9877
- Receives `{x, z}` JSON and calls `transform.position = new Vector3(x, y, z)`
- Python sends to this port when restoring

### 4. Bug report viewer — connect to real data
`bug-report/index.html` uses hardcoded example bugs.
Replace with:
- Read `qa_output/report.csv` via a local API endpoint
- Render one tab per filed bug, using the actual screenshot PNG
- Keep the cross-section diagrams as fallback if screenshot is missing

### 5. False positive filter
Some floor_clip detections are false positives (stairs, ramps).
Add a confirmation pass:
- After first detection, restore checkpoint and retry 2 more times
- Only call `file_bug()` if detected on ≥ 2/3 attempts
- Already have `reproduced` field in CSV for this

---

## Known issues to fix

- `agent._look_toward()` — mouse sensitivity is hardcoded at 3px/degree.
  Make this configurable per game (`--sensitivity` CLI flag).
- `detect.is_stuck()` — can false-positive on loading screens (velocity = 0).
  Add a `_is_loading` flag driven by a telemetry field from Unity.
- `dashboard/index.html` — the agent stops after visiting all 11 hardcoded
  probe targets. Real version should loop indefinitely until Ctrl+C.

---

## Running locally

```bash
cd agent
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-...

# In Unity: attach TelemetryBroadcaster.cs to player, hit Play
# Then:
python agent.py --port 9876 --bounds -500 500 -500 500
```

Open `dashboard/index.html` in browser to watch live.

---

## File a bug manually (for testing without a game)

```python
from detect import read_telemetry
from report import file_bug

# Fake telemetry
t = {"x": -84.2, "y": -0.41, "z": -91.3, "vel": 0.0, "floor_y": 0.0}
file_bug("FLOOR_CLIP", t, probe_angle=45)
```

This will take a desktop screenshot, describe it with Claude, and write to
`qa_output/report.csv`.
