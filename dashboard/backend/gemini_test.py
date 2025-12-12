"""
Test script to check if Gemini API key is loaded and working
"""

import sys
import os
from pathlib import Path

# Add project root to sys.path
current_dir = Path(__file__).parent
project_root = current_dir.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

# Load environment variables
from dotenv import load_dotenv
load_dotenv()

print("Environment variables:")
print(f"GEMINI_API_KEY: {os.getenv('GEMINI_API_KEY')}")

# Test Gemini import
try:
    import google.generativeai as genai
    print("Google Generative AI imported successfully")
    
    api_key = os.getenv('GEMINI_API_KEY')
    if api_key:
        genai.configure(api_key=api_key)
        
        # Try with a working model
        model = genai.GenerativeModel('gemini-2.5-flash')
        print("Gemini model initialized successfully")
        
        # Test a simple prompt
        response = model.generate_content("Say hello in one word")
        print(f"Test response: {response.text}")
    else:
        print("No API key found")
        
except ImportError as e:
    print(f"Failed to import google-generativeai: {e}")
except Exception as e:
    print(f"Error with Gemini: {e}")