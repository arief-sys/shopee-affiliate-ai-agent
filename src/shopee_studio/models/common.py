"""Common enums and base metadata models."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class IntegrationStatus(str, Enum):
    INSTALLED_AND_VERIFIED = "Installed and verified"
    INSTALLED_NOT_VERIFIED = "Installed but not verified"
    AVAILABLE_NOT_INSTALLED = "Available but not installed"
    REQUIRES_AUTHENTICATION = "Requires authentication"
    REQUIRES_PAID_API = "Requires paid API access"
    UNSUPPORTED_OR_UNAVAILABLE = "Unsupported or unavailable"


class PlatformTarget(str, Enum):
    SHOPEE_VIDEO = "shopee_video"
    TIKTOK = "tiktok"
    INSTAGRAM_REELS = "instagram_reels"


class MediaOrigin(str, Enum):
    AUTHENTIC_USER_FOOTAGE = "authentic_user_footage"
    AUTHENTIC_PRODUCT_PHOTO = "authentic_product_photo"
    SYNTHETIC_AI_MEDIA = "synthetic_ai_media"


class ApprovalStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    REVISION_REQUESTED = "revision_requested"


class VersionedArtifact(BaseModel):
    artifact_id: str
    artifact_type: str
    version: int = Field(default=1, ge=1)
    path: Optional[str] = None
    created_at: datetime = Field(default_factory=utc_now)
    created_by_agent: str
    origin: Optional[MediaOrigin] = None
    notes: str = ""
