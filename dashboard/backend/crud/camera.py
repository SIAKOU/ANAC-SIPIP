"""
Camera CRUD Operations
===================

CRUD operations for camera management.
"""

from sqlalchemy.future import select
from sqlalchemy import and_
from typing import Optional, List
from datetime import datetime

# Handle imports differently based on execution context
try:
    from ..models.camera import Camera
    from ..schemas.camera import CameraCreate, CameraUpdate
except (ImportError, ValueError):
    # Fallback for direct execution
    import sys
    from pathlib import Path
    current_dir = Path(__file__).parent.resolve()
    sys.path.insert(0, str(current_dir.parent))
    from models.camera import Camera
    from schemas.camera import CameraCreate, CameraUpdate

async def get_camera(db, camera_id: int) -> Optional[Camera]:
    """Get a camera by ID"""
    result = await db.execute(select(Camera).where(Camera.id == camera_id))
    return result.scalars().first()

async def get_camera_by_camera_id(db, camera_id: str) -> Optional[Camera]:
    """Get a camera by camera_id"""
    result = await db.execute(select(Camera).where(Camera.camera_id == camera_id))
    return result.scalars().first()

async def get_cameras(db, skip: int = 0, limit: int = 100) -> List[Camera]:
    """Get all cameras with pagination"""
    result = await db.execute(select(Camera).offset(skip).limit(limit))
    return result.scalars().all()

async def get_enabled_cameras(db) -> List[Camera]:
    """Get all enabled cameras"""
    result = await db.execute(select(Camera).where(Camera.enabled == True))
    return result.scalars().all()

async def create_camera(db, camera: CameraCreate) -> Camera:
    """Create a new camera"""
    db_camera = Camera(
        camera_id=camera.camera_id,
        name=camera.name,
        url=camera.url,
        location=camera.location,
        enabled=camera.enabled,
        priority=camera.priority,
        fps=camera.fps,
        width=camera.width,
        height=camera.height
    )
    db.add(db_camera)
    await db.commit()
    await db.refresh(db_camera)
    return db_camera

async def update_camera(db, camera_id: int, camera_update: CameraUpdate) -> Optional[Camera]:
    """Update a camera"""
    db_camera = await get_camera(db, camera_id)
    if not db_camera:
        return None
    
    update_data = camera_update.dict(exclude_unset=True)
    for key, value in update_data.items():
        setattr(db_camera, key, value)
    
    db_camera.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(db_camera)
    return db_camera

async def delete_camera(db, camera_id: int) -> bool:
    """Delete a camera"""
    db_camera = await get_camera(db, camera_id)
    if not db_camera:
        return False
    
    await db.delete(db_camera)
    await db.commit()
    return True