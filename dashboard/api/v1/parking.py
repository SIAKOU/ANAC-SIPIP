"""
Parking API Routes
==============

API routes for parking management and operations.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from typing import List
import logging

# Fix the import paths - services and schemas are in backend, not api
from ...backend.services.parking_service import ParkingService
from ...backend.schemas.parking import ParkingZoneCreate, ParkingZoneUpdate, ParkingZone, ParkingEventCreate, ParkingEvent, ParkingStats, ParkingOccupancy
from ...backend.database import get_db

router = APIRouter(prefix="/parking", tags=["Parking"])
logger = logging.getLogger(__name__)

# Zone operations
@router.get("/zones", response_model=List[ParkingZone])
async def get_parking_zones(skip: int = 0, limit: int = 100, db = Depends(get_db)):
    """Get all parking zones"""
    parking_service = ParkingService(db)
    return await parking_service.get_parking_zones(skip, limit)

@router.get("/zones/{zone_id}", response_model=ParkingZone)
async def get_parking_zone(zone_id: int, db = Depends(get_db)):
    """Get a specific parking zone by ID"""
    parking_service = ParkingService(db)
    zone = await parking_service.get_parking_zone(zone_id)
    if not zone:
        raise HTTPException(status_code=404, detail="Parking zone not found")
    return zone

@router.post("/zones", response_model=ParkingZone, status_code=status.HTTP_201_CREATED)
async def create_parking_zone(zone: ParkingZoneCreate, db = Depends(get_db)):
    """Create a new parking zone"""
    parking_service = ParkingService(db)
    try:
        return await parking_service.create_parking_zone(zone)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.put("/zones/{zone_id}", response_model=ParkingZone)
async def update_parking_zone(zone_id: int, zone_update: ParkingZoneUpdate, db = Depends(get_db)):
    """Update a parking zone"""
    parking_service = ParkingService(db)
    zone = await parking_service.update_parking_zone(zone_id, zone_update)
    if not zone:
        raise HTTPException(status_code=404, detail="Parking zone not found")
    return zone

@router.delete("/zones/{zone_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_parking_zone(zone_id: int, db = Depends(get_db)):
    """Delete a parking zone"""
    parking_service = ParkingService(db)
    success = await parking_service.delete_parking_zone(zone_id)
    if not success:
        raise HTTPException(status_code=404, detail="Parking zone not found")
    return

# Event operations
@router.get("/events", response_model=List[ParkingEvent])
async def get_parking_events(skip: int = 0, limit: int = 100, db = Depends(get_db)):
    """Get all parking events"""
    parking_service = ParkingService(db)
    return await parking_service.get_parking_events(skip, limit)

@router.get("/events/{event_id}", response_model=ParkingEvent)
async def get_parking_event(event_id: int, db = Depends(get_db)):
    """Get a specific parking event by ID"""
    parking_service = ParkingService(db)
    event = await parking_service.get_parking_event(event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Parking event not found")
    return event

@router.post("/events", response_model=ParkingEvent, status_code=status.HTTP_201_CREATED)
async def create_parking_event(event: ParkingEventCreate, db = Depends(get_db)):
    """Create a new parking event"""
    parking_service = ParkingService(db)
    return await parking_service.create_parking_event(event)

@router.get("/events/zone/{zone_id}", response_model=List[ParkingEvent])
async def get_parking_events_by_zone(zone_id: str, skip: int = 0, limit: int = 100, db = Depends(get_db)):
    """Get parking events for a specific zone"""
    parking_service = ParkingService(db)
    return await parking_service.get_parking_events_by_zone(zone_id, skip, limit)

# Statistics and reporting
@router.get("/occupancy", response_model=List[ParkingOccupancy])
async def get_current_occupancy(db = Depends(get_db)):
    """Get current occupancy for all zones"""
    parking_service = ParkingService(db)
    return await parking_service.get_current_occupancy()

@router.get("/occupancy/{zone_id}", response_model=List[ParkingOccupancy])
async def get_zone_occupancy_history(zone_id: str, days: int = 7, db = Depends(get_db)):
    """Get occupancy history for a specific zone"""
    parking_service = ParkingService(db)
    return await parking_service.get_zone_occupancy_history(zone_id, days)

@router.get("/statistics", response_model=ParkingStats)
async def get_parking_statistics(hours: int = 24, db = Depends(get_db)):
    """Get parking statistics"""
    parking_service = ParkingService(db)
    return await parking_service.get_parking_statistics(hours)