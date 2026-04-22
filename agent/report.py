"""
report.py — bug filing
Takes a screenshot, gets a Claude vision description, writes to CSV.
"""

import base64
import csv
import os
import time
from pathlib import Path

import mss
import mss.tools
import anthropic

OUTPUT_DIR = Path("./qa_output")
CSV_PATH   = OUTPUT_DIR / "report.csv"

_client: anthropic.Anthropic | None = None
_bug_counter = 0

CSV_HEADERS = ["id", "timestamp", "type", "x", "y", "z", "floor_y",
               "vel", "probe_angle", "reproduced", "screenshot", "description"]


def file_bug(bug_type: str, telemetry: dict, probe_angle: int = 0, reproduced: str = "3/3"):
    """
    Main entry point. Call this when a detector fires.
    bug_type: "FLOOR_CLIP" | "SOFT_LOCK" | "OOB"
    telemetry: the dict from read_telemetry() at the exact detection moment
    """
    global _bug_counter
    _bug_counter += 1

    OUTPUT_DIR.mkdir(exist_ok=True)
    bug_id = f"BUG-{str(_bug_counter).zfill(4)}"
    ts     = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())

    # 1. Screenshot
    img_path = _take_screenshot(bug_id)

    # 2. Claude vision description
    description = _describe(img_path, bug_type, telemetry)

    # 3. Write to CSV
    _write_csv(bug_id, ts, bug_type, telemetry, probe_angle, reproduced, img_path, description)

    print(f"[report] {bug_id} {bug_type} @ ({telemetry['x']:.1f}, {telemetry['z']:.1f}) → {img_path.name}")
    return bug_id


# ── screenshot ─────────────────────────────────────────────────────────────

def _take_screenshot(bug_id: str) -> Path:
    img_path = OUTPUT_DIR / f"{bug_id.lower()}.png"
    with mss.mss() as sct:
        # Capture the primary monitor
        monitor = sct.monitors[1]
        shot = sct.grab(monitor)
        mss.tools.to_png(shot.rgb, shot.size, output=str(img_path))
    return img_path


# ── Claude vision ──────────────────────────────────────────────────────────

def _describe(img_path: Path, bug_type: str, t: dict) -> str:
    global _client
    if _client is None:
        _client = anthropic.Anthropic()

    with open(img_path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode()

    prompt = (
        f"This is a screenshot from a game QA agent. "
        f"A {bug_type} bug was detected at position "
        f"x={t['x']:.1f}, y={t['y']:.1f}, z={t['z']:.1f}. "
        f"In 2 sentences, describe what visually went wrong for a QA ticket. "
        f"Be specific about what you see in the image."
    )

    msg = _client.messages.create(
        model="claude-opus-4-6",
        max_tokens=200,
        messages=[{
            "role": "user",
            "content": [
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": "image/png",
                        "data": b64,
                    },
                },
                {"type": "text", "text": prompt},
            ],
        }],
    )
    return msg.content[0].text.strip()


# ── CSV ────────────────────────────────────────────────────────────────────

def _write_csv(bug_id, ts, bug_type, t, probe_angle, reproduced, img_path, description):
    write_header = not CSV_PATH.exists()

    with open(CSV_PATH, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_HEADERS)
        if write_header:
            writer.writeheader()
        writer.writerow({
            "id":          bug_id,
            "timestamp":   ts,
            "type":        bug_type,
            "x":           round(t["x"], 2),
            "y":           round(t["y"], 2),
            "z":           round(t["z"], 2),
            "floor_y":     round(t.get("floor_y", 0), 2),
            "vel":         round(t.get("vel", 0), 2),
            "probe_angle": probe_angle,
            "reproduced":  reproduced,
            "screenshot":  str(img_path),
            "description": description,
        })
