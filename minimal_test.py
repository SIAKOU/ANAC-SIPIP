#!/usr/bin/env python3
"""
Minimal test to reproduce the error_handler issue.
"""

import sys
import os

# Add the current directory to the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Test the exact scenario from the error
def test_camera_manager_import():
    """Test importing CameraManager and calling add_camera."""
    try:
        from video.camera_manager import CameraManager, CameraConfig, CameraType, StreamQuality
        print("✓ CameraManager imported successfully")
        
        # Create a camera manager
        manager = CameraManager(max_workers=2, enable_api=False)
        print("✓ CameraManager instantiated successfully")
        
        # Create a test camera config
        config = CameraConfig(
            camera_id="test_cam",
            name="Test Camera",
            type=CameraType.WEBCAM,
            source="0",
            fps=15,
            quality=StreamQuality.MEDIUM
        )
        print("✓ CameraConfig created successfully")
        
        # Try to add the camera
        success = manager.add_camera(config, auto_connect=False)
        print(f"✓ add_camera called successfully: {success}")
        
        return True
    except Exception as e:
        print(f"✗ CameraManager test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("Testing CameraManager import and add_camera method...")
    success = test_camera_manager_import()
    if success:
        print("\n✓ CameraManager works correctly!")
        sys.exit(0)
    else:
        print("\n✗ CameraManager has issues.")
        sys.exit(1)