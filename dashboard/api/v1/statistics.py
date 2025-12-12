from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import Dict, Any
from ...backend.database import get_db
from ...backend.services import (
    camera_service,
    detection_service,
    alert_service,
    parking_service,
    system_service
)

router = APIRouter(prefix="/statistics", tags=["statistics"])

@router.get("/overview")
def get_system_overview(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Get an overview of the entire system statistics"""
    return {
        "cameras": camera_service.get_camera_stats(db),
        "detections": detection_service.get_detection_stats(db),
        "alerts": alert_service.get_alert_stats(db),
        "parking": parking_service.get_parking_stats(db),
        "system": system_service.get_system_metrics(db)
    }

@router.get("/cameras")
def get_camera_statistics(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Get detailed camera statistics"""
    return camera_service.get_camera_stats(db)

@router.get("/detections")
def get_detection_statistics(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Get detailed detection statistics"""
    return detection_service.get_detection_stats(db)

@router.get("/alerts")
def get_alert_statistics(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Get detailed alert statistics"""
    return alert_service.get_alert_stats(db)

@router.get("/parking")
def get_parking_statistics(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Get detailed parking statistics"""
    return parking_service.get_parking_stats(db)