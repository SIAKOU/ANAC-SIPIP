#!/usr/bin/env python3
"""
Training script for the Video Supervision Chatbot
This script trains the chatbot model using the provided training data.
"""

import os
import sys
import json
import argparse
from pathlib import Path

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from chatbot.core import VideoSupervisionChatBot
from chatbot.nlp_processor import NLPProcessor
from chatbot.intent_detector import IntentDetector
from chatbot.response_generator import ResponseGenerator
from chatbot.knowledge_base import KnowledgeBase

def load_training_data():
    """Load training data from JSON files"""
    training_dir = Path("chatbot/training")
    
    # Load intents
    with open(training_dir / "intents.json", "r", encoding="utf-8") as f:
        intents = json.load(f)
    
    # Load entities
    with open(training_dir / "entities.json", "r", encoding="utf-8") as f:
        entities = json.load(f)
    
    # Load responses
    with open(training_dir / "responses.json", "r", encoding="utf-8") as f:
        responses = json.load(f)
    
    return intents, entities, responses

def train_chatbot():
    """Train the chatbot model"""
    print("Training Video Supervision Chatbot...")
    print("=" * 40)
    
    # Load training data
    print("Loading training data...")
    intents, entities, responses = load_training_data()
    
    # Initialize chatbot components
    print("Initializing chatbot components...")
    nlp_processor = NLPProcessor()
    intent_detector = IntentDetector()
    response_generator = ResponseGenerator()
    knowledge_base = KnowledgeBase()
    
    # Train intent detector
    print("Training intent detector...")
    intent_detector.train(intents)
    
    # Train response generator
    print("Training response generator...")
    response_generator.train(responses)
    
    # Save trained models
    print("Saving trained models...")
    model_dir = Path("storage/chatbot/models")
    model_dir.mkdir(parents=True, exist_ok=True)
    
    # Save intent detector model
    intent_detector.save(model_dir / "intent_model.pkl")
    
    # Save response generator model
    response_generator.save(model_dir / "response_model.pkl")
    
    print("Training completed successfully!")
    print(f"Models saved to: {model_dir}")

def main():
    parser = argparse.ArgumentParser(description="Train Video Supervision Chatbot")
    parser.add_argument("--validate", action="store_true", help="Validate training data")
    args = parser.parse_args()
    
    if args.validate:
        print("Validating training data...")
        try:
            intents, entities, responses = load_training_data()
            print("Training data validation successful!")
            print(f"- Intents: {len(intents.get('intents', []))}")
            print(f"- Entities: {len(entities.get('entities', []))}")
            print(f"- Responses: {len(responses.get('responses', []))}")
        except Exception as e:
            print(f"Training data validation failed: {e}")
            return
    
    train_chatbot()

if __name__ == "__main__":
    main()