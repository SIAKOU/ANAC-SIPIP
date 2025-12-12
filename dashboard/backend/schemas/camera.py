"""
Camera Model Schema
=================

Pydantic models for camera-related operations.
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime

class CameraBase(BaseModel):
    """Base camera model"""
    camera_id: str = Field(..., min_length=1, max_length=100)
    name: str = Field(..., min_length=1, max_length=100)
    url: str = Field(..., min_length=1)
    location: Optional[str] = Field(None, max_length=200)
    enabled: bool = True
    priority: int = Field(default=1, ge=1, le=10)
    fps: float = Field(default=30.0, gt=0)
    width: int = Field(default=1920, gt=0)
    height: int = Field(default=1080, gt=0)

class CameraCreate(CameraBase):
    """Model for creating a new camera"""
    pass

class CameraUpdate(BaseModel):
    """Model for updating a camera"""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    url: Optional[str] = Field(None, min_length=1)
    location: Optional[str] = Field(None, max_length=200)
    enabled: Optional[bool] = None
    priority: Optional[int] = Field(None, ge=1, le=10)
    fps: Optional[float] = Field(None, gt=0)
    width: Optional[int] = Field(None, gt=0)
    height: Optional[int] = Field(None, gt=0)

class CameraInDBBase(CameraBase):
    """Base model for camera in database"""
    id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class Camera(CameraInDBBase):
    """Camera model for API responses"""
    pass

class CameraStatus(BaseModel):
    """Model for camera status"""
    camera_id: str
    is_connected: bool
    last_seen: Optional[datetime] = None
    error_message: Optional[str] = None
    fps_actual: Optional[float] = None
    resolution: Optional[str] = None

class CameraSnapshotRequest(BaseModel):
    """Model for requesting a camera snapshot"""
    camera_id: str
    timestamp: Optional[datetime] = None