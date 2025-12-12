"""
Core Chatbot Module
=================

Main chatbot engine that orchestrates all components.
"""

import json
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime

from .nlp_processor import NLPProcessor
from .intent_detector import IntentDetector
from .response_generator import ResponseGenerator
from .knowledge_base import KnowledgeBase
from .integrations import SystemIntegrator

logger = logging.getLogger(__name__)

class ChatbotCore:
    """Core chatbot engine"""
    
    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or {}
        self.nlp_processor = NLPProcessor()
        self.intent_detector = IntentDetector()
        self.response_generator = ResponseGenerator()
        self.knowledge_base = KnowledgeBase()
        self.system_integrator = SystemIntegrator()
        
        # Load training data
        self._load_training_data()
        
        logger.info("Chatbot core initialized")
    
    def _load_training_data(self):
        """Load training data from files"""
        try:
            # Load intents
            with open('chatbot/training/intents.json', 'r', encoding='utf-8') as f:
                intents_data = json.load(f)
                self.intent_detector.load_intents(intents_data)
            
            # Load entities
            with open('chatbot/training/entities.json', 'r', encoding='utf-8') as f:
                entities_data = json.load(f)
                self.nlp_processor.load_entities(entities_data)
            
            # Load responses
            with open('chatbot/training/responses.json', 'r', encoding='utf-8') as f:
                responses_data = json.load(f)
                self.response_generator.load_responses(responses_data)
                
            logger.info("Training data loaded successfully")
        except FileNotFoundError as e:
            logger.warning(f"Training data files not found: {e}")
        except json.JSONDecodeError as e:
            logger.error(f"Error parsing training data JSON: {e}")
        except Exception as e:
            logger.error(f"Error loading training data: {e}")
    
    async def process_message(self, user_id: int, message: str) -> Dict[str, Any]:
        """
        Process a user message and generate a response.
        
        Args:
            user_id: ID of the user sending the message
            message: User's message text
            
        Returns:
            Dictionary containing the response and metadata
        """
        try:
            # Preprocess the message
            processed_message = self.nlp_processor.preprocess(message)
            
            # Detect intent
            intent = self.intent_detector.detect_intent(processed_message)
            
            # Extract entities
            entities = self.nlp_processor.extract_entities(processed_message)
            
            # Generate response
            response_text = self.response_generator.generate_response(
                intent, entities, processed_message
            )
            
            # If response requires system integration, get real data
            if self._requires_system_integration(intent):
                response_text = await self._integrate_with_system(
                    intent, entities, response_text
                )
            
            # Log the conversation
            await self._log_conversation(user_id, message, response_text, intent, entities)
            
            return {
                "user_id": user_id,
                "message": message,
                "response": response_text,
                "intent": intent,
                "entities": entities,
                "timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error processing message: {e}")
            return {
                "user_id": user_id,
                "message": message,
                "response": "Sorry, I encountered an error processing your request.",
                "intent": "error",
                "entities": [],
                "timestamp": datetime.utcnow().isoformat(),
                "error": str(e)
            }
    
    def _requires_system_integration(self, intent: str) -> bool:
        """Check if an intent requires system integration"""
        system_intents = [
            "camera_status",
            "alert_status",
            "parking_occupancy",
            "system_metrics",
            "detection_stats"
        ]
        return intent in system_intents
    
    async def _integrate_with_system(self, intent: str, entities: List[Dict], response: str) -> str:
        """Integrate with system to get real-time data"""
        try:
            if intent == "camera_status":
                camera_id = self._extract_entity_value(entities, "camera_id")
                if camera_id:
                    status = await self.system_integrator.get_camera_status(camera_id)
                    return f"Camera {camera_id} status: {status}"
                else:
                    statuses = await self.system_integrator.get_all_camera_statuses()
                    return f"Camera statuses: {statuses}"
                    
            elif intent == "alert_status":
                active_alerts = await self.system_integrator.get_active_alerts()
                return f"Active alerts: {len(active_alerts)} alerts"
                
            elif intent == "parking_occupancy":
                occupancy = await self.system_integrator.get_parking_occupancy()
                return f"Parking occupancy: {occupancy}"
                
            elif intent == "system_metrics":
                metrics = await self.system_integrator.get_system_metrics()
                cpu_percent = metrics.get("cpu", {}).get("percent", 0)
                return f"System CPU usage: {cpu_percent:.1f}%"
                
            elif intent == "detection_stats":
                stats = await self.system_integrator.get_detection_statistics()
                total = stats.get("total_detections", 0)
                return f"Total detections: {total}"
                
        except Exception as e:
            logger.error(f"Error in system integration: {e}")
            return response + " (Note: Real-time data unavailable)"
        
        return response
    
    def _extract_entity_value(self, entities: List[Dict], entity_type: str) -> Optional[str]:
        """Extract value of a specific entity type"""
        for entity in entities:
            if entity.get("type") == entity_type:
                return entity.get("value")
        return None
    
    async def _log_conversation(self, user_id: int, message: str, response: str, intent: str, entities: List[Dict]):
        """Log conversation to storage"""
        try:
            conversation_data = {
                "user_id": user_id,
                "message": message,
                "response": response,
                "intent": intent,
                "entities": entities,
                "timestamp": datetime.utcnow().isoformat()
            }
            
            # In a real implementation, this would save to a database
            # For now, we'll just log it
            logger.info(f"Conversation logged: {conversation_data}")
            
        except Exception as e:
            logger.error(f"Error logging conversation: {e}")
    
    async def get_conversation_history(self, user_id: int, limit: int = 50) -> List[Dict[str, Any]]:
        """Get conversation history for a user"""
        # In a real implementation, this would query the database
        # For now, we'll return an empty list
        return []
    
    async def get_system_info(self) -> Dict[str, Any]:
        """Get chatbot system information"""
        return {
            "name": "ANAC Video Supervision Assistant",
            "version": "2.0.0",
            "description": "AI-powered chatbot for video supervision system",
            "capabilities": [
                "Natural language processing",
                "System monitoring",
                "Camera management",
                "Alert handling",
                "Parking information",
                "Report generation"
            ],
            "timestamp": datetime.utcnow().isoformat()
        }

# Singleton instance
chatbot_core: Optional[ChatbotCore] = None

def get_chatbot_core(config: Dict[str, Any] = None) -> ChatbotCore:
    """Get singleton instance of chatbot core"""
    global chatbot_core
    if chatbot_core is None:
        chatbot_core = ChatbotCore(config)
    return chatbot_core