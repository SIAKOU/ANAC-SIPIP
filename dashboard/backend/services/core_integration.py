"""
Core Integration Service
========================

Service that integrates the dashboard backend with the core video supervision system.
"""

import logging
import threading
from typing import List, Dict, Any, Optional
from datetime import datetime
import requests
import json
import cv2
import numpy as np
import io

logger = logging.getLogger(__name__)

class CoreIntegrationService:
    """Service for integrating with the core video supervision system"""
    
    def __init__(self, core_api_url: str = "http://localhost:5000"):
        self.core_api_url = core_api_url
        self.session = requests.Session()
        self.session.headers.update({"Content-Type": "application/json"})
        
    def get_camera_statuses(self) -> List[Dict[str, Any]]:
        """
        Get statuses for all cameras from the core system
        
        Returns:
            List of camera status dictionaries
        """
        try:
            # Try to get camera statuses from service bridge
            response = self.session.get(f"{self.core_api_url}/api/cameras/statuses", timeout=5)
            if response.status_code == 200:
                return response.json()
                
            # Fallback to getting cameras list
            response = self.session.get(f"{self.core_api_url}/api/cameras", timeout=5)
            if response.status_code == 200:
                cameras = response.json()
                statuses = []
                for camera in cameras:
                    status = {
                        "camera_id": camera.get("camera_id"),
                        "name": camera.get("name"),
                        "status": "unknown",
                        "last_seen": datetime.utcnow().isoformat(),
                        "fps": camera.get("fps", 0),
                        "resolution": f"{camera.get('width', 0)}x{camera.get('height', 0)}"
                    }
                    statuses.append(status)
                return statuses
                
        except Exception as e:
            logger.error(f"Error getting camera statuses from core system: {e}")
            return []
    
    def get_camera_status(self, camera_id: str) -> Optional[Dict[str, Any]]:
        """
        Get status for a specific camera
        
        Args:
            camera_id: ID of the camera
            
        Returns:
            Camera status dictionary or None if error
        """
        try:
            response = self.session.get(f"{self.core_api_url}/api/cameras/{camera_id}/status", timeout=5)
            if response.status_code == 200:
                return response.json()
        except Exception as e:
            logger.error(f"Error getting status for camera {camera_id}: {e}")
        
        return None
    
    def get_recent_detections(self, limit: int = 50) -> List[Dict[str, Any]]:
        """
        Get recent detections from the core system
        
        Args:
            limit: Maximum number of detections to return
            
        Returns:
            List of detection dictionaries
        """
        try:
            response = self.session.get(f"{self.core_api_url}/api/detections", 
                                      params={"limit": limit}, timeout=5)
            if response.status_code == 200:
                return response.json()
        except Exception as e:
            logger.error(f"Error getting detections from core system: {e}")
        
        return []
    
    def get_system_status(self) -> Dict[str, Any]:
        """
        Get overall system status from the core system
        
        Returns:
            System status dictionary
        """
        try:
            response = self.session.get(f"{self.core_api_url}/api/system/status", timeout=5)
            if response.status_code == 200:
                return response.json()
        except Exception as e:
            logger.error(f"Error getting system status from core system: {e}")
        
        return {
            "status": "unknown",
            "message": "Unable to connect to core system"
        }
    
    def start_camera(self, camera_id: str) -> bool:
        """
        Start a camera in the core system
        
        Args:
            camera_id: ID of the camera to start
            
        Returns:
            True if successful, False otherwise
        """
        try:
            response = self.session.post(f"{self.core_api_url}/api/cameras/{camera_id}/start", timeout=10)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"Error starting camera {camera_id}: {e}")
            return False
    
    def stop_camera(self, camera_id: str) -> bool:
        """
        Stop a camera in the core system
        
        Args:
            camera_id: ID of the camera to stop
            
        Returns:
            True if successful, False otherwise
        """
        try:
            response = self.session.post(f"{self.core_api_url}/api/cameras/{camera_id}/stop", timeout=10)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"Error stopping camera {camera_id}: {e}")
            return False
    
    def add_camera(self, camera_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Add a new camera to the core system
        
        Args:
            camera_data: Camera configuration data
            
        Returns:
            Created camera data or None if error
        """
        try:
            response = self.session.post(f"{self.core_api_url}/api/cameras", 
                                       json=camera_data, timeout=10)
            if response.status_code == 201:
                return response.json()
            else:
                logger.warning(f"Failed to add camera to core system. Status: {response.status_code}, Response: {response.text}")
        except Exception as e:
            logger.error(f"Error adding camera: {e}")
        
        return None
    
    def update_camera(self, camera_id: str, camera_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Update a camera in the core system
        
        Args:
            camera_id: ID of the camera to update
            camera_data: Updated camera configuration data
            
        Returns:
            Updated camera data or None if error
        """
        try:
            response = self.session.put(f"{self.core_api_url}/api/cameras/{camera_id}", 
                                      json=camera_data, timeout=10)
            if response.status_code == 200:
                return response.json()
            else:
                logger.warning(f"Failed to update camera {camera_id} in core system. Status: {response.status_code}, Response: {response.text}")
        except Exception as e:
            logger.error(f"Error updating camera {camera_id}: {e}")
        
        return None
    
    def delete_camera(self, camera_id: str) -> bool:
        """
        Delete a camera from the core system
        
        Args:
            camera_id: ID of the camera to delete
            
        Returns:
            True if successful, False otherwise
        """
        try:
            response = self.session.delete(f"{self.core_api_url}/api/cameras/{camera_id}", timeout=10)
            return response.status_code == 204
        except Exception as e:
            logger.error(f"Error deleting camera {camera_id}: {e}")
            return False
    
    def get_camera_frame(self, camera_id: str, format: str = "jpeg") -> Optional[bytes]:
        """
        Get the latest frame from a camera
        
        Args:
            camera_id: ID of the camera
            format: Format of the frame (jpeg, png)
            
        Returns:
            Frame data as bytes or None if error
        """
        try:
            response = self.session.get(f"{self.core_api_url}/api/streams/{camera_id}/frame", 
                                     params={"format": format}, timeout=5)
            if response.status_code == 200:
                return response.content
        except Exception as e:
            logger.error(f"Error getting frame for camera {camera_id}: {e}")
        
        return None

# Global instance
_core_integration_service = None
_core_integration_lock = threading.Lock()

def get_core_integration_service() -> CoreIntegrationService:
    """
    Get or create the global core integration service instance.
    
    Returns:
        CoreIntegrationService instance
    """
    global _core_integration_service
    
    if _core_integration_service is None:
        _core_integration_service = CoreIntegrationService()
    
    return _core_integration_service