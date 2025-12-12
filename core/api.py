"""
core/api.py - Simple API server for the core video supervision system
===============================================================

This module provides a lightweight API server for the core system
to enable communication with the dashboard backend.
"""

import logging
import threading
import time
from typing import Dict, List, Optional, Any
from datetime import datetime
import json
import io
import base64
from flask import Flask, jsonify, request, Response
from flask_cors import CORS
import cv2
import numpy as np

# Configure logging
logger = logging.getLogger(__name__)

class CoreAPIServer:
    """
    Simple API server for the core video supervision system.
    """
    
    def __init__(self, host: str = "0.0.0.0", port: int = 5000):
        self.host = host
        self.port = port
        self.app = Flask(__name__)
        self.setup_routes()
        CORS(self.app)  # Enable CORS for all routes
        
        self.core_system = None
        self.is_running = False
        self.server_thread = None
        
    def setup_routes(self):
        """Setup API routes"""
        self.app.add_url_rule('/api/system/status', 'system_status', self.get_system_status, methods=['GET'])
        self.app.add_url_rule('/api/cameras', 'list_cameras', self.list_cameras, methods=['GET'])
        self.app.add_url_rule('/api/cameras', 'add_camera', self.add_camera, methods=['POST'])
        self.app.add_url_rule('/api/cameras/<camera_id>', 'get_camera', self.get_camera, methods=['GET'])
        self.app.add_url_rule('/api/cameras/<camera_id>', 'update_camera', self.update_camera, methods=['PUT'])
        self.app.add_url_rule('/api/cameras/<camera_id>', 'delete_camera', self.delete_camera, methods=['DELETE'])
        self.app.add_url_rule('/api/cameras/<camera_id>/status', 'camera_status', self.get_camera_status, methods=['GET'])
        self.app.add_url_rule('/api/cameras/statuses', 'all_camera_statuses', self.get_all_camera_statuses, methods=['GET'])
        self.app.add_url_rule('/api/cameras/<camera_id>/start', 'start_camera', self.start_camera, methods=['POST'])
        self.app.add_url_rule('/api/cameras/<camera_id>/stop', 'stop_camera', self.stop_camera, methods=['POST'])
        self.app.add_url_rule('/api/detections', 'list_detections', self.list_detections, methods=['GET'])
        self.app.add_url_rule('/api/streams/<camera_id>/frame', 'camera_frame', self.get_camera_frame, methods=['GET'])
        
    def link_core_system(self, core_system):
        """Link to the core video supervision system"""
        self.core_system = core_system
        logger.info("Core system linked to API server")
    
    def get_system_status(self):
        """Get overall system status"""
        if not self.core_system:
            return jsonify({"error": "Core system not linked"}), 500
        
        try:
            status = self.core_system.get_status()
            return jsonify(status)
        except Exception as e:
            logger.error(f"Error getting system status: {e}")
            return jsonify({"error": str(e)}), 500
    
    def list_cameras(self):
        """List all cameras"""
        if not self.core_system or not hasattr(self.core_system, 'config'):
            return jsonify([]), 200
        
        try:
            cameras = self.core_system.config.get_enabled_cameras()
            camera_list = []
            
            for camera in cameras:
                camera_data = {
                    "camera_id": camera.camera_id,
                    "name": camera.name,
                    "url": camera.url,
                    "location": getattr(camera, 'location', ''),
                    "enabled": getattr(camera, 'enabled', True),
                    "fps": getattr(camera, 'fps', 30.0),
                    "width": getattr(camera, 'width', 1920),
                    "height": getattr(camera, 'height', 1080)
                }
                camera_list.append(camera_data)
            
            return jsonify(camera_list)
        except Exception as e:
            logger.error(f"Error listing cameras: {e}")
            return jsonify({"error": str(e)}), 500
    
    def get_camera(self, camera_id):
        """Get a specific camera"""
        if not self.core_system or not hasattr(self.core_system, 'config'):
            return jsonify({"error": "Core system not linked"}), 404
        
        try:
            # Find camera by ID
            cameras = self.core_system.config.get_enabled_cameras()
            for camera in cameras:
                if camera.camera_id == camera_id:
                    camera_data = {
                        "camera_id": camera.camera_id,
                        "name": camera.name,
                        "url": camera.url,
                        "location": getattr(camera, 'location', ''),
                        "enabled": getattr(camera, 'enabled', True),
                        "fps": getattr(camera, 'fps', 30.0),
                        "width": getattr(camera, 'width', 1920),
                        "height": getattr(camera, 'height', 1080)
                    }
                    return jsonify(camera_data)
            
            return jsonify({"error": f"Camera {camera_id} not found"}), 404
        except Exception as e:
            logger.error(f"Error getting camera {camera_id}: {e}")
            return jsonify({"error": str(e)}), 500
    
    def add_camera(self):
        """Add a new camera"""
        if not self.core_system:
            return jsonify({"error": "Core system not linked"}), 500
        
        try:
            camera_data = request.get_json()
            
            # In a real implementation, this would add the camera to the core system
            # For now, we just acknowledge the request
            logger.info(f"Adding camera: {camera_data}")
            
            return jsonify({"message": "Camera added successfully", "camera": camera_data}), 201
        except Exception as e:
            logger.error(f"Error adding camera: {e}")
            return jsonify({"error": str(e)}), 500
    
    def update_camera(self, camera_id):
        """Update a camera"""
        if not self.core_system:
            return jsonify({"error": "Core system not linked"}), 500
        
        try:
            camera_data = request.get_json()
            
            # In a real implementation, this would update the camera in the core system
            # For now, we just acknowledge the request
            logger.info(f"Updating camera {camera_id}: {camera_data}")
            
            return jsonify({"message": f"Camera {camera_id} updated successfully", "camera": camera_data})
        except Exception as e:
            logger.error(f"Error updating camera {camera_id}: {e}")
            return jsonify({"error": str(e)}), 500
    
    def delete_camera(self, camera_id):
        """Delete a camera"""
        if not self.core_system:
            return jsonify({"error": "Core system not linked"}), 500
        
        try:
            # In a real implementation, this would delete the camera from the core system
            # For now, we just acknowledge the request
            logger.info(f"Deleting camera: {camera_id}")
            
            return '', 204
        except Exception as e:
            logger.error(f"Error deleting camera {camera_id}: {e}")
            return jsonify({"error": str(e)}), 500
    
    def get_camera_status(self, camera_id):
        """Get status for a specific camera"""
        if not self.core_system:
            return jsonify({"error": "Core system not linked"}), 500
        
        try:
            # In a real implementation, this would get the actual camera status
            # For now, we return mock data
            status = {
                "camera_id": camera_id,
                "status": "connected",
                "last_seen": datetime.utcnow().isoformat(),
                "fps": 25.0,
                "resolution": "1920x1080"
            }
            
            return jsonify(status)
        except Exception as e:
            logger.error(f"Error getting status for camera {camera_id}: {e}")
            return jsonify({"error": str(e)}), 500
    
    def get_all_camera_statuses(self):
        """Get statuses for all cameras"""
        if not self.core_system or not hasattr(self.core_system, 'config'):
            return jsonify([]), 200
        
        try:
            cameras = self.core_system.config.get_enabled_cameras()
            statuses = []
            
            for camera in cameras:
                status = {
                    "camera_id": camera.camera_id,
                    "name": camera.name,
                    "status": "connected",
                    "last_seen": datetime.utcnow().isoformat(),
                    "fps": getattr(camera, 'fps', 30.0),
                    "resolution": f"{getattr(camera, 'width', 1920)}x{getattr(camera, 'height', 1080)}"
                }
                statuses.append(status)
            
            return jsonify(statuses)
        except Exception as e:
            logger.error(f"Error getting camera statuses: {e}")
            return jsonify({"error": str(e)}), 500
    
    def start_camera(self, camera_id):
        """Start a camera"""
        if not self.core_system:
            return jsonify({"error": "Core system not linked"}), 500
        
        try:
            # In a real implementation, this would start the camera in the core system
            # For now, we just acknowledge the request
            logger.info(f"Starting camera: {camera_id}")
            
            return jsonify({"message": f"Camera {camera_id} started successfully"})
        except Exception as e:
            logger.error(f"Error starting camera {camera_id}: {e}")
            return jsonify({"error": str(e)}), 500
    
    def stop_camera(self, camera_id):
        """Stop a camera"""
        if not self.core_system:
            return jsonify({"error": "Core system not linked"}), 500
        
        try:
            # In a real implementation, this would stop the camera in the core system
            # For now, we just acknowledge the request
            logger.info(f"Stopping camera: {camera_id}")
            
            return jsonify({"message": f"Camera {camera_id} stopped successfully"})
        except Exception as e:
            logger.error(f"Error stopping camera {camera_id}: {e}")
            return jsonify({"error": str(e)}), 500
    
    def list_detections(self):
        """List recent detections"""
        if not self.core_system:
            return jsonify([]), 200
        
        try:
            # In a real implementation, this would get detections from the core system
            # For now, we return an empty list
            return jsonify([])
        except Exception as e:
            logger.error(f"Error listing detections: {e}")
            return jsonify({"error": str(e)}), 500
    
    def get_camera_frame(self, camera_id):
        """Get the latest frame from a camera"""
        if not self.core_system:
            # Return a placeholder image if no core system
            placeholder_jpeg = (
                b'\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x01\x00H\x00H\x00\x00\xff'
                b'\xdb\x00C\x00\x08\x06\x06\x07\x06\x05\x08\x07\x07\x07\t\t\x08\n'
                b'\x0c\x14\r\x0c\x0b\x0b\x0c\x19\x12\x13\x0f\x14\x1d\x1a\x1f\x1e'
                b'\x1d\x1a\x1c\x1c $.\' ",#\x1c\x1c(7),01444\x1f\'9=82<.342'
                b'\xff\xc0\x00\x11\x08\x00\x01\x00\x01\x01\x01\x11\x00\x02\x11\x01'
                b'\x03\x11\x01\xff\xc4\x00\x1f\x00\x00\x01\x05\x01\x01\x01\x01\x01'
                b'\x01\x00\x00\x00\x00\x00\x00\x00\x00\x01\x02\x03\x04\x05\x06\x07'
                b'\x08\x09\x0a\x0b\xff\xc4\x00\xb5\x10\x00\x02\x01\x03\x03\x02\x04'
                b'\x03\x05\x05\x04\x04\x00\x00\x01}\x01\x02\x03\x00\x04\x11\x05'
                b'\x12!1A\x06\x13Qa\x07"q\x142\x81\x91\xa1\x08#B\xb1\xc1\x15R'
                b'\xd1\xf0$3br\x82\t\n\x16\x17\x18\x19\x1a%&\'()*456789:CDEFGHIJSTUVWXYZ'
                b'cdefghijstuvwxyz\x83\x84\x85\x86\x87\x88\x89\x8a\x92\x93\x94\x95'
                b'\x96\x97\x98\x99\x9a\xa2\xa3\xa4\xa5\xa6\xa7\xa8\xa9\xaa\xb2\xb3'
                b'\xb4\xb5\xb6\xb7\xb8\xb9\xba\xc2\xc3\xc4\xc5\xc6\xc7\xc8\xc9\xca'
                b'\xd2\xd3\xd4\xd5\xd6\xd7\xd8\xd9\xda\xe1\xe2\xe3\xe4\xe5\xe6\xe7'
                b'\xe8\xe9\xea\xf1\xf2\xf3\xf4\xf5\xf6\xf7\xf8\xf9\xfa\xff\xda\x00'
                b'\x0c\x03\x01\x00\x02\x11\x03\x11\x00?\x00\x9f\xc0\xfe\x1c\xd3u\x1b'
                b'\x09\xa6\xbd\x89\xa4u\x97`\xc3\xb0\xc0\xc0>\x9e\xf5\xd9\xff\x00'
                b'\xc2\t\xa0\xff\x00\xcf\x94\x9f\xf7\xf9\xff\x00\xc6\xb3~\x1d\xff'
                b'\x00\xc8\x1e_\xfa\xf9o\xfd\x05k\xb0\xa9\x94\xa4\xa4\xd2f\xd0\x8c'
                b'Sh\xff\xd9'
            )
            return Response(placeholder_jpeg, mimetype='image/jpeg')
        
        try:
            # In a real implementation, this would get the actual frame from the camera
            # For now, we return a placeholder image
            format_param = request.args.get('format', 'jpeg').lower()
            
            if format_param == 'png':
                # Return a small black PNG image as placeholder
                placeholder_png = (
                    b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00'
                    b'\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx'
                    b'\x9cc\xf8\xff\xff?\x00\x05\xfe\x02\xfe\xdc\xccY\xe7\x00\x00\x00'
                    b'\x00IEND\xaeB`\x82'
                )
                return Response(placeholder_png, mimetype='image/png')
            else:
                # Return a small black JPEG image as placeholder
                placeholder_jpeg = (
                    b'\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x01\x00H\x00H\x00\x00\xff'
                    b'\xdb\x00C\x00\x08\x06\x06\x07\x06\x05\x08\x07\x07\x07\t\t\x08\n'
                    b'\x0c\x14\r\x0c\x0b\x0b\x0c\x19\x12\x13\x0f\x14\x1d\x1a\x1f\x1e'
                    b'\x1d\x1a\x1c\x1c $.\' ",#\x1c\x1c(7),01444\x1f\'9=82<.342'
                    b'\xff\xc0\x00\x11\x08\x00\x01\x00\x01\x01\x01\x11\x00\x02\x11\x01'
                    b'\x03\x11\x01\xff\xc4\x00\x1f\x00\x00\x01\x05\x01\x01\x01\x01\x01'
                    b'\x01\x00\x00\x00\x00\x00\x00\x00\x00\x01\x02\x03\x04\x05\x06\x07'
                    b'\x08\x09\x0a\x0b\xff\xc4\x00\xb5\x10\x00\x02\x01\x03\x03\x02\x04'
                    b'\x03\x05\x05\x04\x04\x00\x00\x01}\x01\x02\x03\x00\x04\x11\x05'
                    b'\x12!1A\x06\x13Qa\x07"q\x142\x81\x91\xa1\x08#B\xb1\xc1\x15R'
                    b'\xd1\xf0$3br\x82\t\n\x16\x17\x18\x19\x1a%&\'()*456789:CDEFGHIJSTUVWXYZ'
                    b'cdefghijstuvwxyz\x83\x84\x85\x86\x87\x88\x89\x8a\x92\x93\x94\x95'
                    b'\x96\x97\x98\x99\x9a\xa2\xa3\xa4\xa5\xa6\xa7\xa8\xa9\xaa\xb2\xb3'
                    b'\xb4\xb5\xb6\xb7\xb8\xb9\xba\xc2\xc3\xc4\xc5\xc6\xc7\xc8\xc9\xca'
                    b'\xd2\xd3\xd4\xd5\xd6\xd7\xd8\xd9\xda\xe1\xe2\xe3\xe4\xe5\xe6\xe7'
                    b'\xe8\xe9\xea\xf1\xf2\xf3\xf4\xf5\xf6\xf7\xf8\xf9\xfa\xff\xda\x00'
                    b'\x0c\x03\x01\x00\x02\x11\x03\x11\x00?\x00\x9f\xc0\xfe\x1c\xd3u\x1b'
                    b'\x09\xa6\xbd\x89\xa4u\x97`\xc3\xb0\xc0\xc0>\x9e\xf5\xd9\xff\x00'
                    b'\xc2\t\xa0\xff\x00\xcf\x94\x9f\xf7\xf9\xff\x00\xc6\xb3~\x1d\xff'
                    b'\x00\xc8\x1e_\xfa\xf9o\xfd\x05k\xb0\xa9\x94\xa4\xa4\xd2f\xd0\x8c'
                    b'Sh\xff\xd9'
                )
                return Response(placeholder_jpeg, mimetype='image/jpeg')
        except Exception as e:
            logger.error(f"Error getting frame for camera {camera_id}: {e}")
            # Return placeholder on error
            placeholder_jpeg = (
                b'\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x01\x00H\x00H\x00\x00\xff'
                b'\xdb\x00C\x00\x08\x06\x06\x07\x06\x05\x08\x07\x07\x07\t\t\x08\n'
                b'\x0c\x14\r\x0c\x0b\x0b\x0c\x19\x12\x13\x0f\x14\x1d\x1a\x1f\x1e'
                b'\x1d\x1a\x1c\x1c $.\' ",#\x1c\x1c(7),01444\x1f\'9=82<.342'
                b'\xff\xc0\x00\x11\x08\x00\x01\x00\x01\x01\x01\x11\x00\x02\x11\x01'
                b'\x03\x11\x01\xff\xc4\x00\x1f\x00\x00\x01\x05\x01\x01\x01\x01\x01'
                b'\x01\x00\x00\x00\x00\x00\x00\x00\x00\x01\x02\x03\x04\x05\x06\x07'
                b'\x08\x09\x0a\x0b\xff\xc4\x00\xb5\x10\x00\x02\x01\x03\x03\x02\x04'
                b'\x03\x05\x05\x04\x04\x00\x00\x01}\x01\x02\x03\x00\x04\x11\x05'
                b'\x12!1A\x06\x13Qa\x07"q\x142\x81\x91\xa1\x08#B\xb1\xc1\x15R'
                b'\xd1\xf0$3br\x82\t\n\x16\x17\x18\x19\x1a%&\'()*456789:CDEFGHIJSTUVWXYZ'
                b'cdefghijstuvwxyz\x83\x84\x85\x86\x87\x88\x89\x8a\x92\x93\x94\x95'
                b'\x96\x97\x98\x99\x9a\xa2\xa3\xa4\xa5\xa6\xa7\xa8\xa9\xaa\xb2\xb3'
                b'\xb4\xb5\xb6\xb7\xb8\xb9\xba\xc2\xc3\xc4\xc5\xc6\xc7\xc8\xc9\xca'
                b'\xd2\xd3\xd4\xd5\xd6\xd7\xd8\xd9\xda\xe1\xe2\xe3\xe4\xe5\xe6\xe7'
                b'\xe8\xe9\xea\xf1\xf2\xf3\xf4\xf5\xf6\xf7\xf8\xf9\xfa\xff\xda\x00'
                b'\x0c\x03\x01\x00\x02\x11\x03\x11\x00?\x00\x9f\xc0\xfe\x1c\xd3u\x1b'
                b'\x09\xa6\xbd\x89\xa4u\x97`\xc3\xb0\xc0\xc0>\x9e\xf5\xd9\xff\x00'
                b'\xc2\t\xa0\xff\x00\xcf\x94\x9f\xf7\xf9\xff\x00\xc6\xb3~\x1d\xff'
                b'\x00\xc8\x1e_\xfa\xf9o\xfd\x05k\xb0\xa9\x94\xa4\xa4\xd2f\xd0\x8c'
                b'Sh\xff\xd9'
            )
            return Response(placeholder_jpeg, mimetype='image/jpeg')
    
    def start(self):
        """Start the API server"""
        if self.is_running:
            logger.warning("API server is already running")
            return
        
        self.is_running = True
        
        def run_server():
            self.app.run(host=self.host, port=self.port, debug=False, use_reloader=False)
        
        self.server_thread = threading.Thread(target=run_server, daemon=True)
        self.server_thread.start()
        logger.info(f"Core API server started on {self.host}:{self.port}")
    
    def stop(self):
        """Stop the API server"""
        self.is_running = False
        logger.info("Core API server stopped")

# Global instance
_core_api_server = None
_core_api_lock = threading.Lock()

def get_core_api_server(host: str = "0.0.0.0", port: int = 5000) -> CoreAPIServer:
    """
    Get or create the global core API server instance.
    
    Args:
        host: Host to bind the server to
        port: Port to bind the server to
        
    Returns:
        CoreAPIServer instance
    """
    global _core_api_server
    
    with _core_api_lock:
        if _core_api_server is None:
            _core_api_server = CoreAPIServer(host, port)
        
        return _core_api_server