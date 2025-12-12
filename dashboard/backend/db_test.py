"""
Test script to check database connectivity
"""

import asyncio
import sys
from pathlib import Path
from sqlalchemy import text

# Add project root to sys.path
current_dir = Path(__file__).parent
project_root = current_dir.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

try:
    from dashboard.backend.database import engine, init_db
    print("Successfully imported database module")
    
    async def test_db():
        try:
            await init_db()
            print("Database initialized successfully")
            
            # Test connection
            async with engine.connect() as conn:
                result = await conn.execute(text("SELECT 1"))
                print(f"Database connection test: {result.fetchone()}")
                
        except Exception as e:
            print(f"Database test failed: {e}")
            import traceback
            traceback.print_exc()

    if __name__ == "__main__":
        asyncio.run(test_db())
        
except Exception as e:
    print(f"Failed to import database module: {e}")
    import traceback
    traceback.print_exc()