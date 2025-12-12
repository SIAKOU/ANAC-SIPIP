from fastapi import APIRouter
from .v1 import (
    auth,
    users,
    cameras,
    alerts,
    detections,
    parking,
    system,
    statistics,
    reports,
    recordings,
    chatbot,
    websocket
)

# Create main API router
api_router = APIRouter()

# Include all v1 routes
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
api_router.include_router(cameras.router, prefix="/cameras", tags=["cameras"])
api_router.include_router(alerts.router, prefix="/alerts", tags=["alerts"])
api_router.include_router(detections.router, prefix="/detections", tags=["detections"])
api_router.include_router(parking.router, prefix="/parking", tags=["parking"])
api_router.include_router(system.router, prefix="/system", tags=["system"])
api_router.include_router(statistics.router, prefix="/statistics", tags=["statistics"])
api_router.include_router(reports.router, prefix="/reports", tags=["reports"])
api_router.include_router(recordings.router, prefix="/recordings", tags=["recordings"])
api_router.include_router(chatbot.router, prefix="/chatbot", tags=["chatbot"])
api_router.include_router(websocket.router, prefix="/ws", tags=["websocket"])

# Export the main router
__all__ = ["api_router"]