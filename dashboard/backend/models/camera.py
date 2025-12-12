from sqlalchemy import Column, Integer, String, DateTime, Boolean, Float, Text
from sqlalchemy.sql import func

# Handle imports differently based on execution context
try:
    from ..database import Base
except (ImportError, ValueError):
    # Fallback for direct execution
    import sys
    from pathlib import Path
    current_dir = Path(__file__).parent.resolve()
    sys.path.insert(0, str(current_dir.parent))
    from database import Base

class Camera(Base):
    __tablename__ = "cameras"

    id = Column(Integer, primary_key=True, index=True)
    camera_id = Column(String, unique=True, index=True, nullable=False)
    name = Column(String, nullable=False)
    url = Column(String, nullable=False)
    location = Column(String)
    enabled = Column(Boolean, default=True)
    priority = Column(Integer, default=1)
    fps = Column(Float, default=30.0)
    width = Column(Integer, default=1920)
    height = Column(Integer, default=1080)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    def __repr__(self):
        return f"<Camera(id={self.id}, camera_id='{self.camera_id}', name='{self.name}')>"