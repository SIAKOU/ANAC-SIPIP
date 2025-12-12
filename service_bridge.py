"""
service_bridge.py - Bridge between core system and dashboard
=========================================================

This module provides integration between the core video supervision system
and the dashboard backend, enabling real-time data sharing and control.
"""

import logging
import threading
import time
from typing import Dict, List, Optional, Callable, Any
from datetime import datetime

# Configure logging
logger = logging.getLogger(__name__)

class ServiceBridge:
    """
    Bridge service that connects the core system with the dashboard backend.
    """
    
    def __init__(self, config_dir: str = "./config"):
        self.config_dir = config_dir
        self.core_system = None
        self.alert_manager = None
        self.detection_engine = None
        self.parking_supervisor = None
        self.is_running = False
        
        # Callbacks for real-time updates
        self.camera_status_callbacks: List[Callable] = []
        self.detection_callbacks: List[Callable] = []
        self.alert_callbacks: List[Callable] = []
        
        logger.info("ServiceBridge initialized")
    
    def link_core_system(self, core_system):
        """Link to the core video supervision system"""
        self.core_system = core_system
        logger.info("Core system linked to service bridge")
        
        # Link individual components if available
        if hasattr(core_system, 'alert_manager'):
            self.link_core_alert_manager(core_system.alert_manager)
            
        if hasattr(core_system, 'detection_engine'):
            self.link_core_detection_engine(core_system.detection_engine)
            
        if hasattr(core_system, 'parking_supervisor'):
            self.link_core_parking_supervisor(core_system.parking_supervisor)
    
    def link_core_alert_manager(self, alert_manager):
        """Link to the core alert manager"""
        self.alert_manager = alert_manager
        logger.info("Alert manager linked to service bridge")
        
        # Register callback for alerts
        if hasattr(alert_manager, 'register_callback'):
            alert_manager.register_callback(self._on_alert)
    
    def link_core_detection_engine(self, detection_engine):
        """Link to the core detection engine"""
        self.detection_engine = detection_engine
        logger.info("Detection engine linked to service bridge")
        
        # Register callback for detections
        if hasattr(detection_engine, 'register_callback'):
            detection_engine.register_callback(self._on_detection)
    
    def link_core_parking_supervisor(self, parking_supervisor):
        """Link to the core parking supervisor"""
        self.parking_supervisor = parking_supervisor
        logger.info("Parking supervisor linked to service bridge")
    
    def _on_alert(self, alert_data: Dict[str, Any]):
        """Handle incoming alerts from core system"""
        logger.debug(f"Received alert: {alert_data}")
        # Notify all registered callbacks
        for callback in self.alert_callbacks:
            try:
                callback(alert_data)
            except Exception as e:
                logger.error(f"Error in alert callback: {e}")
    
    def _on_detection(self, detection_data: Dict[str, Any]):
        """Handle incoming detections from core system"""
        logger.debug(f"Received detection: {detection_data}")
        # Notify all registered callbacks
        for callback in self.detection_callbacks:
            try:
                callback(detection_data)
            except Exception as e:
                logger.error(f"Error in detection callback: {e}")
    
    def register_camera_status_callback(self, callback: Callable):
        """Register a callback for camera status updates"""
        self.camera_status_callbacks.append(callback)
    
    def register_detection_callback(self, callback: Callable):
        """Register a callback for detection updates"""
        self.detection_callbacks.append(callback)
    
    def register_alert_callback(self, callback: Callable):
        """Register a callback for alert updates"""
        self.alert_callbacks.append(callback)
    
    def get_camera_status(self, camera_id: str) -> Dict[str, Any]:
        """Get status for a specific camera"""
        if not self.core_system:
            return {"error": "Core system not linked"}
        
        # Get camera status from core system
        try:
            # This would interact with the core camera manager
            # For now, return mock data
            return {
                "camera_id": camera_id,
                "status": "connected",
                "last_seen": datetime.utcnow().isoformat(),
                "fps": 25.0,
                "resolution": "1920x1080"
            }
        except Exception as e:
            logger.error(f"Error getting camera status: {e}")
            return {"error": str(e)}
    
    def get_all_camera_statuses(self) -> List[Dict[str, Any]]:
        """Get status for all cameras"""
        if not self.core_system or not hasattr(self.core_system, 'config'):
            return []
        
        try:
            cameras = self.core_system.config.get_enabled_cameras()
            statuses = []
            
            for camera in cameras:
                status = {
                    "camera_id": camera.camera_id,
                    "name": camera.name,
                    "status": "connected",  # In a real implementation, check actual connection
                    "last_seen": datetime.utcnow().isoformat(),
                    "fps": camera.fps,
                    "resolution": f"{camera.width}x{camera.height}"
                }
                statuses.append(status)
            
            return statuses
        except Exception as e:
            logger.error(f"Error getting all camera statuses: {e}")
            return []
    
    def get_recent_detections(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Get recent detections from the core system"""
        if not self.detection_engine:
            return []
        
        try:
            # This would fetch detections from the core system
            # For now, return empty list as we don't have direct access
            return []
        except Exception as e:
            logger.error(f"Error getting recent detections: {e}")
            return []
    
    def get_system_status(self) -> Dict[str, Any]:
        """Get overall system status"""
        if not self.core_system:
            return {"error": "Core system not linked"}
        
        try:
            return self.core_system.get_status()
        except Exception as e:
            logger.error(f"Error getting system status: {e}")
            return {"error": str(e)}
    
    def start(self):
        """Start the service bridge"""
        self.is_running = True
        logger.info("Service bridge started")
    
    def stop(self):
        """Stop the service bridge"""
        self.is_running = False
        logger.info("Service bridge stopped")

# Global instance
_service_bridge_instance = None
_service_bridge_lock = threading.Lock()

def get_service_bridge(config_dir: str = "./config") -> ServiceBridge:
    """
    Get or create the global service bridge instance.
    
    Args:
        config_dir: Configuration directory path
        
    Returns:
        ServiceBridge instance
    """
    global _service_bridge_instance
    
    with _service_bridge_lock:
        if _service_bridge_instance is None:
            _service_bridge_instance = ServiceBridge(config_dir)
        
        return _service_bridge_instance