"""
Detection Service
==============

Business logic for detection management and operations.
"""

from typing import List, Optional, Dict
from datetime import datetime, timedelta
import logging

from ..crud import detection as detection_crud
from ..schemas.detection import DetectionCreate, DetectionFilter, DetectionStats
from ..database import get_db

logger = logging.getLogger(__name__)

class DetectionService:
    """Service layer for detection operations"""
    
    def __init__(self, db_session):
        self.db = db_session
    
    async def get_detection(self, detection_id: int):
        """Get a detection by ID"""
        return await detection_crud.get_detection(self.db, detection_id)
    
    async def get_detections(self, skip: int = 0, limit: int = 100):
        """Get all detections"""
        return await detection_crud.get_detections(self.db, skip, limit)
    
    async def get_detections_by_camera(self, camera_id: str, skip: int = 0, limit: int = 100):
        """Get detections for a specific camera"""
        return await detection_crud.get_detections_by_camera(self.db, camera_id, skip, limit)
    
    async def get_detections_by_filter(self, filter: DetectionFilter, skip: int = 0, limit: int = 100):
        """Get detections based on filter criteria"""
        # This would implement filtering logic
        # For now, we'll return all detections
        return await detection_crud.get_detections(self.db, skip, limit)
    
    async def create_detection(self, detection_create: DetectionCreate):
        """Create a new detection"""
        detection = await detection_crud.create_detection(self.db, detection_create)
        logger.info(f"Created detection: {detection.object_type} with confidence {detection.confidence}")
        return detection
    
    async def update_detection(self, detection_id: int, detection_update):
        """Update a detection"""
        detection = await detection_crud.update_detection(self.db, detection_id, detection_update)
        if detection:
            logger.info(f"Updated detection ID: {detection_id}")
        return detection
    
    async def delete_detection(self, detection_id: int):
        """Delete a detection"""
        result = await detection_crud.delete_detection(self.db, detection_id)
        if result:
            logger.info(f"Deleted detection ID: {detection_id}")
        return result
    
    async def get_detection_statistics(self, hours: int = 24) -> DetectionStats:
        """Get detection statistics"""
        stats_dict = await detection_crud.get_detection_statistics(self.db, hours)
        return DetectionStats(**stats_dict)
    
    async def get_real_time_detections(self, minutes: int = 5):
        """Get detections from the last N minutes"""
        since = datetime.utcnow() - timedelta(minutes=minutes)
        return await detection_crud.get_detections_after_timestamp(self.db, since)