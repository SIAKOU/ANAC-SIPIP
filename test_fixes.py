#!/usr/bin/env python3
"""
Test script to verify that the error_handler fixes work correctly.
"""

import sys
import os

# Add the current directory to the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_imports():
    """Test that all modules with error_handler fixes can be imported."""
    try:
        from video.camera_manager import CameraManager
        print("✓ camera_manager imports successfully")
    except Exception as e:
        print(f"✗ camera_manager import failed: {e}")
        return False
    
    try:
        from video.video_stream import VideoStreamManager
        print("✓ video_stream imports successfully")
    except Exception as e:
        print(f"✗ video_stream import failed: {e}")
        return False
        
    try:
        from parking.vehicle_detector import VehicleDetector
        print("✓ vehicle_detector imports successfully")
    except Exception as e:
        print(f"✗ vehicle_detector import failed: {e}")
        return False
        
    try:
        from video.video_writer import VideoWriter
        print("✓ video_writer imports successfully")
    except Exception as e:
        print(f"✗ video_writer import failed: {e}")
        return False
        
    return True

if __name__ == "__main__":
    print("Testing error_handler fixes...")
    success = test_imports()
    if success:
        print("\n✓ All modules imported successfully! Error handler fixes appear to be working.")
        sys.exit(0)
    else:
        print("\n✗ Some modules failed to import. Please check the error messages above.")
        sys.exit(1)