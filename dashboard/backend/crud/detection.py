"""
Detection CRUD Operations
=====================

CRUD operations for detection management.
"""

from sqlalchemy.future import select
from sqlalchemy import and_, desc, func
from typing import Optional, List, Dict
from datetime import datetime, timedelta

from ..database import Detection
from ..schemas.detection import DetectionCreate, DetectionUpdate

async def get_detection(db, detection_id: int) -> Optional[Detection]:
    """Get a detection by ID"""
    result = await db.execute(select(Detection).where(Detection.id == detection_id))
    return result.scalars().first()

async def get_detections(db, skip: int = 0, limit: int = 100) -> List[Detection]:
    """Get all detections with pagination, ordered by timestamp descending"""
    result = await db.execute(select(Detection).order_by(desc(Detection.timestamp)).offset(skip).limit(limit))
    return result.scalars().all()

async def get_detections_by_camera(db, camera_id: str, skip: int = 0, limit: int = 100) -> List[Detection]:
    """Get detections for a specific camera"""
    result = await db.execute(
        select(Detection)
        .where(Detection.camera_id == camera_id)
        .order_by(desc(Detection.timestamp))
        .offset(skip)
        .limit(limit)
    )
    return result.scalars().all()

async def get_detections_by_object_type(db, object_type: str, skip: int = 0, limit: int = 100) -> List[Detection]:
    """Get detections for a specific object type"""
    result = await db.execute(
        select(Detection)
        .where(Detection.object_type == object_type)
        .order_by(desc(Detection.timestamp))
        .offset(skip)
        .limit(limit)
    )
    return result.scalars().all()

async def get_detections_after_timestamp(db, timestamp: datetime, skip: int = 0, limit: int = 100) -> List[Detection]:
    """Get detections after a specific timestamp"""
    result = await db.execute(
        select(Detection)
        .where(Detection.timestamp >= timestamp)
        .order_by(desc(Detection.timestamp))
        .offset(skip)
        .limit(limit)
    )
    return result.scalars().all()

async def create_detection(db, detection: DetectionCreate) -> Detection:
    """Create a new detection"""
    db_detection = Detection(
        camera_id=detection.camera_id,
        object_type=detection.object_type,
        confidence=detection.confidence,
        x_min=detection.x_min,
        y_min=detection.y_min,
        x_max=detection.x_max,
        y_max=detection.y_max
    )
    db.add(db_detection)
    await db.commit()
    await db.refresh(db_detection)
    return db_detection

async def update_detection(db, detection_id: int, detection_update: DetectionUpdate) -> Optional[Detection]:
    """Update a detection"""
    db_detection = await get_detection(db, detection_id)
    if not db_detection:
        return None
    
    update_data = detection_update.dict(exclude_unset=True)
    for key, value in update_data.items():
        setattr(db_detection, key, value)
    
    await db.commit()
    await db.refresh(db_detection)
    return db_detection

async def delete_detection(db, detection_id: int) -> bool:
    """Delete a detection"""
    db_detection = await get_detection(db, detection_id)
    if not db_detection:
        return False
    
    await db.delete(db_detection)
    await db.commit()
    return True

async def get_detection_statistics(db, hours: int = 24) -> Dict:
    """Get detection statistics for the last N hours"""
    since = datetime.utcnow() - timedelta(hours=hours)
    
    # Total detections
    total_result = await db.execute(
        select(func.count(Detection.id))
        .where(Detection.timestamp >= since)
    )
    total_detections = total_result.scalar()
    
    # Detections by type
    type_result = await db.execute(
        select(Detection.object_type, func.count(Detection.id))
        .where(Detection.timestamp >= since)
        .group_by(Detection.object_type)
    )
    detections_by_type = dict(type_result.all())
    
    # Average confidence
    avg_result = await db.execute(
        select(func.avg(Detection.confidence))
        .where(Detection.timestamp >= since)
    )
    average_confidence = avg_result.scalar() or 0.0
    
    # Detections by camera
    camera_result = await db.execute(
        select(Detection.camera_id, func.count(Detection.id))
        .where(Detection.timestamp >= since)
        .group_by(Detection.camera_id)
    )
    camera_stats = dict(camera_result.all())
    
    return {
        "total_detections": total_detections,
        "detections_by_type": detections_by_type,
        "average_confidence": float(average_confidence),
        "camera_stats": camera_stats
    }