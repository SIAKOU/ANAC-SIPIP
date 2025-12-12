from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Dict, Any
from datetime import datetime, timedelta
from ...backend.database import get_db
from ...backend.services.camera_service import CameraService
from ...backend.services.detection_service import DetectionService
from ...backend.services.alert_service import AlertService
from ...backend.services.parking_service import ParkingService

router = APIRouter(prefix="/reports", tags=["reports"])

@router.get("/daily-summary")
async def get_daily_summary(
    date: str = None,
    db = Depends(get_db)
) -> Dict[str, Any]:
    """Generate a daily summary report"""
    if date is None:
        date = datetime.now().strftime("%Y-%m-%d")
    
    try:
        # Get data for the specified date
        cam_service = CameraService(db)
        det_service = DetectionService(db)
        alt_service = AlertService(db)
        park_service = ParkingService(db)
        
        # Get data synchronously (services methods are async)
        cameras = await cam_service.get_cameras()
        detections = await det_service.get_detections()
        alerts = await alt_service.get_alerts()
        parking_zones = await park_service.get_parking_zones()
        
        return {
            "date": date,
            "cameras": len(cameras),
            "detections": len(detections),
            "alerts": len(alerts),
            "parking": len(parking_zones),
            "generated_at": datetime.now()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating report: {str(e)}")

@router.get("/weekly-summary")
async def get_weekly_summary(
    week_start: str = None,
    db = Depends(get_db)
) -> Dict[str, Any]:
    """Generate a weekly summary report"""
    if week_start is None:
        # Default to the start of the current week
        today = datetime.now()
        week_start = (today - timedelta(days=today.weekday())).strftime("%Y-%m-%d")
    
    try:
        # Get data for the specified date
        cam_service = CameraService(db)
        det_service = DetectionService(db)
        alt_service = AlertService(db)
        park_service = ParkingService(db)
        
        # Get data synchronously
        cameras = await cam_service.get_cameras()
        detections = await det_service.get_detections()
        alerts = await alt_service.get_alerts()
        parking_zones = await park_service.get_parking_zones()
        
        return {
            "week_start": week_start,
            "period": "weekly",
            "cameras": len(cameras),
            "detections": len(detections),
            "alerts": len(alerts),
            "parking": len(parking_zones),
            "generated_at": datetime.now()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating report: {str(e)}")

@router.get("/monthly-summary")
async def get_monthly_summary(
    month: str = None,
    db = Depends(get_db)
) -> Dict[str, Any]:
    """Generate a monthly summary report"""
    if month is None:
        # Default to the current month
        month = datetime.now().strftime("%Y-%m")
    
    try:
        # Get data for the specified date
        cam_service = CameraService(db)
        det_service = DetectionService(db)
        alt_service = AlertService(db)
        park_service = ParkingService(db)
        
        # Get data synchronously
        cameras = await cam_service.get_cameras()
        detections = await det_service.get_detections()
        alerts = await alt_service.get_alerts()
        parking_zones = await park_service.get_parking_zones()
        
        return {
            "month": month,
            "period": "monthly",
            "cameras": len(cameras),
            "detections": len(detections),
            "alerts": len(alerts),
            "parking": len(parking_zones),
            "generated_at": datetime.now()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating report: {str(e)}")

@router.get("/custom-range")
async def get_custom_range_report(
    start_date: str,
    end_date: str,
    db = Depends(get_db)
) -> Dict[str, Any]:
    """Generate a report for a custom date range"""
    try:
        # Get data for the specified date
        cam_service = CameraService(db)
        det_service = DetectionService(db)
        alt_service = AlertService(db)
        park_service = ParkingService(db)
        
        # Get data synchronously
        cameras = await cam_service.get_cameras()
        detections = await det_service.get_detections()
        alerts = await alt_service.get_alerts()
        parking_zones = await park_service.get_parking_zones()
        
        return {
            "start_date": start_date,
            "end_date": end_date,
            "period": "custom",
            "cameras": len(cameras),
            "detections": len(detections),
            "alerts": len(alerts),
            "parking": len(parking_zones),
            "generated_at": datetime.now()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating report: {str(e)}")