"""
Stream API Routes
=================

API routes for serving camera streams to the frontend.
"""

from fastapi import APIRouter, Depends, HTTPException, status, Response
from fastapi.responses import StreamingResponse
import logging
from typing import Optional
import io
import base64

# Fix the import paths - services and schemas are in backend, not api
from ...backend.database import get_db

# Import core integration service to get actual camera frames
from ...backend.services.core_integration import get_core_integration_service

# Global core service instance
_core_service = get_core_integration_service()

router = APIRouter(prefix="/streams", tags=["Streams"])
logger = logging.getLogger(__name__)

@router.get("/{camera_id}/frame")
async def get_camera_frame(camera_id: str, format: str = "jpeg"):
    """
    Get the latest frame from a camera
    
    Args:
        camera_id: ID of the camera
        format: Format of the frame (jpeg, png)
        
    Returns:
        Image frame in the requested format
    """
    try:
        # Try to get frame from core system
        frame_data = _core_service.get_camera_frame(camera_id, format)
        
        if frame_data:
            # Return actual frame from core system
            content_type = "image/png" if format.lower() == "png" else "image/jpeg"
            return Response(content=frame_data, media_type=content_type)
        else:
            # Fallback to placeholder if no frame available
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
            
            if format.lower() == "png":
                # Return a small black PNG image as placeholder
                placeholder_png = (
                    b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00'
                    b'\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx'
                    b'\x9cc\xf8\xff\xff?\x00\x05\xfe\x02\xfe\xdc\xccY\xe7\x00\x00\x00'
                    b'\x00IEND\xaeB`\x82'
                )
                return Response(content=placeholder_png, media_type="image/png")
            
            return Response(content=placeholder_jpeg, media_type="image/jpeg")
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
        
        if format.lower() == "png":
            placeholder_png = (
                b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00'
                b'\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx'
                b'\x9cc\xf8\xff\xff?\x00\x05\xfe\x02\xfe\xdc\xccY\xe7\x00\x00\x00'
                b'\x00IEND\xaeB`\x82'
            )
            return Response(content=placeholder_png, media_type="image/png")
        
        return Response(content=placeholder_jpeg, media_type="image/jpeg")

@router.get("/{camera_id}/stream")
async def stream_camera(camera_id: str):
    """
    Stream camera feed (WebSocket upgrade would be better for real-time streaming)
    
    Args:
        camera_id: ID of the camera
        
    Returns:
        Streaming response with camera feed
    """
    # In a real implementation, this would stream the actual camera feed
    # For now, we return a simple response indicating the endpoint exists
    return {"message": f"Streaming camera {camera_id}. In a real implementation, this would stream the actual feed."}

@router.post("/{camera_id}/control")
async def control_camera(camera_id: str, action: str, db = Depends(get_db)):
    """
    Control camera functions (PTZ, etc.)
    
    Args:
        camera_id: ID of the camera
        action: Action to perform (move, zoom, etc.)
        
    Returns:
        Success response
    """
    # In a real implementation, this would send control commands to the camera
    logger.info(f"Control command '{action}' sent to camera {camera_id}")
    return {"message": f"Command '{action}' sent to camera {camera_id}"}