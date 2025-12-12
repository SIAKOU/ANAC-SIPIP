"""
Parking CRUD Operations
==================

CRUD operations for parking management.
"""

from sqlalchemy.future import select
from sqlalchemy import and_, desc, func
from typing import Optional, List, Dict
from datetime import datetime, timedelta

from ..database import ParkingZone, ParkingEvent
from ..schemas.parking import ParkingZoneCreate, ParkingZoneUpdate, ParkingEventCreate

async def get_parking_zone(db, zone_id: int) -> Optional[ParkingZone]:
    """Get a parking zone by ID"""
    result = await db.execute(select(ParkingZone).where(ParkingZone.id == zone_id))
    return result.scalars().first()

async def get_parking_zone_by_zone_id(db, zone_id: str) -> Optional[ParkingZone]:
    """Get a parking zone by zone_id"""
    result = await db.execute(select(ParkingZone).where(ParkingZone.zone_id == zone_id))
    return result.scalars().first()

async def get_parking_zones(db, skip: int = 0, limit: int = 100) -> List[ParkingZone]:
    """Get all parking zones with pagination"""
    result = await db.execute(select(ParkingZone).offset(skip).limit(limit))
    return result.scalars().all()

async def get_enabled_parking_zones(db) -> List[ParkingZone]:
    """Get all enabled parking zones"""
    result = await db.execute(select(ParkingZone).where(ParkingZone.enabled == True))
    return result.scalars().all()

async def create_parking_zone(db, zone: ParkingZoneCreate) -> ParkingZone:
    """Create a new parking zone"""
    db_zone = ParkingZone(
        zone_id=zone.zone_id,
        name=zone.name,
        polygon_points=zone.polygon_points,
        capacity=zone.capacity,
        zone_type=zone.zone_type,
        enabled=zone.enabled
    )
    db.add(db_zone)
    await db.commit()
    await db.refresh(db_zone)
    return db_zone

async def update_parking_zone(db, zone_id: int, zone_update: ParkingZoneUpdate) -> Optional[ParkingZone]:
    """Update a parking zone"""
    db_zone = await get_parking_zone(db, zone_id)
    if not db_zone:
        return None
    
    update_data = zone_update.dict(exclude_unset=True)
    for key, value in update_data.items():
        setattr(db_zone, key, value)
    
    db_zone.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(db_zone)
    return db_zone

async def delete_parking_zone(db, zone_id: int) -> bool:
    """Delete a parking zone"""
    db_zone = await get_parking_zone(db, zone_id)
    if not db_zone:
        return False
    
    await db.delete(db_zone)
    await db.commit()
    return True

async def get_parking_event(db, event_id: int) -> Optional[ParkingEvent]:
    """Get a parking event by ID"""
    result = await db.execute(select(ParkingEvent).where(ParkingEvent.id == event_id))
    return result.scalars().first()

async def get_parking_events(db, skip: int = 0, limit: int = 100) -> List[ParkingEvent]:
    """Get all parking events with pagination, ordered by timestamp descending"""
    result = await db.execute(select(ParkingEvent).order_by(desc(ParkingEvent.timestamp)).offset(skip).limit(limit))
    return result.scalars().all()

async def get_parking_events_by_zone(db, zone_id: str, skip: int = 0, limit: int = 100) -> List[ParkingEvent]:
    """Get parking events for a specific zone"""
    result = await db.execute(
        select(ParkingEvent)
        .where(ParkingEvent.zone_id == zone_id)
        .order_by(desc(ParkingEvent.timestamp))
        .offset(skip)
        .limit(limit)
    )
    return result.scalars().all()

async def create_parking_event(db, event: ParkingEventCreate) -> ParkingEvent:
    """Create a new parking event"""
    db_event = ParkingEvent(
        zone_id=event.zone_id,
        occupied=event.occupied,
        vehicle_count=event.vehicle_count
    )
    db.add(db_event)
    await db.commit()
    await db.refresh(db_event)
    return db_event

async def get_current_occupancy(db) -> List[Dict]:
    """Get current occupancy for all zones"""
    # Get the latest event for each zone
    latest_events_subq = (
        select(
            ParkingEvent.zone_id,
            func.max(ParkingEvent.timestamp).label('latest_timestamp')
        )
        .group_by(ParkingEvent.zone_id)
        .subquery()
    )
    
    # Join with events to get the actual data
    result = await db.execute(
        select(ParkingEvent, ParkingZone.name, ParkingZone.capacity)
        .join(latest_events_subq, 
              and_(ParkingEvent.zone_id == latest_events_subq.c.zone_id,
                   ParkingEvent.timestamp == latest_events_subq.c.latest_timestamp))
        .join(ParkingZone, ParkingEvent.zone_id == ParkingZone.zone_id)
    )
    
    rows = result.all()
    
    occupancy_data = []
    for row in rows:
        event, zone_name, capacity = row
        occupancy_data.append({
            "zone_id": event.zone_id,
            "zone_name": zone_name,
            "occupied_spaces": event.vehicle_count,
            "total_capacity": capacity,
            "occupancy_rate": event.vehicle_count / capacity if capacity > 0 else 0,
            "last_updated": event.timestamp
        })
    
    return occupancy_data

async def get_parking_statistics(db, hours: int = 24) -> Dict:
    """Get parking statistics for the last N hours"""
    since = datetime.utcnow() - timedelta(hours=hours)
    
    # Total zones
    total_zones_result = await db.execute(select(func.count(ParkingZone.id)))
    total_zones = total_zones_result.scalar()
    
    # Total capacity
    total_capacity_result = await db.execute(select(func.sum(ParkingZone.capacity)))
    total_capacity = total_capacity_result.scalar() or 0
    
    # Current occupancy
    current_occupancy = await get_current_occupancy(db)
    occupied_spaces = sum(zone["occupied_spaces"] for zone in current_occupancy)
    
    # Overall occupancy rate
    overall_occupancy_rate = occupied_spaces / total_capacity if total_capacity > 0 else 0
    
    return {
        "total_zones": total_zones,
        "total_capacity": int(total_capacity),
        "occupied_spaces": occupied_spaces,
        "overall_occupancy_rate": overall_occupancy_rate,
        "zones": current_occupancy
    }