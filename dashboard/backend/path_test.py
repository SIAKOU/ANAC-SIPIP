"""
Test script to check database path
"""

import sys
from pathlib import Path

# Add project root to sys.path
current_dir = Path(__file__).parent
project_root = current_dir.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

try:
    from dashboard.backend.config import Settings
    settings = Settings()
    print(f"Database URL: {settings.DATABASE_URL}")
    
    # Extract the path part correctly
    if "sqlite:///" in settings.DATABASE_URL:
        db_path = settings.DATABASE_URL.replace("sqlite+aiosqlite:///", "").replace("sqlite:///", "")
        print(f"Database file path: {db_path}")
        db_path_obj = Path(db_path)
        print(f"Absolute path: {db_path_obj.resolve()}")
        print(f"Directory exists: {db_path_obj.parent.exists()}")
        print(f"Parent directory: {db_path_obj.parent}")
        if not db_path_obj.parent.exists():
            print("Creating directory...")
            db_path_obj.parent.mkdir(parents=True, exist_ok=True)
            print("Directory created")
        
except Exception as e:
    print(f"Failed to import configuration: {e}")
    import traceback
    traceback.print_exc()