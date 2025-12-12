"""
Alert Service
===========

Business logic for alert management and operations.
"""

from typing import List, Optional
from datetime import datetime
import logging

from ..crud import alert as alert_crud
from ..schemas.alert import AlertCreate, AlertUpdate, AlertFilter
from ..database import get_db

logger = logging.getLogger(__name__)

class AlertService:
    """Service layer for alert operations"""
    
    def __init__(self, db_session):
        self.db = db_session
    
    async def get_alert(self, alert_id: int):
        """Get an alert by ID"""
        return await alert_crud.get_alert(self.db, alert_id)
    
    async def get_alerts(self, skip: int = 0, limit: int = 100):
        """Get all alerts"""
        return await alert_crud.get_alerts(self.db, skip, limit)
    
    async def get_unacknowledged_alerts(self):
        """Get all unacknowledged alerts"""
        return await alert_crud.get_unacknowledged_alerts(self.db)
    
    async def get_active_alerts(self):
        """Get all active (not resolved) alerts"""
        return await alert_crud.get_active_alerts(self.db)
    
    async def get_alerts_by_filter(self, filter: AlertFilter, skip: int = 0, limit: int = 100):
        """Get alerts based on filter criteria"""
        # This would implement filtering logic
        # For now, we'll return all alerts
        return await alert_crud.get_alerts(self.db, skip, limit)
    
    async def create_alert(self, alert_create: AlertCreate):
        """Create a new alert"""
        alert = await alert_crud.create_alert(self.db, alert_create)
        logger.info(f"Created alert: {alert.alert_type} - {alert.message}")
        return alert
    
    async def update_alert(self, alert_id: int, alert_update: AlertUpdate):
        """Update an alert"""
        alert = await alert_crud.update_alert(self.db, alert_id, alert_update)
        if alert:
            logger.info(f"Updated alert ID: {alert_id}")
        return alert
    
    async def acknowledge_alert(self, alert_id: int, acknowledged_by: str):
        """Acknowledge an alert"""
        alert = await alert_crud.acknowledge_alert(self.db, alert_id, acknowledged_by)
        if alert:
            logger.info(f"Acknowledged alert ID: {alert_id} by {acknowledged_by}")
        return alert
    
    async def resolve_alert(self, alert_id: int):
        """Resolve an alert"""
        alert = await alert_crud.resolve_alert(self.db, alert_id)
        if alert:
            logger.info(f"Resolved alert ID: {alert_id}")
        return alert
    
    async def delete_alert(self, alert_id: int):
        """Delete an alert"""
        result = await alert_crud.delete_alert(self.db, alert_id)
        if result:
            logger.info(f"Deleted alert ID: {alert_id}")
        return result
    
    async def get_alert_statistics(self):
        """Get alert statistics"""
        total_alerts = len(await alert_crud.get_alerts(self.db))
        unacknowledged_alerts = len(await alert_crud.get_unacknowledged_alerts(self.db))
        active_alerts = len(await alert_crud.get_active_alerts(self.db))
        
        # Get alerts by type
        alerts = await alert_crud.get_alerts(self.db)
        alert_types = {}
        alert_levels = {}
        
        for alert in alerts:
            # Count by type
            if alert.alert_type in alert_types:
                alert_types[alert.alert_type] += 1
            else:
                alert_types[alert.alert_type] = 1
                
            # Count by level
            if alert.level in alert_levels:
                alert_levels[alert.level] += 1
            else:
                alert_levels[alert.level] = 1
        
        return {
            "total_alerts": total_alerts,
            "unacknowledged_alerts": unacknowledged_alerts,
            "active_alerts": active_alerts,
            "alerts_by_type": alert_types,
            "alerts_by_level": alert_levels
        }