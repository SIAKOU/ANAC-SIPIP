"""
Camera API Routes
==============

API routes for camera management and operations.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from typing import List
import logging

# Fix the import path - CameraService is in backend.services, not api.services
from ...backend.services.camera_service import CameraService
# Fix the schemas import path - they're in backend.schemas, not api.schemas
from ...backend.schemas.camera import CameraCreate, CameraUpdate, Camera, CameraStatus
from ...backend.database import get_db

router = APIRouter(prefix="/cameras", tags=["Cameras"])
logger = logging.getLogger(__name__)

@router.get("/", response_model=List[Camera])
async def get_cameras(skip: int = 0, limit: int = 100, db = Depends(get_db)):
    """Get all cameras"""
    camera_service = CameraService(db)
    return await camera_service.get_cameras(skip, limit)

@router.get("/{camera_id}", response_model=Camera)
async def get_camera(camera_id: int, db = Depends(get_db)):
    """Get a specific camera by ID"""
    camera_service = CameraService(db)
    camera = await camera_service.get_camera(camera_id)
    if not camera:
        raise HTTPException(status_code=404, detail="Camera not found")
    return camera

@router.post("/", response_model=Camera, status_code=status.HTTP_201_CREATED)
async def create_camera(camera: CameraCreate, db = Depends(get_db)):
    """Create a new camera"""
    camera_service = CameraService(db)
    try:
        return await camera_service.create_camera(camera)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.put("/{camera_id}", response_model=Camera)
async def update_camera(camera_id: int, camera_update: CameraUpdate, db = Depends(get_db)):
    """Update a camera"""
    camera_service = CameraService(db)
    camera = await camera_service.update_camera(camera_id, camera_update)
    if not camera:
        raise HTTPException(status_code=404, detail="Camera not found")
    return camera

@router.delete("/{camera_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_camera(camera_id: int, db = Depends(get_db)):
    """Delete a camera"""
    camera_service = CameraService(db)
    success = await camera_service.delete_camera(camera_id)
    if not success:
        raise HTTPException(status_code=404, detail="Camera not found")
    return

@router.get("/{camera_id}/status", response_model=CameraStatus)
async def get_camera_status(camera_id: str, db = Depends(get_db)):
    """Get the status of a camera"""
    camera_service = CameraService(db)
    try:
        return await camera_service.get_camera_status(camera_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.get("/statuses", response_model=List[CameraStatus])
async def get_all_camera_statuses(db = Depends(get_db)):
    """Get statuses for all cameras"""
    camera_service = CameraService(db)
    return await camera_service.get_all_camera_statuses()

@router.post("/{camera_id}/snapshot")
async def capture_camera_snapshot(camera_id: str, db = Depends(get_db)):
    """Capture a snapshot from a camera"""
    # In a real implementation, this would trigger snapshot capture
    return {"message": f"Snapshot captured for camera {camera_id}"}