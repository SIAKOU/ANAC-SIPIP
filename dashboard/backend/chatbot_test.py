"""
Test script to check if chatbot service is working correctly
"""

import sys
import os
import asyncio
from pathlib import Path

# Add project root to sys.path
current_dir = Path(__file__).parent
project_root = current_dir.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

# Load environment variables
from dotenv import load_dotenv
load_dotenv()

try:
    from dashboard.backend.services.chatbot_service import ChatbotService
    print("ChatbotService imported successfully")
    
    async def test_chatbot():
        chatbot = ChatbotService()
        print("Chatbot service initialized")
        
        # Test processing a message
        print("\n--- Testing message processing ---")
        response = await chatbot.process_message(1, "Hello, how are you?")
        print(f"Response: {response}")
        
        # Test getting conversation history
        print("\n--- Testing conversation history ---")
        history = await chatbot.get_conversation_history(1)
        print(f"History items: {len(history)}")
        for item in history:
            print(f"  - {item['message']} -> {item['response']}")
            
        # Test another message
        print("\n--- Testing another message ---")
        response2 = await chatbot.process_message(1, "What cameras are available?")
        print(f"Response: {response2}")
        
        # Test history again
        print("\n--- Testing conversation history again ---")
        history2 = await chatbot.get_conversation_history(1)
        print(f"History items: {len(history2)}")
        for item in history2:
            print(f"  - {item['message']} -> {item['response']}")
    
    if __name__ == "__main__":
        asyncio.run(test_chatbot())
        
except Exception as e:
    print(f"Failed to test chatbot service: {e}")
    import traceback
    traceback.print_exc()