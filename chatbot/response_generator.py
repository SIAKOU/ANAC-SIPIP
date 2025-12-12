"""
Response Generator
================

Generates appropriate responses based on detected intents and entities.
"""

import random
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime

logger = logging.getLogger(__name__)

class ResponseGenerator:
    """Response generation engine"""
    
    def __init__(self):
        self.responses = {}
        self._initialize_default_responses()
    
    def _initialize_default_responses(self):
        """Initialize default response templates"""
        self.responses = {
            "greeting": [
                "Hello! How can I assist you with the video supervision system today?",
                "Hi there! I'm here to help with your video supervision needs.",
                "Good day! What can I do for you regarding the surveillance system?"
            ],
            "goodbye": [
                "Goodbye! Feel free to reach out if you need any assistance.",
                "See you later! Have a great day!",
                "Farewell! I'll be here if you need me."
            ],
            "help": [
                "I can help you with various aspects of the video supervision system. You can ask me about:\n- Camera status and management\n- Alert monitoring\n- Parking occupancy\n- System performance\n- Detection analytics\n- Report generation\n\nWhat would you like to know?",
                "I'm an AI assistant for the video supervision system. I can help you with:\n• Checking camera feeds\n• Monitoring alerts\n• Viewing parking data\n• Getting system metrics\n• Analyzing detection statistics\n\nHow can I assist you?",
                "As your video supervision assistant, I can:\n1. Provide camera status information\n2. Show active alerts\n3. Display parking occupancy\n4. Share system performance data\n5. Generate reports\n\nWhat would you like to explore?"
            ],
            "camera_status": [
                "I can help you check camera status. Please specify which camera you're interested in, or I can show you the status of all cameras.",
                "To check camera status, I can provide information about connectivity, resolution, and frame rate. Which camera would you like to check?",
                "I can show you the current status of your cameras. Would you like information about a specific camera or all cameras?"
            ],
            "alert_status": [
                "I can check the current alert status for you. There may be active alerts that require attention. Would you like me to show you the active alerts?",
                "Regarding alerts, I can show you both acknowledged and unacknowledged alerts. Would you like to see the current alert list?",
                "I can provide information about system alerts, including warnings and critical issues. Shall I display the active alerts?"
            ],
            "parking_occupancy": [
                "I can show you the current parking occupancy rates. Are you interested in a specific parking zone or overall occupancy?",
                "For parking information, I can provide real-time occupancy data for all zones. Would you like to see the current occupancy status?",
                "I can help with parking analytics, showing how many spaces are occupied versus available. Would you like to see the detailed parking report?"
            ],
            "system_metrics": [
                "I can provide system performance metrics including CPU, memory, and disk usage. Would you like to see the current system health?",
                "For system metrics, I can show you real-time performance data. Would you like to check the current CPU and memory usage?",
                "I can monitor system health and provide performance statistics. Shall I show you the current system metrics?"
            ],
            "detection_stats": [
                "I can share detection analytics including object counts and confidence levels. Would you like to see the recent detection statistics?",
                "For detection data, I can provide insights on person and vehicle detections. Would you like to see the detection analytics?",
                "I can show you detection statistics, including what objects have been detected and where. Would you like to see this information?"
            ],
            "report_generation": [
                "I can help generate reports on various system metrics. What type of report would you like to create?",
                "For reporting, I can generate detailed analytics on cameras, alerts, parking, or detections. Which report would you prefer?",
                "I can create custom reports based on your needs. Would you like a general system report or something specific?"
            ],
            "unknown": [
                "I'm not sure I understand. Could you please rephrase your question or ask about cameras, alerts, parking, or system status?",
                "I didn't quite catch that. You can ask me about camera feeds, alerts, parking occupancy, or system performance.",
                "I'm having trouble understanding your request. Try asking about cameras, alerts, parking, or system metrics."
            ],
            "error": [
                "Sorry, I encountered an error processing your request. Please try again.",
                "I apologize, but I ran into an issue handling your request. Could you try rephrasing?",
                "Unfortunately, I had a problem with that request. Please try again in a moment."
            ]
        }
    
    def load_responses(self, responses_data: Dict[str, Any]):
        """
        Load response templates from data.
        
        Args:
            responses_data: Response templates
        """
        self.responses.update(responses_data)
        logger.info(f"Loaded {len(responses_data)} response templates")
    
    def generate_response(self, intent: str, entities: List[Dict], processed_message: str) -> str:
        """
        Generate a response based on intent, entities, and message.
        
        Args:
            intent: Detected intent
            entities: Extracted entities
            processed_message: Preprocessed message
            
        Returns:
            Generated response text
        """
        # Get response templates for the intent
        templates = self.responses.get(intent, self.responses.get("unknown", ["I'm not sure how to respond to that."]))
        
        # Select a random template
        response_template = random.choice(templates)
        
        # Customize response based on entities if needed
        response = self._customize_response(response_template, intent, entities)
        
        return response
    
    def _customize_response(self, template: str, intent: str, entities: List[Dict]) -> str:
        """
        Customize response template with entity information.
        
        Args:
            template: Response template
            intent: Detected intent
            entities: Extracted entities
            
        Returns:
            Customized response
        """
        # For now, we'll return the template as-is
        # In a more advanced implementation, we would substitute entity values
        return template
    
    def get_response_templates(self, intent: str) -> Optional[List[str]]:
        """
        Get response templates for a specific intent.
        
        Args:
            intent: Intent name
            
        Returns:
            List of response templates or None if not found
        """
        return self.responses.get(intent)
    
    def add_response_template(self, intent: str, template: str):
        """
        Add a new response template for an intent.
        
        Args:
            intent: Intent name
            template: Response template
        """
        if intent not in self.responses:
            self.responses[intent] = []
        self.responses[intent].append(template)
        logger.info(f"Added new response template for intent '{intent}'")