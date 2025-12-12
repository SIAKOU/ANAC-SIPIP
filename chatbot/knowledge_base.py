"""
Knowledge Base
============

Stores and manages system knowledge for the chatbot.
"""

import json
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime

logger = logging.getLogger(__name__)

class KnowledgeBase:
    """System knowledge base"""
    
    def __init__(self):
        self.knowledge = {}
        self._initialize_default_knowledge()
    
    def _initialize_default_knowledge(self):
        """Initialize default knowledge"""
        self.knowledge = {
            "system_info": {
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
            },
            "camera_types": [
                "RTSP",
                "HTTP",
                "USB",
                "File",
                "ONVIF"
            ],
            "alert_levels": [
                "low",
                "medium",
                "high",
                "critical"
            ],
            "detection_objects": [
                "person",
                "car",
                "truck",
                "bus",
                "motorcycle",
                "bicycle"
            ],
            "parking_zone_types": [
                "cars",
                "motorcycles",
                "trucks"
            ],
            "faq": {
                "what_is_this_system": "The Video Supervision System is an AI-powered platform for video monitoring, object detection, and parking management.",
                "how_does_detection_work": "The system uses YOLOv8 AI models to detect objects in real-time video streams.",
                "what_are_alerts": "Alerts are notifications triggered by specific events like security violations or system issues.",
                "how_is_parking_tracked": "Parking occupancy is tracked using computer vision to count vehicles in designated zones."
            }
        }
    
    def load_knowledge(self, knowledge_data: Dict[str, Any]):
        """
        Load knowledge from data.
        
        Args:
            knowledge_data: Knowledge data
        """
        self.knowledge.update(knowledge_data)
        logger.info(f"Loaded knowledge data with {len(knowledge_data)} entries")
    
    def get_knowledge(self, key: str) -> Optional[Any]:
        """
        Get knowledge by key.
        
        Args:
            key: Knowledge key
            
        Returns:
            Knowledge value or None if not found
        """
        return self.knowledge.get(key)
    
    def set_knowledge(self, key: str, value: Any):
        """
        Set knowledge value.
        
        Args:
            key: Knowledge key
            value: Knowledge value
        """
        self.knowledge[key] = value
        logger.info(f"Updated knowledge for key '{key}'")
    
    def get_system_info(self) -> Dict[str, Any]:
        """
        Get system information.
        
        Returns:
            System information
        """
        return self.knowledge.get("system_info", {})
    
    def get_faq_answer(self, question_key: str) -> Optional[str]:
        """
        Get FAQ answer by question key.
        
        Args:
            question_key: FAQ question key
            
        Returns:
            FAQ answer or None if not found
        """
        faq = self.knowledge.get("faq", {})
        return faq.get(question_key)
    
    def search_knowledge(self, query: str) -> List[Dict[str, Any]]:
        """
        Search knowledge base for relevant information.
        
        Args:
            query: Search query
            
        Returns:
            List of relevant knowledge entries
        """
        results = []
        query_lower = query.lower()
        
        # Simple keyword search
        for key, value in self.knowledge.items():
            if query_lower in key.lower():
                results.append({
                    "key": key,
                    "value": value,
                    "type": "key_match"
                })
            elif isinstance(value, str) and query_lower in value.lower():
                results.append({
                    "key": key,
                    "value": value,
                    "type": "content_match"
                })
            elif isinstance(value, dict):
                for sub_key, sub_value in value.items():
                    if query_lower in sub_key.lower() or (isinstance(sub_value, str) and query_lower in sub_value.lower()):
                        results.append({
                            "key": f"{key}.{sub_key}",
                            "value": sub_value,
                            "type": "nested_match"
                        })
        
        return results
    
    def get_all_keys(self) -> List[str]:
        """
        Get all knowledge keys.
        
        Returns:
            List of all knowledge keys
        """
        return list(self.knowledge.keys())
    
    def export_knowledge(self) -> str:
        """
        Export knowledge as JSON string.
        
        Returns:
            JSON string representation of knowledge
        """
        return json.dumps(self.knowledge, indent=2, default=str)
    
    def import_knowledge(self, json_string: str):
        """
        Import knowledge from JSON string.
        
        Args:
            json_string: JSON string representation of knowledge
        """
        try:
            knowledge_data = json.loads(json_string)
            self.load_knowledge(knowledge_data)
        except json.JSONDecodeError as e:
            logger.error(f"Error importing knowledge: {e}")
            raise ValueError(f"Invalid JSON format: {e}")