"""
Detection Model Schema
===================

Pydantic models for detection-related operations.
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict
from datetime import datetime

class DetectionBase(BaseModel):
    """Base detection model"""
    camera_id: str = Field(..., min_length=1, max_length=100)
    object_type: str = Field(..., min_length=1, max_length=100)
    confidence: float = Field(..., ge=0.0, le=1.0)
    x_min: Optional[int] = None
    y_min: Optional[int] = None
    x_max: Optional[int] = None
    y_max: Optional[int] = None

class DetectionCreate(DetectionBase):
    """Model for creating a new detection"""
    pass

class DetectionUpdate(BaseModel):
    """Model for updating a detection"""
    image_path: Optional[str] = None

class DetectionInDBBase(DetectionBase):
    """Base model for detection in database"""
    id: int
    timestamp: datetime
    image_path: Optional[str] = None

    class Config:
        from_attributes = True

class Detection(DetectionInDBBase):
    """Detection model for API responses"""
    pass

class DetectionFilter(BaseModel):
    """Model for filtering detections"""
    camera_id: Optional[str] = None
    object_type: Optional[str] = None
    min_confidence: Optional[float] = Field(None, ge=0.0, le=1.0)
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None

class DetectionStats(BaseModel):
    """Model for detection statistics"""
    total_detections: int
    detections_by_type: Dict[str, int]
    average_confidence: float
    camera_stats: Dict[str, int]