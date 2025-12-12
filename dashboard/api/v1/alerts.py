"""
Alert API Routes
============

API routes for alert management and operations.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from typing import List
import logging

# Fix the import paths - services and schemas are in backend, not api
from ...backend.services.alert_service import AlertService
from ...backend.schemas.alert import AlertCreate, AlertUpdate, Alert, AlertAcknowledge, AlertFilter
from ...backend.database import get_db

router = APIRouter(prefix="/alerts", tags=["Alerts"])
logger = logging.getLogger(__name__)

@router.get("/", response_model=List[Alert])
async def get_alerts(skip: int = 0, limit: int = 100, db = Depends(get_db)):
    """Get all alerts"""
    alert_service = AlertService(db)
    return await alert_service.get_alerts(skip, limit)

@router.get("/statistics")
async def get_alert_statistics(db = Depends(get_db)):
    """Get alert statistics"""
    alert_service = AlertService(db)
    return await alert_service.get_alert_statistics()

@router.get("/{alert_id}", response_model=Alert)
async def get_alert(alert_id: int, db = Depends(get_db)):
    """Get a specific alert by ID"""
    alert_service = AlertService(db)
    alert = await alert_service.get_alert(alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    return alert

@router.post("/", response_model=Alert, status_code=status.HTTP_201_CREATED)
async def create_alert(alert: AlertCreate, db = Depends(get_db)):
    """Create a new alert"""
    alert_service = AlertService(db)
    return await alert_service.create_alert(alert)

@router.put("/{alert_id}", response_model=Alert)
async def update_alert(alert_id: int, alert_update: AlertUpdate, db = Depends(get_db)):
    """Update an alert"""
    alert_service = AlertService(db)
    alert = await alert_service.update_alert(alert_id, alert_update)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    return alert

@router.delete("/{alert_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_alert(alert_id: int, db = Depends(get_db)):
    """Delete an alert"""
    alert_service = AlertService(db)
    success = await alert_service.delete_alert(alert_id)
    if not success:
        raise HTTPException(status_code=404, detail="Alert not found")
    return

@router.post("/{alert_id}/acknowledge", response_model=Alert)
async def acknowledge_alert(alert_id: int, ack_data: AlertAcknowledge, db = Depends(get_db)):
    """Acknowledge an alert"""
    alert_service = AlertService(db)
    alert = await alert_service.acknowledge_alert(alert_id, ack_data.acknowledged_by)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    return alert

@router.post("/{alert_id}/resolve", response_model=Alert)
async def resolve_alert(alert_id: int, db = Depends(get_db)):
    """Resolve an alert"""
    alert_service = AlertService(db)
    alert = await alert_service.resolve_alert(alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    return alert

@router.get("/unacknowledged", response_model=List[Alert])
async def get_unacknowledged_alerts(db = Depends(get_db)):
    """Get all unacknowledged alerts"""
    alert_service = AlertService(db)
    return await alert_service.get_unacknowledged_alerts()

@router.get("/active", response_model=List[Alert])
async def get_active_alerts(db = Depends(get_db)):
    """Get all active (not resolved) alerts"""
    alert_service = AlertService(db)
    return await alert_service.get_active_alerts()

@router.post("/filter", response_model=List[Alert])
async def filter_alerts(filter: AlertFilter, skip: int = 0, limit: int = 100, db = Depends(get_db)):
    """Filter alerts based on criteria"""
    alert_service = AlertService(db)
    return await alert_service.get_alerts_by_filter(filter, skip, limit)