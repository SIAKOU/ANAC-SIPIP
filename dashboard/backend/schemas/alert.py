"""
Alert Model Schema
===============

Pydantic models for alert-related operations.
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime

class AlertBase(BaseModel):
    """Base alert model"""
    alert_type: str = Field(..., min_length=1, max_length=100)
    level: str = Field(default="medium", pattern="^(low|medium|high|critical)$")
    message: str = Field(..., min_length=1)
    camera_id: Optional[str] = None

class AlertCreate(AlertBase):
    """Model for creating a new alert"""
    pass

class AlertUpdate(BaseModel):
    """Model for updating an alert"""
    acknowledged: Optional[bool] = None
    acknowledged_by: Optional[str] = None
    resolved: Optional[bool] = None
    resolved_at: Optional[datetime] = None
    metadata_json: Optional[str] = None

class AlertInDBBase(AlertBase):
    """Base model for alert in database"""
    id: int
    acknowledged: bool
    acknowledged_by: Optional[str] = None
    timestamp: datetime
    resolved: bool
    resolved_at: Optional[datetime] = None
    metadata_json: Optional[str] = None

    class Config:
        from_attributes = True

class Alert(AlertInDBBase):
    """Alert model for API responses"""
    pass

class AlertAcknowledge(BaseModel):
    """Model for acknowledging an alert"""
    alert_id: int
    acknowledged_by: str

class AlertFilter(BaseModel):
    """Model for filtering alerts"""
    alert_type: Optional[str] = None
    level: Optional[str] = None
    camera_id: Optional[str] = None
    acknowledged: Optional[bool] = None
    resolved: Optional[bool] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None