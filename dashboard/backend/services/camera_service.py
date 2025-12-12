"""
Camera Service
============

Business logic for camera management and operations.
"""

import threading
import time
from typing import List, Optional
from datetime import datetime
import logging
import asyncio

from ..crud import camera as camera_crud
from ..schemas.camera import CameraCreate, CameraUpdate, CameraStatus
from ..database import get_db
from .core_integration import get_core_integration_service

logger = logging.getLogger(__name__)

# Global reference to connection manager for status updates
_status_update_manager = None

def set_status_update_manager(manager):
    """Set the global connection manager for status updates"""
    global _status_update_manager
    _status_update_manager = manager

class CameraService:
    """Service layer for camera operations"""
    
    def __init__(self, db_session):
        self.db = db_session
        self.core_service = get_core_integration_service()
        self._sync_thread = None
        self._sync_running = False
        self._start_sync_thread()
    
    def _start_sync_thread(self):
        """Start the background synchronization thread"""
        if not self._sync_running:
            self._sync_running = True
            self._sync_thread = threading.Thread(target=self._sync_loop, daemon=True)
            self._sync_thread.start()
            logger.info("Started camera synchronization thread")
    
    def _sync_loop(self):
        """Background loop for periodic synchronization"""
        # Create a new event loop for this thread
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        while self._sync_running:
            try:
                # Synchronize every 30 seconds
                time.sleep(30)
                # Run synchronization
                loop.run_until_complete(self._sync_with_core_system_internal())
            except Exception as e:
                logger.error(f"Error in synchronization loop: {e}")
    
    async def _sync_with_core_system_internal(self):
        """Internal method to synchronize with core system"""
        try:
            # Get all cameras from database
            cameras = await camera_crud.get_cameras(self.db)
            
            # Sync each camera with core system
            for camera in cameras:
                camera_data = {
                    "camera_id": camera.camera_id,
                    "name": camera.name,
                    "url": camera.url,
                    "location": camera.location,
                    "enabled": camera.enabled,
                    "fps": camera.fps,
                    "width": camera.width,
                    "height": camera.height
                }
                
                # Try to add/update camera in core system
                try:
                    # Check if camera exists in core system
                    core_status = self.core_service.get_camera_status(camera.camera_id)
                    if core_status:
                        # Update existing camera
                        self.core_service.update_camera(camera.camera_id, camera_data)
                        logger.info(f"Updated camera {camera.camera_id} in core system")
                    else:
                        # Add new camera
                        self.core_service.add_camera(camera_data)
                        logger.info(f"Added camera {camera.camera_id} to core system")
                except Exception as e:
                    logger.warning(f"Failed to sync camera {camera.camera_id} with core system: {e}")
            
            logger.debug("Completed synchronization with core system")
        except Exception as e:
            logger.error(f"Error during synchronization with core system: {e}")
    
    async def stop_sync(self):
        """Stop the synchronization thread"""
        self._sync_running = False
        if self._sync_thread and self._sync_thread.is_alive():
            self._sync_thread.join(timeout=5)
        logger.info("Stopped camera synchronization thread")
    
    async def get_camera(self, camera_id: int):
        """Get a camera by ID"""
        return await camera_crud.get_camera(self.db, camera_id)
    
    async def get_camera_by_camera_id(self, camera_id: str):
        """Get a camera by camera_id"""
        return await camera_crud.get_camera_by_camera_id(self.db, camera_id)
    
    async def get_cameras(self, skip: int = 0, limit: int = 100):
        """Get all cameras"""
        return await camera_crud.get_cameras(self.db, skip, limit)
    
    async def get_enabled_cameras(self):
        """Get all enabled cameras"""
        return await camera_crud.get_enabled_cameras(self.db)
    
    async def create_camera(self, camera_create: CameraCreate):
        """Create a new camera"""
        # Check if camera_id already exists
        existing_camera = await camera_crud.get_camera_by_camera_id(self.db, camera_create.camera_id)
        if existing_camera:
            raise ValueError(f"Camera with ID {camera_create.camera_id} already exists")
        
        camera = await camera_crud.create_camera(self.db, camera_create)
        logger.info(f"Created camera: {camera.name} ({camera.camera_id})")
        
        # Try to add camera to core system
        try:
            camera_data = {
                "camera_id": camera.camera_id,
                "name": camera.name,
                "url": camera.url,
                "location": camera.location,
                "enabled": camera.enabled,
                "fps": camera.fps,
                "width": camera.width,
                "height": camera.height
            }
            result = self.core_service.add_camera(camera_data)
            if result:
                logger.info(f"Successfully added camera {camera.camera_id} to core system")
            else:
                logger.warning(f"Failed to add camera {camera.camera_id} to core system")
        except Exception as e:
            logger.warning(f"Failed to add camera to core system: {e}")
        
        return camera
    
    async def update_camera(self, camera_id: int, camera_update: CameraUpdate):
        """Update a camera"""
        camera = await camera_crud.update_camera(self.db, camera_id, camera_update)
        if camera:
            logger.info(f"Updated camera: {camera.name} ({camera.camera_id})")
            
            # Try to update camera in core system
            try:
                camera_data = {
                    "camera_id": camera.camera_id,
                    "name": camera.name,
                    "url": camera.url,
                    "location": camera.location,
                    "enabled": camera.enabled,
                    "fps": camera.fps,
                    "width": camera.width,
                    "height": camera.height
                }
                result = self.core_service.update_camera(camera.camera_id, camera_data)
                if result:
                    logger.info(f"Successfully updated camera {camera.camera_id} in core system")
                else:
                    logger.warning(f"Failed to update camera {camera.camera_id} in core system")
            except Exception as e:
                logger.warning(f"Failed to update camera in core system: {e}")
        return camera
    
    async def delete_camera(self, camera_id: int):
        """Delete a camera"""
        # First get the camera to get its camera_id
        camera = await camera_crud.get_camera(self.db, camera_id)
        if not camera:
            return False
            
        result = await camera_crud.delete_camera(self.db, camera_id)
        if result:
            logger.info(f"Deleted camera ID: {camera_id}")
            
            # Try to delete camera from core system
            try:
                delete_result = self.core_service.delete_camera(camera.camera_id)
                if delete_result:
                    logger.info(f"Successfully deleted camera {camera.camera_id} from core system")
                else:
                    logger.warning(f"Failed to delete camera {camera.camera_id} from core system")
            except Exception as e:
                logger.warning(f"Failed to delete camera from core system: {e}")
        return result
    
    async def get_camera_status(self, camera_id: str) -> CameraStatus:
        """Get the status of a camera"""
        # Try to get status from core system first
        core_status = self.core_service.get_camera_status(camera_id)
        
        if core_status:
            return CameraStatus(
                camera_id=core_status.get("camera_id", camera_id),
                is_connected=core_status.get("status") == "connected",
                last_seen=datetime.fromisoformat(core_status.get("last_seen", datetime.utcnow().isoformat())),
                fps_actual=core_status.get("fps", 0),
                resolution=core_status.get("resolution", "unknown")
            )
        
        # Fallback to database
        camera = await camera_crud.get_camera_by_camera_id(self.db, camera_id)
        if not camera:
            raise ValueError(f"Camera with ID {camera_id} not found")
        
        return CameraStatus(
            camera_id=camera.camera_id,
            is_connected=True,  # Mock value
            last_seen=datetime.utcnow(),
            fps_actual=camera.fps,
            resolution=f"{camera.width}x{camera.height}"
        )    
    
    async def get_all_camera_statuses(self) -> List[CameraStatus]:
        """Get statuses for all cameras"""
        # Try to get statuses from core system first
        core_statuses = self.core_service.get_camera_statuses()
        
        if core_statuses:
            statuses = []
            for core_status in core_statuses:
                try:
                    status = CameraStatus(
                        camera_id=core_status.get("camera_id", ""),
                        is_connected=core_status.get("status") == "connected",
                        last_seen=datetime.fromisoformat(core_status.get("last_seen", datetime.utcnow().isoformat())),
                        fps_actual=core_status.get("fps", 0),
                        resolution=core_status.get("resolution", "unknown")
                    )
                    statuses.append(status)
                except Exception as e:
                    logger.warning(f"Error processing camera status: {e}")
            return statuses

        # Fallback to database
        cameras = await camera_crud.get_cameras(self.db)
        statuses = []        
        for camera in cameras:
            status = CameraStatus(
                camera_id=camera.camera_id,
                is_connected=True,  # Mock value
                last_seen=datetime.utcnow(),
                fps_actual=camera.fps,
                resolution=f"{camera.width}x{camera.height}"
            )
            statuses.append(status)
        
        return statuses
    
    async def sync_with_core_system(self):
        """Synchronize all cameras with the core system"""
        try:
            # Get all cameras from database
            cameras = await camera_crud.get_cameras(self.db)
            
            # Sync each camera with core system
            for camera in cameras:
                camera_data = {
                    "camera_id": camera.camera_id,
                    "name": camera.name,
                    "url": camera.url,
                    "location": camera.location,
                    "enabled": camera.enabled,
                    "fps": camera.fps,
                    "width": camera.width,
                    "height": camera.height
                }
                
                # Try to add/update camera in core system
                try:
                    # Check if camera exists in core system
                    core_status = self.core_service.get_camera_status(camera.camera_id)
                    if core_status:
                        # Update existing camera
                        self.core_service.update_camera(camera.camera_id, camera_data)
                        logger.info(f"Updated camera {camera.camera_id} in core system")
                    else:
                        # Add new camera
                        self.core_service.add_camera(camera_data)
                        logger.info(f"Added camera {camera.camera_id} to core system")
                except Exception as e:
                    logger.warning(f"Failed to sync camera {camera.camera_id} with core system: {e}")
            
            logger.info("Completed synchronization with core system")
        except Exception as e:
            logger.error(f"Error during synchronization with core system: {e}")
    
    async def broadcast_camera_statuses(self):
        """Broadcast current camera statuses to all WebSocket subscribers"""
        try:
            if _status_update_manager is None:
                return
                
            statuses = await self.get_all_camera_statuses()
            status_data = [status.dict() for status in statuses]
            
            # Broadcast to all subscribers
            await _status_update_manager.broadcast_status_update(status_data)
            logger.debug(f"Broadcasted camera statuses to {len(_status_update_manager.status_subscribers)} subscribers")
        except Exception as e:
            logger.error(f"Error broadcasting camera statuses: {e}")