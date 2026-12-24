"""HyperFrames-compatible HTML/CSS vertical motion composition scaffold (Apache-2.0 target)."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Dict

from shopee_studio.models.footage import ShotSelectionPlan
from shopee_studio.models.script import VideoScript


def generate_hyperframes_project(
    script: VideoScript,
    shot_plan: ShotSelectionPlan,
    output_dir: Path,
    *,
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
) -> Dict[str, str]:
    """Generate a deterministic HTML/CSS vertical composition bundle ready for HyperFrames preview."""
    hf_dir = Path(output_dir)
    hf_dir.mkdir(parents=True, exist_ok=True)

    scene_map = {s.scene_number: s for s in script.scenes}
    timeline_entries = []
    cursor = 0.0
    for shot in shot_plan.shots:
        scene = scene_map.get(shot.scene_number)
        start_s = round(cursor, 3)
        end_s = round(cursor + shot.target_duration_sec, 3)
        timeline_entries.append(
            {
                "sequence_index": shot.sequence_index,
                "scene_number": shot.scene_number,
                "start_sec": start_s,
                "end_sec": end_s,
                "duration_sec": shot.target_duration_sec,
                "angle": shot.angle.value,
                "origin": shot.origin.value,
                "editing_technique": shot.editing_technique,
                "on_screen_text": scene.on_screen_text if scene else "",
                "synthetic_disclosure": shot.synthetic_disclosure,
            }
        )
        cursor = end_s

    timeline_path = hf_dir / "timeline.json"
    timeline_path.write_text(
        json.dumps(
            {
                "engine_target": "hyperframes",
                "installed_note": "HyperFrames CLI is planned (Available but not installed); scaffold generated deterministically.",
                "canvas": {"width": width, "height": height, "fps": fps},
                "total_duration_sec": round(cursor, 3),
                "shots": timeline_entries,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    sections_html = []
    for entry in timeline_entries:
        overlay = html.escape(entry["on_screen_text"])
        badge = html.escape(f"{entry['angle']} · {entry['editing_technique']}")
        synth = (
            f'<div class="synth-badge">{html.escape(entry["synthetic_disclosure"])}</div>'
            if entry["synthetic_disclosure"]
            else ""
        )
        sections_html.append(
            f'    <section class="shot" data-seq="{entry["sequence_index"]}" '
            f'data-start="{entry["start_sec"]}" data-duration="{entry["duration_sec"]}">\n'
            f'      <div class="meta-badge">{badge}</div>\n'
            f'      {synth}\n'
            f'      <div class="safe-caption">{overlay}</div>\n'
            f'    </section>'
        )

    index_html = f"""<!DOCTYPE html>
<html lang="{html.escape(script.language)}">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width={width}, initial-scale=1" />
  <title>Shopee Affiliate AI Studio — HyperFrames Composition</title>
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      width: {width}px;
      height: {height}px;
      background: #0d0d10;
      color: #ffffff;
      font-family: system-ui, -apple-system, sans-serif;
      overflow: hidden;
      position: relative;
    }}
    .shot {{
      position: relative;
      width: {width}px;
      height: {height}px;
      display: flex;
      flex-direction: column;
      justify-content: flex-end;
      padding: 64px 56px {int(height * 0.22)}px 56px;
    }}
    .meta-badge {{
      position: absolute;
      top: 72px;
      left: 56px;
      font-size: 28px;
      padding: 12px 24px;
      background: rgba(0, 0, 0, 0.65);
      border-radius: 999px;
    }}
    .synth-badge {{
      position: absolute;
      top: 140px;
      left: 56px;
      font-size: 24px;
      padding: 8px 18px;
      background: #d97706;
      border-radius: 8px;
    }}
    .safe-caption {{
      font-size: 64px;
      font-weight: 800;
      line-height: 1.15;
      text-shadow: 0 4px 18px rgba(0, 0, 0, 0.75);
    }}
  </style>
</head>
<body>
  <main id="composition" data-width="{width}" data-height="{height}" data-fps="{fps}">
{chr(10).join(sections_html)}
  </main>
</body>
</html>
"""
    index_path = hf_dir / "index.html"
    index_path.write_text(index_html, encoding="utf-8")

    return {
        "index_html": str(index_path),
        "timeline_json": str(timeline_path),
    }
