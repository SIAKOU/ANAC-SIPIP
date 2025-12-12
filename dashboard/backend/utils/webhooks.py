import requests
import json
from typing import Dict, Any, Optional
from .logger import api_logger

class WebhookNotifier:
    """Handle outgoing webhook notifications"""
    
    def __init__(self, timeout: int = 30):
        self.timeout = timeout
    
    def send_alert_notification(self, webhook_url: str, alert_data: Dict[str, Any]) -> bool:
        """Send alert notification via webhook"""
        try:
            payload = {
                "event": "alert_triggered",
                "timestamp": alert_data.get("timestamp"),
                "alert": alert_data
            }
            
            response = requests.post(
                webhook_url, 
                json=payload, 
                timeout=self.timeout,
                headers={"Content-Type": "application/json"}
            )
            
            if response.status_code == 200:
                api_logger.info(f"Alert notification sent successfully to {webhook_url}")
                return True
            else:
                api_logger.warning(f"Failed to send alert notification. Status: {response.status_code}")
                return False
                
        except Exception as e:
            api_logger.error(f"Error sending alert notification: {str(e)}")
            return False
    
    def send_system_event(self, webhook_url: str, event_data: Dict[str, Any]) -> bool:
        """Send system event notification via webhook"""
        try:
            payload = {
                "event": "system_event",
                "timestamp": event_data.get("timestamp"),
                "data": event_data
            }
            
            response = requests.post(
                webhook_url, 
                json=payload, 
                timeout=self.timeout,
                headers={"Content-Type": "application/json"}
            )
            
            if response.status_code == 200:
                api_logger.info(f"System event notification sent successfully to {webhook_url}")
                return True
            else:
                api_logger.warning(f"Failed to send system event notification. Status: {response.status_code}")
                return False
                
        except Exception as e:
            api_logger.error(f"Error sending system event notification: {str(e)}")
            return False

# Global webhook notifier instance
webhook_notifier = WebhookNotifier()