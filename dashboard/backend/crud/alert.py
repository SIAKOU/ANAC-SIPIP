"""
Alert CRUD Operations
=================

CRUD operations for alert management.
"""

from sqlalchemy.future import select
from sqlalchemy import and_, desc
from typing import Optional, List
from datetime import datetime

from ..database import Alert
from ..schemas.alert import AlertCreate, AlertUpdate

async def get_alert(db, alert_id: int) -> Optional[Alert]:
    """Get an alert by ID"""
    result = await db.execute(select(Alert).where(Alert.id == alert_id))
    return result.scalars().first()

async def get_alerts(db, skip: int = 0, limit: int = 100) -> List[Alert]:
    """Get all alerts with pagination, ordered by timestamp descending"""
    result = await db.execute(select(Alert).order_by(desc(Alert.timestamp)).offset(skip).limit(limit))
    return result.scalars().all()

async def get_unacknowledged_alerts(db) -> List[Alert]:
    """Get all unacknowledged alerts"""
    result = await db.execute(select(Alert).where(Alert.acknowledged == False))
    return result.scalars().all()

async def get_active_alerts(db) -> List[Alert]:
    """Get all active (not resolved) alerts"""
    result = await db.execute(select(Alert).where(Alert.resolved == False))
    return result.scalars().all()

async def create_alert(db, alert: AlertCreate) -> Alert:
    """Create a new alert"""
    db_alert = Alert(
        alert_type=alert.alert_type,
        level=alert.level,
        message=alert.message,
        camera_id=alert.camera_id
    )
    db.add(db_alert)
    await db.commit()
    await db.refresh(db_alert)
    return db_alert

async def update_alert(db, alert_id: int, alert_update: AlertUpdate) -> Optional[Alert]:
    """Update an alert"""
    db_alert = await get_alert(db, alert_id)
    if not db_alert:
        return None
    
    update_data = alert_update.dict(exclude_unset=True)
    for key, value in update_data.items():
        setattr(db_alert, key, value)
    
    if alert_update.resolved and alert_update.resolved_at is None:
        db_alert.resolved_at = datetime.utcnow()
    
    await db.commit()
    await db.refresh(db_alert)
    return db_alert

async def acknowledge_alert(db, alert_id: int, acknowledged_by: str) -> Optional[Alert]:
    """Acknowledge an alert"""
    return await update_alert(db, alert_id, AlertUpdate(
        acknowledged=True,
        acknowledged_by=acknowledged_by
    ))

async def resolve_alert(db, alert_id: int) -> Optional[Alert]:
    """Resolve an alert"""
    return await update_alert(db, alert_id, AlertUpdate(
        resolved=True,
        resolved_at=datetime.utcnow()
    ))

async def delete_alert(db, alert_id: int) -> bool:
    """Delete an alert"""
    db_alert = await get_alert(db, alert_id)
    if not db_alert:
        return False
    
    await db.delete(db_alert)
    await db.commit()
    return True