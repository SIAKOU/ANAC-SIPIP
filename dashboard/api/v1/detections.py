"""
Detection API Routes
================

API routes for detection management and operations.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from typing import List
import logging

# Fix the import paths - services and schemas are in backend, not api
from ...backend.services.detection_service import DetectionService
from ...backend.schemas.detection import DetectionCreate, Detection, DetectionFilter, DetectionStats
from ...backend.database import get_db

router = APIRouter(prefix="/detections", tags=["Detections"])
logger = logging.getLogger(__name__)

@router.get("/", response_model=List[Detection])
async def get_detections(skip: int = 0, limit: int = 100, db = Depends(get_db)):
    """Get all detections"""
    detection_service = DetectionService(db)
    return await detection_service.get_detections(skip, limit)

@router.get("/statistics", response_model=DetectionStats)
async def get_detection_statistics(hours: int = 24, db = Depends(get_db)):
    """Get detection statistics"""
    detection_service = DetectionService(db)
    return await detection_service.get_detection_statistics(hours)

@router.get("/realtime", response_model=List[Detection])
async def get_real_time_detections(minutes: int = 5, db = Depends(get_db)):
    """Get real-time detections from the last N minutes"""
    detection_service = DetectionService(db)
    return await detection_service.get_real_time_detections(minutes)

@router.get("/{detection_id}", response_model=Detection)
async def get_detection(detection_id: int, db = Depends(get_db)):
    """Get a specific detection by ID"""
    detection_service = DetectionService(db)
    detection = await detection_service.get_detection(detection_id)
    if not detection:
        raise HTTPException(status_code=404, detail="Detection not found")
    return detection

@router.post("/", response_model=Detection, status_code=status.HTTP_201_CREATED)
async def create_detection(detection: DetectionCreate, db = Depends(get_db)):
    """Create a new detection"""
    detection_service = DetectionService(db)
    return await detection_service.create_detection(detection)

@router.delete("/{detection_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_detection(detection_id: int, db = Depends(get_db)):
    """Delete a detection"""
    detection_service = DetectionService(db)
    success = await detection_service.delete_detection(detection_id)
    if not success:
        raise HTTPException(status_code=404, detail="Detection not found")
    return

@router.get("/camera/{camera_id}", response_model=List[Detection])
async def get_detections_by_camera(camera_id: str, skip: int = 0, limit: int = 100, db = Depends(get_db)):
    """Get detections for a specific camera"""
    detection_service = DetectionService(db)
    return await detection_service.get_detections_by_camera(camera_id, skip, limit)

@router.post("/filter", response_model=List[Detection])
async def filter_detections(filter: DetectionFilter, skip: int = 0, limit: int = 100, db = Depends(get_db)):
    """Filter detections based on criteria"""
    detection_service = DetectionService(db)
    return await detection_service.get_detections_by_filter(filter, skip, limit)