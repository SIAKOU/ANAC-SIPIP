"""
Intent Detector
=============

Detects user intents from processed messages.
"""

import logging
from typing import Dict, List, Any, Optional
from .nlp_processor import NLPProcessor

logger = logging.getLogger(__name__)

class IntentDetector:
    """Intent detection engine"""
    
    def __init__(self):
        self.nlp_processor = NLPProcessor()
        self.intents = {}
        self._initialize_default_intents()
    
    def _initialize_default_intents(self):
        """Initialize default intents"""
        self.intents = {
            "greeting": {
                "patterns": [
                    "hello", "hi", "hey", "good morning", "good afternoon", "good evening"
                ],
                "priority": 1
            },
            "goodbye": {
                "patterns": [
                    "bye", "goodbye", "see you", "farewell"
                ],
                "priority": 1
            },
            "help": {
                "patterns": [
                    "help", "assist", "support", "what can you do", "how do i"
                ],
                "priority": 2
            },
            "camera_status": {
                "patterns": [
                    "camera", "cameras", "video feed", "stream", "live feed"
                ],
                "priority": 3
            },
            "alert_status": {
                "patterns": [
                    "alert", "warning", "issue", "problem", "notification"
                ],
                "priority": 3
            },
            "parking_occupancy": {
                "patterns": [
                    "parking", "spot", "car", "vehicle", "space", "occupancy"
                ],
                "priority": 3
            },
            "system_metrics": {
                "patterns": [
                    "system", "performance", "cpu", "memory", "disk", "usage"
                ],
                "priority": 3
            },
            "detection_stats": {
                "patterns": [
                    "detection", "object", "person", "car", "analytics"
                ],
                "priority": 3
            },
            "report_generation": {
                "patterns": [
                    "report", "generate", "create", "export", "download"
                ],
                "priority": 2
            }
        }
    
    def load_intents(self, intents_data: Dict[str, Any]):
        """
        Load intent definitions from data.
        
        Args:
            intents_data: Intent definitions
        """
        self.intents.update(intents_data)
        logger.info(f"Loaded {len(intents_data)} intent definitions")
    
    def detect_intent(self, processed_message: str) -> str:
        """
        Detect the intent of a processed message.
        
        Args:
            processed_message: Preprocessed message text
            
        Returns:
            Detected intent name
        """
        if not processed_message:
            return "unknown"
        
        # Tokenize the message
        tokens = self.nlp_processor.tokenize(processed_message)
        message_words = set(tokens)
        
        # Score each intent based on pattern matching
        intent_scores = {}
        
        for intent_name, intent_data in self.intents.items():
            patterns = intent_data.get("patterns", [])
            score = 0
            
            # Check for exact word matches
            for pattern in patterns:
                pattern_words = set(self.nlp_processor.tokenize(pattern))
                common_words = message_words.intersection(pattern_words)
                score += len(common_words)
            
            # Bonus for phrase matches
            message_lower = processed_message.lower()
            for pattern in patterns:
                if pattern.lower() in message_lower:
                    score += 2
            
            intent_scores[intent_name] = score
        
        # Find the intent with the highest score
        if intent_scores:
            best_intent = max(intent_scores, key=intent_scores.get)
            best_score = intent_scores[best_intent]
            
            # Return unknown if no good match
            if best_score == 0:
                return "unknown"
            
            return best_intent
        
        return "unknown"
    
    def get_intent_details(self, intent_name: str) -> Optional[Dict[str, Any]]:
        """
        Get details about a specific intent.
        
        Args:
            intent_name: Name of the intent
            
        Returns:
            Intent details or None if not found
        """
        return self.intents.get(intent_name)
    
    def get_all_intents(self) -> List[str]:
        """
        Get list of all available intents.
        
        Returns:
            List of intent names
        """
        return list(self.intents.keys())