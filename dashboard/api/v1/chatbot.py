"""
Chatbot API Routes
==============

API routes for chatbot operations and integration.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from typing import Dict, Any, List
import logging

# Fix the import path - services are in backend, not api
from ...backend.services.chatbot_service import ChatbotService

router = APIRouter(prefix="/chatbot", tags=["Chatbot"])
logger = logging.getLogger(__name__)

@router.post("/message")
async def process_chat_message(user_id: int, message: str):
    """Process a chat message and generate a response"""
    chatbot_service = ChatbotService()
    return await chatbot_service.process_message(user_id, message)

@router.get("/history/{user_id}")
async def get_chat_history(user_id: int, limit: int = 50):
    """Get chat history for a user"""
    chatbot_service = ChatbotService()
    return await chatbot_service.get_conversation_history(user_id, limit)

@router.get("/info")
async def get_chatbot_info():
    """Get chatbot system information"""
    chatbot_service = ChatbotService()
    return await chatbot_service.get_system_info()

@router.post("/command")
async def execute_chatbot_command(user_id: int, command: str):
    """Execute a system command through the chatbot"""
    chatbot_service = ChatbotService()
    return await chatbot_service.execute_command(user_id, command)

@router.get("/capabilities")
async def get_chatbot_capabilities():
    """Get chatbot capabilities"""
    return {
        "capabilities": [
            "Natural language processing",
            "System monitoring",
            "Camera management",
            "Alert handling",
            "Parking information",
            "Report generation",
            "System control"
        ],
        "supported_commands": [
            "Get camera status",
            "List active alerts",
            "Show parking occupancy",
            "Generate reports",
            "System health check"
        ]
    }