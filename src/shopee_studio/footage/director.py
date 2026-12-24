"""Multi-Angle Intelligent Footage Director — selects rhythmic shots aligned to narration."""

from __future__ import annotations

from typing import Dict, List, Tuple

from shopee_studio.models.common import MediaOrigin
from shopee_studio.models.footage import (
    BestMoment,
    CameraAngleRecord,
    CameraAngleType,
    FootageInventory,
    ShotSelectionItem,
    ShotSelectionPlan,
)
from shopee_studio.models.script import VideoScript

SHOT_DURATION_DEFAULTS: Dict[str, Tuple[float, float]] = {
    "quick_impact": (0.5, 1.0),
    "detail_insert": (1.0, 2.0),
    "product_showcase": (2.0, 3.0),
    "demonstration": (3.0, 5.0),
    "explanatory": (5.0, 7.0),
}

PURPOSE_ANGLE_PRIORITY: Dict[str, List[CameraAngleType]] = {
    "quick_impact": [
        CameraAngleType.FRONT,
        CameraAngleType.THREE_QUARTER,
        CameraAngleType.ORBIT_ROTATIONAL,
        CameraAngleType.MACRO,
        CameraAngleType.EXTREME_CLOSE_UP,
    ],
    "detail_insert": [
        CameraAngleType.MACRO,
        CameraAngleType.EXTREME_CLOSE_UP,
        CameraAngleType.TOP_DOWN,
        CameraAngleType.FRONT,
        CameraAngleType.SIDE,
    ],
    "product_showcase": [
        CameraAngleType.THREE_QUARTER,
        CameraAngleType.ORBIT_ROTATIONAL,
        CameraAngleType.FRONT,
        CameraAngleType.SIDE,
        CameraAngleType.REAR,
    ],
    "demonstration": [
        CameraAngleType.MEDIUM_SHOT,
        CameraAngleType.LIFESTYLE,
        CameraAngleType.HANDHELD,
        CameraAngleType.PRODUCT_MOVEMENT,
        CameraAngleType.TOP_DOWN,
    ],
    "explanatory": [
        CameraAngleType.WIDE_SHOT,
        CameraAngleType.MEDIUM_SHOT,
        CameraAngleType.LIFESTYLE,
        CameraAngleType.FRONT,
    ],
}

TECHNIQUE_FOR_PURPOSE: Dict[str, str] = {
    "quick_impact": "product_reveal",
    "detail_insert": "detail_insert",
    "product_showcase": "match_cut",
    "demonstration": "continuity_cut",
    "explanatory": "cut_to_cut",
}


def _pick_best_candidate(
    candidates: List[CameraAngleRecord],
    preferred_angles: List[CameraAngleType],
    score_map: Dict[Tuple[str, float, float], float],
    last_pair: Tuple[str, CameraAngleType] | None,
    used_counts: Dict[Tuple[str, float, float], int],
) -> CameraAngleRecord:
    def rank_key(rec: CameraAngleRecord) -> Tuple[int, int, int, int, int, float]:
        # 1. Prefer clips matching a requested non-UNKNOWN angle first
        if rec.angle in preferred_angles:
            angle_mismatch = 0
            angle_rank = preferred_angles.index(rec.angle)
        elif rec.angle == CameraAngleType.UNKNOWN:
            angle_mismatch = 1
            angle_rank = len(preferred_angles) + 1
        else:
            angle_mismatch = 1
            angle_rank = len(preferred_angles)

        # 2. Always prefer unused exact scene intervals before repeating any span
        span_key = (rec.clip_id, rec.start_sec, rec.end_sec)
        used_count = used_counts.get(span_key, 0)

        # 3. Prefer usable spans >= 0.8s over micro-cuts
        short_penalty = 1 if (rec.end_sec - rec.start_sec) < 0.8 else 0

        # 4. Avoid repeating exact same (clip_id, angle) back-to-back if alternatives exist
        repeat_penalty = 1 if (last_pair and (rec.clip_id, rec.angle) == last_pair) else 0

        # 5. Higher measured score wins (tie-break by earlier natural progression)
        score = score_map.get(span_key, rec.confidence)
        return (angle_mismatch, used_count, short_penalty, repeat_penalty, angle_rank, -score)

    return min(candidates, key=rank_key)


def select_shots_for_script(
    script: VideoScript,
    inventory: FootageInventory,
    angles: List[CameraAngleRecord],
    best_moments: List[BestMoment],
) -> ShotSelectionPlan:
    """Select multi-angle rhythmic shots honoring narration meaning and duration defaults."""
    if not angles:
        raise ValueError("No camera angle records available for shot selection.")
    if not inventory.clips:
        raise ValueError("FootageInventory is empty.")

    score_map = {(m.clip_id, m.start_sec, m.end_sec): m.score for m in best_moments}
    shots: List[ShotSelectionItem] = []
    last_pair: Tuple[str, CameraAngleType] | None = None
    used_counts: Dict[Tuple[str, float, float], int] = {}
    seq = 1

    for scene in script.scenes:
        purpose = scene.suggested_shot_purpose if scene.suggested_shot_purpose in SHOT_DURATION_DEFAULTS else "product_showcase"
        min_d, max_d = SHOT_DURATION_DEFAULTS[purpose]
        preferred = PURPOSE_ANGLE_PRIORITY.get(purpose, PURPOSE_ANGLE_PRIORITY["product_showcase"])
        remaining = round(float(scene.duration_sec), 3)

        while remaining >= 0.4:
            target_dur = min(remaining, max_d)
            if remaining - target_dur < min_d and remaining <= max_d * 1.35:
                target_dur = remaining
            target_dur = round(max(0.5, target_dur), 3)

            chosen = _pick_best_candidate(angles, preferred, score_map, last_pair, used_counts)
            span_key = (chosen.clip_id, chosen.start_sec, chosen.end_sec)
            used_counts[span_key] = used_counts.get(span_key, 0) + 1
            avail_dur = max(0.5, round(chosen.end_sec - chosen.start_sec, 3))
            used_dur = round(min(target_dur, avail_dur), 3)
            src_start = round(chosen.start_sec, 3)
            src_end = round(min(chosen.end_sec, src_start + used_dur), 3)

            technique = TECHNIQUE_FOR_PURPOSE.get(purpose, "cut_to_cut")
            if last_pair and last_pair[0] != chosen.clip_id and technique == "cut_to_cut":
                technique = "continuity_cut"

            shots.append(
                ShotSelectionItem(
                    sequence_index=seq,
                    scene_number=scene.scene_number,
                    clip_id=chosen.clip_id,
                    source_start_sec=src_start,
                    source_end_sec=src_end,
                    target_duration_sec=target_dur,
                    angle=chosen.angle,
                    origin=MediaOrigin.SYNTHETIC_AI_MEDIA if chosen.is_synthetic else MediaOrigin.AUTHENTIC_USER_FOOTAGE,
                    editing_technique=technique,
                    narration_excerpt=scene.voiceover_text[:80],
                    synthetic_disclosure="Synthetic angle" if chosen.is_synthetic else None,
                )
            )
            last_pair = (chosen.clip_id, chosen.angle)
            seq += 1
            remaining = round(remaining - target_dur, 3)

    total = round(sum(s.target_duration_sec for s in shots), 3)
    contains_synthetic = any(s.origin == MediaOrigin.SYNTHETIC_AI_MEDIA for s in shots)
    return ShotSelectionPlan(
        shots=shots,
        total_duration_sec=total,
        contains_synthetic_media=contains_synthetic,
    )
