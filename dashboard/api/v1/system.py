"""
System API Routes
=============

API routes for system management and operations.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from typing import Dict, Any
import logging

# Fix the import path - services are in backend, not api
from ...backend.services.system_service import SystemService

router = APIRouter(prefix="/system", tags=["System"])
logger = logging.getLogger(__name__)

@router.get("/status")
async def get_system_status():
    """Get overall system status"""
    system_service = SystemService()
    return await system_service.get_system_status()

@router.get("/metrics")
async def get_system_metrics():
    """Get system performance metrics"""
    system_service = SystemService()
    return await system_service.get_system_metrics()

@router.get("/health")
async def get_system_health():
    """Get system health check"""
    system_service = SystemService()
    return await system_service.get_system_health()

@router.get("/logs")
async def get_system_logs(limit: int = 100):
    """Get recent system logs"""
    system_service = SystemService()
    return await system_service.get_system_logs(limit)

@router.post("/restart/{service_name}")
async def restart_system_service(service_name: str):
    """Restart a system service"""
    system_service = SystemService()
    return await system_service.restart_system_service(service_name)

@router.get("/info")
async def get_system_info():
    """Get system information"""
    return {
        "name": "Video Supervision System",
        "version": "2.0.0",
        "description": "AI-powered video supervision and parking management system",
        "modules": [
            "Camera Management",
            "AI Detection",
            "Alert System",
            "Parking Management",
            "Dashboard",
            "Chatbot Assistant"
        ]
    }

@router.get("/config")
async def get_system_config():
    """Get system configuration"""
    # In a real implementation, this would return actual config
    return {
        "environment": "development",
        "api_version": "v1",
        "features": {
            "cameras": True,
            "detection": True,
            "alerts": True,
            "parking": True,
            "chatbot": True
        }
    }