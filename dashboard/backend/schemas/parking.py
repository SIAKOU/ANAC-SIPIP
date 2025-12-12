"""
Parking Model Schema
================

Pydantic models for parking-related operations.
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime

class ParkingZoneBase(BaseModel):
    """Base parking zone model"""
    zone_id: str = Field(..., min_length=1, max_length=100)
    name: str = Field(..., min_length=1, max_length=100)
    polygon_points: str = Field(..., description="JSON string of polygon coordinates")
    capacity: int = Field(..., gt=0)
    zone_type: str = Field(default="cars", pattern="^(cars|motorcycles|trucks)$")
    enabled: bool = True

class ParkingZoneCreate(ParkingZoneBase):
    """Model for creating a new parking zone"""
    pass

class ParkingZoneUpdate(BaseModel):
    """Model for updating a parking zone"""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    polygon_points: Optional[str] = None
    capacity: Optional[int] = Field(None, gt=0)
    zone_type: Optional[str] = Field(None, pattern="^(cars|motorcycles|trucks)$")
    enabled: Optional[bool] = None

class ParkingZoneInDBBase(ParkingZoneBase):
    """Base model for parking zone in database"""
    id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class ParkingZone(ParkingZoneInDBBase):
    """Parking zone model for API responses"""
    pass

class ParkingEventBase(BaseModel):
    """Base parking event model"""
    zone_id: str = Field(..., min_length=1, max_length=100)
    occupied: bool
    vehicle_count: int = 0

class ParkingEventCreate(ParkingEventBase):
    """Model for creating a new parking event"""
    pass

class ParkingEventInDBBase(ParkingEventBase):
    """Base model for parking event in database"""
    id: int
    timestamp: datetime
    duration: Optional[int] = None

    class Config:
        from_attributes = True

class ParkingEvent(ParkingEventInDBBase):
    """Parking event model for API responses"""
    pass

class ParkingOccupancy(BaseModel):
    """Model for parking occupancy"""
    zone_id: str
    zone_name: str
    occupied_spaces: int
    total_capacity: int
    occupancy_rate: float
    last_updated: datetime

class ParkingStats(BaseModel):
    """Model for parking statistics"""
    total_zones: int
    total_capacity: int
    occupied_spaces: int
    overall_occupancy_rate: float
    zones: List[ParkingOccupancy]