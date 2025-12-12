"""
NLP Processor
===========

Natural Language Processing utilities for the chatbot.
"""

import re
import logging
from typing import Dict, List, Any, Tuple
from collections import Counter

logger = logging.getLogger(__name__)

class NLPProcessor:
    """Natural Language Processing processor"""
    
    def __init__(self):
        self.entities = {}
        self.stop_words = {
            'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 
            'of', 'with', 'by', 'is', 'are', 'was', 'were', 'be', 'been', 'have', 
            'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could', 'should',
            'may', 'might', 'must', 'can', 'this', 'that', 'these', 'those'
        }
        
    def preprocess(self, text: str) -> str:
        """
        Preprocess text for NLP analysis.
        
        Args:
            text: Input text
            
        Returns:
            Preprocessed text
        """
        if not text:
            return ""
        
        # Convert to lowercase
        text = text.lower()
        
        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text).strip()
        
        return text
    
    def tokenize(self, text: str) -> List[str]:
        """
        Tokenize text into words.
        
        Args:
            text: Input text
            
        Returns:
            List of tokens
        """
        if not text:
            return []
        
        # Simple tokenization by splitting on whitespace and punctuation
        tokens = re.findall(r'\b\w+\b', text)
        return tokens
    
    def remove_stop_words(self, tokens: List[str]) -> List[str]:
        """
        Remove stop words from tokens.
        
        Args:
            tokens: List of tokens
            
        Returns:
            Tokens with stop words removed
        """
        return [token for token in tokens if token not in self.stop_words]
    
    def extract_entities(self, text: str) -> List[Dict[str, Any]]:
        """
        Extract entities from text.
        
        Args:
            text: Input text
            
        Returns:
            List of extracted entities
        """
        entities = []
        
        # Extract camera IDs
        camera_ids = re.findall(r'camera[-_\s]?(\d+)', text, re.IGNORECASE)
        for cam_id in camera_ids:
            entities.append({
                "type": "camera_id",
                "value": f"camera-{cam_id}",
                "confidence": 0.8
            })
        
        # Extract numbers
        numbers = re.findall(r'\b\d+\b', text)
        for num in numbers:
            entities.append({
                "type": "number",
                "value": num,
                "confidence": 0.6
            })
        
        # Extract time expressions
        time_patterns = [
            r'\b(\d{1,2}:\d{2})\s*(am|pm)?\b',
            r'\b(\d{1,2})\s*(hours?|hrs?)\b'
        ]
        
        for pattern in time_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                entities.append({
                    "type": "time",
                    "value": match[0],
                    "confidence": 0.7
                })
        
        # Extract date expressions
        date_patterns = [
            r'\b(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b',
            r'\b(\d{4}[/-]\d{1,2}[/-]\d{1,2})\b'
        ]
        
        for pattern in date_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                entities.append({
                    "type": "date",
                    "value": match,
                    "confidence": 0.7
                })
        
        return entities
    
    def extract_keywords(self, text: str, max_keywords: int = 5) -> List[str]:
        """
        Extract keywords from text.
        
        Args:
            text: Input text
            max_keywords: Maximum number of keywords to return
            
        Returns:
            List of keywords
        """
        tokens = self.tokenize(text)
        tokens = self.remove_stop_words(tokens)
        
        # Count frequency of tokens
        word_freq = Counter(tokens)
        
        # Return most common words
        keywords = [word for word, freq in word_freq.most_common(max_keywords)]
        return keywords
    
    def calculate_similarity(self, text1: str, text2: str) -> float:
        """
        Calculate similarity between two texts using Jaccard similarity.
        
        Args:
            text1: First text
            text2: Second text
            
        Returns:
            Similarity score between 0 and 1
        """
        tokens1 = set(self.tokenize(self.preprocess(text1)))
        tokens2 = set(self.tokenize(self.preprocess(text2)))
        
        if not tokens1 and not tokens2:
            return 1.0
        if not tokens1 or not tokens2:
            return 0.0
            
        intersection = tokens1.intersection(tokens2)
        union = tokens1.union(tokens2)
        
        return len(intersection) / len(union)
    
    def load_entities(self, entities_data: Dict[str, Any]):
        """
        Load entity definitions from data.
        
        Args:
            entities_data: Entity definitions
        """
        self.entities = entities_data
        logger.info(f"Loaded {len(entities_data)} entity types")