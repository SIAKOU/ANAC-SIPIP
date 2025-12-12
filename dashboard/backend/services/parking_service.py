"""
Parking Service
=============

Business logic for parking management and operations.
"""

from typing import List, Optional, Dict
from datetime import datetime
import logging

from ..crud import parking as parking_crud
from ..schemas.parking import ParkingZoneCreate, ParkingZoneUpdate, ParkingEventCreate, ParkingStats, ParkingOccupancy
from ..database import get_db

logger = logging.getLogger(__name__)

class ParkingService:
    """Service layer for parking operations"""
    
    def __init__(self, db_session):
        self.db = db_session
    
    # Zone operations
    async def get_parking_zone(self, zone_id: int):
        """Get a parking zone by ID"""
        return await parking_crud.get_parking_zone(self.db, zone_id)
    
    async def get_parking_zone_by_zone_id(self, zone_id: str):
        """Get a parking zone by zone_id"""
        return await parking_crud.get_parking_zone_by_zone_id(self.db, zone_id)
    
    async def get_parking_zones(self, skip: int = 0, limit: int = 100):
        """Get all parking zones"""
        return await parking_crud.get_parking_zones(self.db, skip, limit)
    
    async def get_enabled_parking_zones(self):
        """Get all enabled parking zones"""
        return await parking_crud.get_enabled_parking_zones(self.db)
    
    async def create_parking_zone(self, zone_create: ParkingZoneCreate):
        """Create a new parking zone"""
        # Check if zone_id already exists
        existing_zone = await parking_crud.get_parking_zone_by_zone_id(self.db, zone_create.zone_id)
        if existing_zone:
            raise ValueError(f"Parking zone with ID {zone_create.zone_id} already exists")
        
        zone = await parking_crud.create_parking_zone(self.db, zone_create)
        logger.info(f"Created parking zone: {zone.name} ({zone.zone_id})")
        return zone
    
    async def update_parking_zone(self, zone_id: int, zone_update: ParkingZoneUpdate):
        """Update a parking zone"""
        zone = await parking_crud.update_parking_zone(self.db, zone_id, zone_update)
        if zone:
            logger.info(f"Updated parking zone: {zone.name} ({zone.zone_id})")
        return zone
    
    async def delete_parking_zone(self, zone_id: int):
        """Delete a parking zone"""
        result = await parking_crud.delete_parking_zone(self.db, zone_id)
        if result:
            logger.info(f"Deleted parking zone ID: {zone_id}")
        return result
    
    # Event operations
    async def get_parking_event(self, event_id: int):
        """Get a parking event by ID"""
        return await parking_crud.get_parking_event(self.db, event_id)
    
    async def get_parking_events(self, skip: int = 0, limit: int = 100):
        """Get all parking events"""
        return await parking_crud.get_parking_events(self.db, skip, limit)
    
    async def get_parking_events_by_zone(self, zone_id: str, skip: int = 0, limit: int = 100):
        """Get parking events for a specific zone"""
        return await parking_crud.get_parking_events_by_zone(self.db, zone_id, skip, limit)
    
    async def create_parking_event(self, event_create: ParkingEventCreate):
        """Create a new parking event"""
        event = await parking_crud.create_parking_event(self.db, event_create)
        logger.info(f"Created parking event for zone {event.zone_id}: {'occupied' if event.occupied else 'vacant'}")
        return event
    
    # Statistics and reporting
    async def get_current_occupancy(self) -> List[ParkingOccupancy]:
        """Get current occupancy for all zones"""
        occupancy_data = await parking_crud.get_current_occupancy(self.db)
        return [ParkingOccupancy(**data) for data in occupancy_data]
    
    async def get_parking_statistics(self, hours: int = 24) -> ParkingStats:
        """Get parking statistics"""
        stats_dict = await parking_crud.get_parking_statistics(self.db, hours)
        return ParkingStats(**stats_dict)
    
    async def get_zone_occupancy_history(self, zone_id: str, days: int = 7):
        """Get occupancy history for a specific zone"""
        # This would implement history retrieval logic
        # For now, we'll return current occupancy
        occupancy = await self.get_current_occupancy()
        return [zone for zone in occupancy if zone.zone_id == zone_id]