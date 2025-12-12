#!/usr/bin/env python3
"""
Simple test to isolate the error_handler issue.
"""

import sys
import os

# Add the current directory to the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_error_handler_directly():
    """Test the error_handler decorator directly."""
    try:
        from utils.logging_utils import error_handler
        print("✓ error_handler imported successfully")
        
        # Test using the decorator
        @error_handler()
        def test_func():
            return "success"
        
        result = test_func()
        print(f"✓ error_handler works correctly: {result}")
        return True
    except Exception as e:
        print(f"✗ error_handler test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("Testing error_handler directly...")
    success = test_error_handler_directly()
    if success:
        print("\n✓ error_handler works correctly!")
        sys.exit(0)
    else:
        print("\n✗ error_handler has issues.")
        sys.exit(1)