"""
detect.py — bug detectors
Each function reads the current telemetry dict and returns True if a bug is detected.
Telemetry schema: {x: float, y: float, z: float, vel: float, floor_y: float}
"""

import socket
import json
import time
from collections import deque

# ── module-level state ─────────────────────────────────────────────────────

_vel_history: deque = deque(maxlen=200)   # (timestamp, velocity) pairs
_floor_y: float | None = None             # last known floor y-coordinate
_spawn_x: float | None = None            # spawn position (set on first reading)
_spawn_z: float | None = None

# Thresholds — tune per game
FLOOR_CLIP_DELTA  = -0.20    # metres below floor_y to trigger
STUCK_VELOCITY    = 0.10     # m/s — below this counts as "not moving"
STUCK_DURATION    = 3.0      # seconds of low velocity to flag soft lock
SPAWN_RADIUS      = 5.0      # metres — ignore stuck near spawn point


# ── telemetry reader ───────────────────────────────────────────────────────

_sock: socket.socket | None = None

def read_telemetry(port: int = 9876) -> dict:
    """
    Block until one UDP packet arrives from the Unity hook.
    Returns parsed JSON: {x, y, z, vel, floor_y}
    """
    global _sock, _spawn_x, _spawn_z
    if _sock is None:
        _sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        _sock.bind(("", port))
        _sock.settimeout(5.0)

    data, _ = _sock.recvfrom(1024)
    t = json.loads(data.decode())

    # Record spawn on first packet
    if _spawn_x is None:
        _spawn_x, _spawn_z = t["x"], t["z"]

    return t


# ── detectors ─────────────────────────────────────────────────────────────

def is_floor_clip(t: dict) -> bool:
    """
    True when the player's y-coordinate drops more than FLOOR_CLIP_DELTA
    below the last known floor plane.

    floor_y is updated whenever the player has significant velocity (i.e. is
    actually moving on the floor, not falling).
    """
    global _floor_y

    if t["vel"] > 0.05:
        _floor_y = t["floor_y"]

    if _floor_y is None:
        return False

    return t["y"] < (_floor_y + FLOOR_CLIP_DELTA)


def is_stuck(t: dict) -> bool:
    """
    True when velocity has been below STUCK_VELOCITY for STUCK_DURATION seconds,
    and the player is not near the spawn point (where standing still is expected).
    """
    now = time.time()
    _vel_history.append((now, t["vel"]))

    # Trim entries older than STUCK_DURATION + a small buffer
    cutoff = now - (STUCK_DURATION + 0.5)
    while _vel_history and _vel_history[0][0] < cutoff:
        _vel_history.popleft()

    # Need enough samples to cover the full window
    if len(_vel_history) < 10:
        return False

    window_start = _vel_history[0][0]
    if (now - window_start) < STUCK_DURATION:
        return False

    # All readings in window below threshold?
    all_slow = all(v < STUCK_VELOCITY for _, v in _vel_history)
    if not all_slow:
        return False

    # Ignore if near spawn
    if _spawn_x is not None:
        dx = t["x"] - _spawn_x
        dz = t["z"] - _spawn_z
        if (dx * dx + dz * dz) < SPAWN_RADIUS ** 2:
            return False

    return True


def is_oob(t: dict,
           xmin: float = -500, xmax: float = 500,
           zmin: float = -500, zmax: float = 500) -> bool:
    """
    True when the player's position is outside the level AABB.
    Set bounds from the level's navmesh extents or design doc.
    """
    return not (xmin < t["x"] < xmax and zmin < t["z"] < zmax)


# ── reset ──────────────────────────────────────────────────────────────────

def reset_state():
    """Call when restoring a checkpoint to clear running windows."""
    global _floor_y, _spawn_x, _spawn_z
    _vel_history.clear()
    _floor_y = None
