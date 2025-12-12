"""
Test script to check if FastAPI app can be imported and started
"""

import sys
from pathlib import Path

# Add project root to sys.path
current_dir = Path(__file__).parent
project_root = current_dir.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

try:
    print("Attempting to import main module...")
    import main
    print("Main module imported successfully")
    print(f"App type: {type(main.app)}")
    print(f"App title: {getattr(main.app, 'title', 'No title')}")
    
    # Try to get the routes
    print(f"Number of routes: {len(main.app.routes)}")
    for route in main.app.routes[:5]:  # Show first 5 routes
        print(f"  - {route.path}")
        
except Exception as e:
    print(f"Failed to import main module: {e}")
    import traceback
    traceback.print_exc()