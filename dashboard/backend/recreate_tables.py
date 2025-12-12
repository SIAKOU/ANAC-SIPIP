"""
Script to recreate database tables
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
    from dashboard.backend.database import init_db
    
    async def recreate_tables():
        print("Recreating database tables...")
        await init_db()
        print("Database tables recreated successfully")
    
    if __name__ == "__main__":
        asyncio.run(recreate_tables())
        
except Exception as e:
    print(f"Failed to recreate tables: {e}")
    import traceback
    traceback.print_exc()