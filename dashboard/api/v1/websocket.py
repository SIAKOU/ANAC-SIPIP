from fastapi import APIRouter, WebSocket, Depends
from fastapi.websockets import WebSocketDisconnect
from typing import List, Dict
import json
import asyncio
import logging
from ...backend.database import get_db
from ...backend.services.camera_service import CameraService, set_status_update_manager

router = APIRouter(prefix="/ws", tags=["websocket"])
logger = logging.getLogger(__name__)

class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []
        self.camera_streams: Dict[int, List[WebSocket]] = {}  # camera_id -> connections
        self.status_subscribers: List[WebSocket] = []  # connections subscribed to status updates

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)
        # Remove from any camera streams
        for camera_id in list(self.camera_streams.keys()):
            if websocket in self.camera_streams[camera_id]:
                self.camera_streams[camera_id].remove(websocket)
        # Remove from status subscribers
        if websocket in self.status_subscribers:
            self.status_subscribers.remove(websocket)

    async def send_personal_message(self, message: str, websocket: WebSocket):
        try:
            await websocket.send_text(message)
        except Exception as e:
            logger.error(f"Error sending message to websocket: {e}")
            self.disconnect(websocket)

    async def broadcast(self, message: str):
        disconnected = []
        for connection in self.active_connections:
            try:
                await connection.send_text(message)
            except Exception as e:
                logger.error(f"Error broadcasting message: {e}")
                disconnected.append(connection)
        
        # Clean up disconnected connections
        for connection in disconnected:
            self.disconnect(connection)

    async def subscribe_to_camera(self, camera_id: int, websocket: WebSocket):
        if camera_id not in self.camera_streams:
            self.camera_streams[camera_id] = []
        self.camera_streams[camera_id].append(websocket)

    async def unsubscribe_from_camera(self, camera_id: int, websocket: WebSocket):
        if camera_id in self.camera_streams and websocket in self.camera_streams[camera_id]:
            self.camera_streams[camera_id].remove(websocket)

    async def subscribe_to_status_updates(self, websocket: WebSocket):
        self.status_subscribers.append(websocket)

    async def unsubscribe_from_status_updates(self, websocket: WebSocket):
        if websocket in self.status_subscribers:
            self.status_subscribers.remove(websocket)

    async def broadcast_status_update(self, status_data: dict):
        """Broadcast camera status updates to all subscribers"""
        message = json.dumps({
            "type": "camera_status_update",
            "data": status_data
        })
        
        disconnected = []
        for connection in self.status_subscribers:
            try:
                await connection.send_text(message)
            except Exception as e:
                logger.error(f"Error sending status update: {e}")
                disconnected.append(connection)
        
        # Clean up disconnected connections
        for connection in disconnected:
            self.disconnect(connection)

# Create manager instance and set it in camera service
manager = ConnectionManager()
set_status_update_manager(manager)

@router.websocket("/notifications")
async def notifications_websocket(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            # Process incoming messages if needed
            await manager.send_personal_message(f"Echo: {data}", websocket)
    except WebSocketDisconnect:
        manager.disconnect(websocket)

@router.websocket("/camera/{camera_id}")
async def camera_stream_websocket(websocket: WebSocket, camera_id: int):
    await manager.connect(websocket)
    await manager.subscribe_to_camera(camera_id, websocket)
    try:
        while True:
            data = await websocket.receive_text()
            # Process incoming messages if needed
            await manager.send_personal_message(f"Camera {camera_id}: {data}", websocket)
    except WebSocketDisconnect:
        manager.disconnect(websocket)
        await manager.unsubscribe_from_camera(camera_id, websocket)

@router.websocket("/camera-status")
async def camera_status_websocket(websocket: WebSocket, db=Depends(get_db)):
    """WebSocket endpoint for real-time camera status updates"""
    await manager.connect(websocket)
    await manager.subscribe_to_status_updates(websocket)
    
    # Send initial status
    try:
        camera_service = CameraService(db)
        statuses = await camera_service.get_all_camera_statuses()
        initial_data = {
            "type": "initial_camera_statuses",
            "data": [status.dict() for status in statuses]
        }
        await manager.send_personal_message(json.dumps(initial_data), websocket)
    except Exception as e:
        logger.error(f"Error sending initial camera statuses: {e}")
    
    try:
        while True:
            data = await websocket.receive_text()
            # Echo received messages
            await manager.send_personal_message(f"Status connection: {data}", websocket)
    except WebSocketDisconnect:
        manager.disconnect(websocket)
        await manager.unsubscribe_from_status_updates(websocket)