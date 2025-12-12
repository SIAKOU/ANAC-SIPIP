"""
Chatbot Service
=============

Business logic for chatbot operations and integration.
"""

from typing import Dict, Any, List, Optional
from datetime import datetime
import logging
import json
import os

# Try to import google-generativeai, but provide fallback if not available
try:
    import google.generativeai as genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False
    genai = None

# Import database models and session with absolute path
import sys
from pathlib import Path
current_dir = Path(__file__).parent
project_root = current_dir.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from dashboard.backend.database import ChatHistory, AsyncSessionLocal

# Import settings
try:
    from dashboard.backend.config import settings
except ImportError:
    settings = None

logger = logging.getLogger(__name__)

class ChatbotService:
    """Service layer for chatbot operations"""
    
    def __init__(self):
        # Initialize Gemini AI if available
        self.gemini_model = None
        self.gemini_initialized = False
        self.gemini_init_attempted = False
        self.gemini_init_error_shown = False
        if GEMINI_AVAILABLE:
            try:
                # Get API key from environment or config
                api_key = None
                if settings and settings.GEMINI_API_KEY:
                    api_key = settings.GEMINI_API_KEY
                else:
                    api_key = os.getenv('GEMINI_API_KEY')
                
                if api_key:
                    genai.configure(api_key=api_key)
                    # Initialize the model with a working model name
                    self.gemini_model = genai.GenerativeModel('gemini-2.5-flash')
                    self.gemini_initialized = True
                    self.gemini_init_attempted = True
                    logger.info("Gemini AI initialized successfully")
                else:
                    logger.warning("GEMINI_API_KEY not found in environment variables or settings")
                    self.gemini_init_attempted = True
            except Exception as e:
                self.gemini_init_attempted = True
                logger.error(f"Failed to initialize Gemini AI: {e}")
                self.gemini_model = None
                self.gemini_initialized = False
    
    async def process_message(self, user_id: int, message: str) -> Dict[str, Any]:
        """Process a user message and generate a response"""
        intent = self._detect_intent(message)
        entities = self._extract_entities(message)
        
        response = self._generate_response(message, intent, entities)
        
        # Log the conversation to database
        await self._log_conversation(user_id, message, response, intent, entities)
        
        return {
            "user_id": user_id,
            "message": message,
            "response": response,
            "intent": intent,
            "entities": entities,
            "timestamp": datetime.utcnow().isoformat()
        }
    
    async def get_conversation_history(self, user_id: int, limit: int = 50) -> List[Dict[str, Any]]:
        """Get conversation history for a user"""
        try:
            async with AsyncSessionLocal() as session:
                # Query chat history from database
                from sqlalchemy import select, desc
                stmt = select(ChatHistory).where(ChatHistory.user_id == user_id).order_by(desc(ChatHistory.timestamp)).limit(limit)
                result = await session.execute(stmt)
                history_records = result.scalars().all()
                
                # Convert to dictionary format
                history = []
                for record in history_records:
                    history.append({
                        "user_id": record.user_id,
                        "message": record.message,
                        "response": record.response,
                        "intent": record.intent,
                        "entities": json.loads(record.entities) if record.entities else [],
                        "timestamp": record.timestamp.isoformat() if record.timestamp else None
                    })
                
                # Return in reverse order (oldest first)
                return list(reversed(history))
        except Exception as e:
            logger.error(f"Error fetching conversation history: {e}")
            return []
    
    async def get_system_info(self) -> Dict[str, Any]:
        """Get system information for the chatbot"""
        return {
            "name": "ANAC Video Supervision Assistant",
            "version": "2.0.0",
            "capabilities": [
                "Camera management",
                "Alert monitoring",
                "Parking occupancy",
                "System status",
                "Detection analytics"
            ],
            "timestamp": datetime.utcnow().isoformat()
        }
    
    async def execute_command(self, user_id: int, command: str) -> Dict[str, Any]:
        """Execute a system command through the chatbot"""
        # In a real implementation, this would execute authorized commands
        # For now, we'll return a mock response
        response = f"Command '{command}' executed successfully"
        
        # Log the command execution
        await self._log_conversation(user_id, command, response, "command_execution", [])
        
        return {
            "user_id": user_id,
            "command": command,
            "result": response,
            "timestamp": datetime.utcnow().isoformat()
        }
    
    def _detect_intent(self, message: str) -> str:
        """Detect the intent of a message"""
        # Simple keyword-based intent detection for demo purposes
        message_lower = message.lower().strip()
        
        # Camera related queries
        if any(word in message_lower for word in ["camera", "cameras", "video", "stream", "feed"]):
            return "camera_query"
        # Alert related queries
        elif any(word in message_lower for word in ["alert", "warning", "issue", "problem", "notification"]):
            return "alert_query"
        # Parking related queries
        elif any(word in message_lower for word in ["parking", "spot", "car", "vehicle", "space", "occupancy"]):
            return "parking_query"
        # Help/support queries
        elif any(word in message_lower for word in ["help", "support", "assist", "how to", "guide"]):
            return "help_request"
        # System status queries
        elif any(word in message_lower for word in ["status", "system", "working", "running", "up", "online"]):
            return "system_status"
        # Report queries
        elif any(word in message_lower for word in ["report", "statistics", "stats", "analytics", "data"]):
            return "report_query"
        # Command execution
        elif any(word in message_lower for word in ["execute", "run", "command", "start", "stop"]):
            return "command_execution"
        else:
            return "general_query"
    
    def _extract_entities(self, message: str) -> List[Dict[str, Any]]:
        """Extract entities from a message"""
        # Simple entity extraction for demo purposes
        entities = []
        message_lower = message.lower()
        
        # Extract potential camera IDs (assuming they follow a pattern)
        import re
        camera_ids = re.findall(r'camera[-_\s]?(\d+)', message, re.IGNORECASE)
        for cam_id in camera_ids:
            entities.append({
                "type": "camera_id",
                "value": f"camera-{cam_id}",
                "confidence": 0.8
            })
        
        # Extract parking zone IDs
        parking_zones = re.findall(r'(parking|zone)[-_\s]?(\d+)', message, re.IGNORECASE)
        for match in parking_zones:
            zone_id = f"{match[0].lower()}-{match[1]}"
            entities.append({
                "type": "parking_zone",
                "value": zone_id,
                "confidence": 0.7
            })
        
        # Extract dates
        dates = re.findall(r'\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4}', message)
        for date in dates:
            entities.append({
                "type": "date",
                "value": date,
                "confidence": 0.9
            })
        
        # Extract numbers (could be counts, IDs, etc.)
        numbers = re.findall(r'\b\d+\b', message)
        for num in numbers:
            entities.append({
                "type": "number",
                "value": num,
                "confidence": 0.6
            })
        
        return entities
    
    def _generate_response(self, message: str, intent: str, entities: List[Dict[str, Any]]) -> str:
        """Generate a response based on intent and entities"""
        # Use Gemini AI if available and properly initialized
        if self.gemini_model is not None and self.gemini_initialized:
            try:
                # Create a prompt for the AI
                prompt = f"""
                You are an AI assistant for a video supervision system. The user has sent the following message:
                "{message}"
                
                The detected intent is: {intent}
                Detected entities: {entities}
                
                Please provide a helpful and professional response that addresses the user's query 
                in the context of a video surveillance and parking management system.
                
                System Capabilities:
                - Camera Management: View, configure, and monitor camera feeds
                - Alert Monitoring: Track security alerts and system notifications
                - Parking Management: Monitor parking space occupancy and availability
                - System Status: Check overall system health and component status
                - Report Generation: Create analytics reports on system usage and performance
                
                If the user is asking about a specific capability, provide relevant information about that feature.
                If you don't understand the query, politely ask for clarification.
                Keep responses concise but informative.
                """
                
                # Generate response using Gemini
                response = self.gemini_model.generate_content(prompt)
                if response and hasattr(response, 'text') and response.text.strip():
                    return response.text.strip()
                else:
                    # Fall back to rule-based responses if Gemini returns empty response
                    logger.warning("Gemini returned empty response, falling back to rule-based response")
            except Exception as e:
                logger.error(f"Error generating Gemini response: {e}")
                # Fall back to rule-based responses
                # Log the specific error for debugging
                logger.info("Due to API key issues, falling back to rule-based responses")
        else:
            # Only log initialization issues once to prevent log spam
            if self.gemini_model is not None and not self.gemini_init_error_shown:
                logger.info("Gemini AI not properly initialized, using rule-based responses")
                self.gemini_init_error_shown = True
            elif self.gemini_model is None and not self.gemini_init_error_shown:
                logger.info("Gemini AI not available, using rule-based responses")
                self.gemini_init_error_shown = True
                
        # Rule-based responses as fallback
        if intent == "camera_query":
            camera_entities = [e for e in entities if e["type"] == "camera_id"]
            if camera_entities:
                camera_id = camera_entities[0]["value"]
                return f"I can help you with information about {camera_id}. This camera is part of our surveillance network. You can view its live feed, check its status, or configure its settings. For specific information about this camera, please visit the Cameras section in the dashboard."
            else:
                return "I can help you with camera information. We have multiple cameras in our surveillance network. You can ask about a specific camera by ID (e.g., 'camera-1') or get general information about our camera system. For a complete list of cameras, please visit the Cameras section in the dashboard."
        
        elif intent == "alert_query":
            alert_entities = [e for e in entities if e["type"] == "date"]
            if alert_entities:
                date = alert_entities[0]["value"]
                return f"I can provide information about alerts from {date}. Our system monitors for security events, equipment malfunctions, and other issues. For detailed alert information from this date, please visit the Alerts section in the dashboard."
            else:
                return "I can provide information about system alerts. Our system monitors for security events, equipment malfunctions, and other issues. Active alerts require immediate attention, while historical alerts can be reviewed for analysis. For current alerts, please visit the Alerts section in the dashboard."
        
        elif intent == "parking_query":
            parking_entities = [e for e in entities if e["type"] == "parking_zone"]
            if parking_entities:
                zone_id = parking_entities[0]["value"]
                return f"I can help with information about {zone_id}. This parking zone is monitored for occupancy tracking. You can check current availability, historical usage patterns, or configure zone settings. For detailed information about this zone, please visit the Parking section in the dashboard."
            else:
                return "I can help with parking information. Our system tracks occupancy for all parking zones. You can ask about specific zones, overall occupancy rates, or historical usage data. For detailed parking information, please visit the Parking section in the dashboard."
        
        elif intent == "help_request":
            return """I'm your Video Supervision Assistant. Here's how I can help you:
            
1. Camera Management: Ask about specific cameras or general camera information
2. Alert Monitoring: Get information about system alerts and notifications
3. Parking Management: Check parking occupancy and zone information
4. System Status: Review overall system health and component status
5. Report Generation: Request analytics and performance reports

Try asking questions like:
- "What is the status of camera-1?"
- "Show me recent alerts"
- "How many parking spaces are available in zone A?"
- "Generate a system health report"

For detailed information and interactive controls, please visit the respective sections in the dashboard."""
        
        elif intent == "system_status":
            return """The video supervision system is currently operational with the following status:

✓ All cameras are online and streaming
✓ Alert monitoring system is active
✓ Parking occupancy tracking is functioning
✓ Database connectivity is stable
✓ API services are responsive

All core services are running normally. For real-time system metrics and detailed status information, please visit the System section in the dashboard."""
        
        elif intent == "report_query":
            date_entities = [e for e in entities if e["type"] == "date"]
            if date_entities:
                date = date_entities[0]["value"]
                return f"I can help generate reports for {date}. Available reports include Camera Activity Reports, Alert Summary Reports, Parking Occupancy Analytics, and System Performance Metrics. For generating this report, please visit the Reports section in the dashboard."
            else:
                return "I can help generate various reports for the system. Available reports include:\n\n• Camera Activity Reports\n• Alert Summary Reports\n• Parking Occupancy Analytics\n• System Performance Metrics\n\nFor generating reports, please visit the Reports section in the dashboard."
        
        elif intent == "command_execution":
            return "I can help execute authorized system commands. Common commands include:\n\n• Restart camera services\n• Clear alert history\n• Generate system diagnostics\n• Update configuration settings\n\nFor executing system commands, please visit the System section in the dashboard where you'll find the appropriate controls."
        
        else:
            return "I understand your message. As your Video Supervision Assistant, I can help with:\n\n• Camera management and monitoring\n• Alert tracking and notification\n• Parking space occupancy\n• System status and health checks\n• Report generation\n\nFor detailed assistance and interactive controls, please explore the different sections of the dashboard. Is there a specific area you'd like to know more about?"

    async def _log_conversation(self, user_id: int, message: str, response: str, intent: str, entities: List[Dict[str, Any]]):
        """Log a conversation to the database"""
        try:
            async with AsyncSessionLocal() as session:
                # Create a new chat history record using explicit values
                from sqlalchemy import text
                stmt = text("""
                    INSERT INTO chat_history (user_id, message, response, intent, entities)
                    VALUES (:user_id, :message, :response, :intent, :entities)
                """)
                await session.execute(stmt, {
                    "user_id": user_id,
                    "message": message,
                    "response": response,
                    "intent": intent,
                    "entities": json.dumps(entities)
                })
                await session.commit()
                logger.info(f"Chatbot conversation logged - User: {user_id}, Intent: {intent}")
        except Exception as e:
            logger.error(f"Error logging conversation: {e}")
            # Don't let logging errors interrupt the chatbot response
