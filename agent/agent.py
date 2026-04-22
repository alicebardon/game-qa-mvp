"""
agent.py — boundary walking agent
Attaches to a running game, explores navmesh edges, files bugs.

Usage:
    python agent.py --port 9876 --bounds -500 500 -500 500
"""

import argparse
import math
import time

import pyautogui

from detect import read_telemetry, is_floor_clip, is_stuck, is_oob
from report import file_bug

# Probe angles (degrees) fired at each boundary edge
PROBE_ANGLES = [0, 15, -15, 30, -30, 45, -45, 90]

# Distance threshold to consider "arrived" at a target (metres)
ARRIVE_THRESHOLD = 0.5

# Speed (keyboard held duration per step, seconds)
STEP_DURATION = 0.05


class BoundaryAgent:
    def __init__(self, telemetry_port: int = 9876, level_bounds: tuple = (-500, 500, -500, 500)):
        self.port = telemetry_port
        self.bounds = level_bounds          # xmin, xmax, zmin, zmax
        self.checkpoints: list[dict] = []   # Go-Explore saved states
        self.visited: set[tuple] = set()    # grid cell keys (1m resolution)
        self.frontier: list[dict] = []      # boundary edges to probe next

    # ── main loop ──────────────────────────────────────────────────────────

    def run(self):
        print("[agent] Starting. Press Ctrl+C to stop.")
        while True:
            t = read_telemetry(self.port)

            self._mark_visited(t)
            self._save_checkpoint(t)

            # detectors run on agent's current position every frame
            if is_floor_clip(t):
                file_bug("FLOOR_CLIP", t)
                self._restore_checkpoint()

            elif is_stuck(t):
                file_bug("SOFT_LOCK", t)
                self._restore_checkpoint()

            elif is_oob(t, *self.bounds):
                file_bug("OOB", t)
                self._restore_checkpoint()

            else:
                self._move_toward_frontier(t)

            time.sleep(1 / 30)  # 30Hz tick

    # ── movement ───────────────────────────────────────────────────────────

    def _move_toward_frontier(self, t: dict):
        """Walk toward the next unexplored boundary edge."""
        if not self.frontier:
            self.frontier = self._build_frontier(t)

        if not self.frontier:
            # Nothing left — wander randomly
            self._press_forward(STEP_DURATION)
            return

        target = self.frontier[0]
        dx = target["x"] - t["x"]
        dz = target["z"] - t["z"]
        dist = math.sqrt(dx * dx + dz * dz)

        if dist < ARRIVE_THRESHOLD:
            self.frontier.pop(0)
            self._fire_probes(t)
        else:
            # Rotate toward target then move forward
            angle = math.degrees(math.atan2(dx, dz))
            self._look_toward(angle, t.get("yaw", 0))
            self._press_forward(STEP_DURATION)

    def _fire_probes(self, t: dict):
        """At a boundary edge, try all 8 probe angles."""
        for angle in PROBE_ANGLES:
            self._look_toward(t.get("yaw", 0) + angle, t.get("yaw", 0))
            self._press_forward(STEP_DURATION * 3)
            time.sleep(0.05)

    def _press_forward(self, duration: float):
        pyautogui.keyDown("w")
        time.sleep(duration)
        pyautogui.keyUp("w")

    def _look_toward(self, target_yaw: float, current_yaw: float):
        """Move mouse to rotate toward target angle."""
        delta = (target_yaw - current_yaw + 180) % 360 - 180
        # 1 degree ≈ 3 mouse pixels (tune per game sensitivity)
        pyautogui.moveRel(int(delta * 3), 0, duration=0.02)

    # ── Go-Explore ─────────────────────────────────────────────────────────

    def _save_checkpoint(self, t: dict):
        """Save state if this cell is genuinely new."""
        cell = self._cell_key(t)
        if cell not in self.visited:
            self.checkpoints.append({"x": t["x"], "z": t["z"], "yaw": t.get("yaw", 0)})

    def _restore_checkpoint(self):
        """Teleport back to nearest checkpoint and keep exploring."""
        if not self.checkpoints:
            return
        # In a real impl: use game console command or cheat code to teleport.
        # Simplest option for Unity: expose a /teleport UDP command in the hook.
        cp = self.checkpoints[-1]
        print(f"[agent] Restoring checkpoint ({cp['x']:.1f}, {cp['z']:.1f})")
        # self._send_teleport(cp["x"], cp["z"])

    # ── helpers ────────────────────────────────────────────────────────────

    def _mark_visited(self, t: dict):
        self.visited.add(self._cell_key(t))

    @staticmethod
    def _cell_key(t: dict, resolution: float = 1.0) -> tuple:
        return (round(t["x"] / resolution), round(t["z"] / resolution))

    def _build_frontier(self, t: dict) -> list[dict]:
        """
        Real impl: parse navmesh boundary edges from a JSON export.
        Stub: return cardinal directions from current position.
        """
        offsets = [(5, 0), (-5, 0), (0, 5), (0, -5),
                   (5, 5), (-5, 5), (5, -5), (-5, -5)]
        return [{"x": t["x"] + dx, "z": t["z"] + dz} for dx, dz in offsets]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=9876)
    parser.add_argument("--bounds", type=float, nargs=4,
                        default=[-500, 500, -500, 500],
                        metavar=("XMIN", "XMAX", "ZMIN", "ZMAX"))
    args = parser.parse_args()

    agent = BoundaryAgent(
        telemetry_port=args.port,
        level_bounds=tuple(args.bounds),
    )
    agent.run()
