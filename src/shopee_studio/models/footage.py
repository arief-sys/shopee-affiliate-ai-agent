"""Multi-angle footage intelligence and shot selection schemas."""

from __future__ import annotations

from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field

from shopee_studio.models.common import MediaOrigin


class CameraAngleType(str, Enum):
    FRONT = "front"
    SIDE = "side"
    REAR = "rear"
    THREE_QUARTER = "three_quarter"
    TOP_DOWN = "top_down"
    LOW_ANGLE = "low_angle"
    MACRO = "macro"
    EXTREME_CLOSE_UP = "extreme_close_up"
    WIDE_SHOT = "wide_shot"
    MEDIUM_SHOT = "medium_shot"
    LIFESTYLE = "lifestyle"
    HANDHELD = "handheld"
    ORBIT_ROTATIONAL = "orbit_rotational"
    CAMERA_MOVEMENT = "camera_movement"
    PRODUCT_MOVEMENT = "product_movement"
    UNKNOWN = "unknown"


class ClipMetadata(BaseModel):
    clip_id: str
    file_path: str
    origin: MediaOrigin = MediaOrigin.AUTHENTIC_USER_FOOTAGE
    duration_sec: float = Field(ge=0)
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    fps: float = Field(gt=0)
    has_audio: bool = False
    visual_quality_score: float = Field(default=0.0, ge=0, le=1)
    product_visibility_score: float = Field(default=0.0, ge=0, le=1)


class FootageInventory(BaseModel):
    clips: List[ClipMetadata] = Field(default_factory=list)
    total_duration_sec: float = Field(default=0.0, ge=0)


class CameraAngleRecord(BaseModel):
    clip_id: str
    start_sec: float = Field(ge=0)
    end_sec: float = Field(gt=0)
    angle: CameraAngleType
    confidence: float = Field(ge=0, le=1)
    motion_characteristic: str = ""
    subject_position: str = ""
    is_synthetic: bool = False


class SceneBoundary(BaseModel):
    clip_id: str
    scene_index: int = Field(ge=1)
    start_sec: float = Field(ge=0)
    end_sec: float = Field(gt=0)
    composition_note: str = ""


class BestMoment(BaseModel):
    clip_id: str
    start_sec: float = Field(ge=0)
    end_sec: float = Field(gt=0)
    angle: CameraAngleType
    reason: str
    score: float = Field(ge=0, le=1)


class ShotSelectionItem(BaseModel):
    sequence_index: int = Field(ge=1)
    scene_number: int = Field(ge=1)
    clip_id: str
    source_start_sec: float = Field(ge=0)
    source_end_sec: float = Field(gt=0)
    target_duration_sec: float = Field(gt=0)
    angle: CameraAngleType
    origin: MediaOrigin = MediaOrigin.AUTHENTIC_USER_FOOTAGE
    editing_technique: str = "cut_to_cut"
    narration_excerpt: str = ""
    synthetic_disclosure: Optional[str] = None


class ShotSelectionPlan(BaseModel):
    shots: List[ShotSelectionItem] = Field(default_factory=list)
    total_duration_sec: float = Field(default=0.0, ge=0)
    contains_synthetic_media: bool = False


class ContactSheetSpec(BaseModel):
    output_path: str = "CONTACT_SHEET.JPG"
    columns: int = Field(default=4, ge=1)
    rows: int = Field(default=4, ge=1)
    frame_timestamps_sec: List[float] = Field(default_factory=list)
