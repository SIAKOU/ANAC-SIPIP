"""
Database Models and Configuration for Dashboard Backend
=====================================================

Defines all SQLAlchemy models for the dashboard backend and database configuration.
Includes models for users, cameras, alerts, detections, parking zones, and system logs.

Models:
- User: Authentication and authorization
- Camera: Camera configuration and status
- Alert: System alerts and notifications
- Detection: AI detection events
- ParkingZone: Parking area definitions
- ParkingEvent: Parking occupancy events
- ChatHistory: Chatbot conversation history
- SystemLog: System event logging
"""

from sqlalchemy import create_engine, Column, Integer, String, DateTime, Boolean, Float, Text, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from sqlalchemy.sql import func
from typing import Optional
import asyncio
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession

# Handle imports differently based on execution context
settings = None
try:
    from .config import Settings
    settings = Settings()
except (ImportError, ValueError):
    # Fallback for direct execution
    import sys
    from pathlib import Path
    current_dir = Path(__file__).parent.resolve()
    project_root = current_dir.parent.parent
    sys.path.insert(0, str(project_root))
    from dashboard.backend.config import Settings
    settings = Settings()

# Import Camera and User models
try:
    from .models.camera import Camera
except ImportError:
    # Fallback import
    try:
        from models.camera import Camera
    except ImportError:
        Camera = None

try:
    from .models.user import User
except ImportError:
    # Fallback import
    try:
        from models.user import User
    except ImportError:
        User = None

# Create base class for models
Base = declarative_base()

# Database engine and session
# Ensure the database URL uses an async driver
if "sqlite://" in settings.DATABASE_URL and "sqlite+aiosqlite://" not in settings.DATABASE_URL:
    # Fix the URL to use the correct async driver
    fixed_url = settings.DATABASE_URL.replace("sqlite://", "sqlite+aiosqlite://")
    engine = create_async_engine(fixed_url, echo=False)
else:
    engine = create_async_engine(settings.DATABASE_URL, echo=False)

AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

# Dependency for getting database session
async def get_db():
    """Dependency for getting database session"""
    async with AsyncSessionLocal() as session:
        yield session

# ==================== MODELS ====================

class Alert(Base):
    """Alert model for system alerts"""
    __tablename__ = "alerts"
    
    id = Column(Integer, primary_key=True, index=True)
    alert_type = Column(String, nullable=False)
    level = Column(String, default="medium")  # low, medium, high, critical
    message = Column(Text, nullable=False)
    camera_id = Column(String, ForeignKey("cameras.camera_id"))
    acknowledged = Column(Boolean, default=False)
    acknowledged_by = Column(String)  # User who acknowledged
    timestamp = Column(DateTime(timezone=True), server_default=func.now())
    resolved = Column(Boolean, default=False)
    resolved_at = Column(DateTime(timezone=True))
    metadata_json = Column(Text)  # JSON string for additional data

class Detection(Base):
    """Detection model for AI detection events"""
    __tablename__ = "detections"
    
    id = Column(Integer, primary_key=True, index=True)
    camera_id = Column(String, ForeignKey("cameras.camera_id"))
    object_type = Column(String, nullable=False)
    confidence = Column(Float, nullable=False)
    x_min = Column(Integer)
    y_min = Column(Integer)
    x_max = Column(Integer)
    y_max = Column(Integer)
    timestamp = Column(DateTime(timezone=True), server_default=func.now())
    image_path = Column(String)  # Path to saved detection image

class ParkingZone(Base):
    """Parking zone model for defining parking areas"""
    __tablename__ = "parking_zones"
    
    id = Column(Integer, primary_key=True, index=True)
    zone_id = Column(String, unique=True, index=True, nullable=False)
    name = Column(String, nullable=False)
    polygon_points = Column(Text, nullable=False)  # JSON string of polygon coordinates
    capacity = Column(Integer, nullable=False)
    zone_type = Column(String, default="cars")  # cars, motorcycles, trucks
    enabled = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

class ParkingEvent(Base):
    """Parking event model for tracking occupancy"""
    __tablename__ = "parking_events"
    
    id = Column(Integer, primary_key=True, index=True)
    zone_id = Column(String, ForeignKey("parking_zones.zone_id"))
    occupied = Column(Boolean, nullable=False)
    vehicle_count = Column(Integer, default=0)
    timestamp = Column(DateTime(timezone=True), server_default=func.now())
    duration = Column(Integer)  # Duration in seconds

class ChatHistory(Base):
    """Chat history model for storing chatbot conversations"""
    __tablename__ = "chat_history"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)  # Make nullable for testing
    message = Column(Text, nullable=False)
    response = Column(Text)
    timestamp = Column(DateTime(timezone=True), server_default=func.now())
    intent = Column(String)  # Detected intent
    entities = Column(Text)  # JSON string of extracted entities

class SystemLog(Base):
    """System log model for tracking system events"""
    __tablename__ = "system_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    level = Column(String, nullable=False)  # INFO, WARNING, ERROR, CRITICAL
    message = Column(Text, nullable=False)
    module = Column(String)  # Which module generated the log
    timestamp = Column(DateTime(timezone=True), server_default=func.now())
    metadata_json = Column(Text)  # JSON string for additional context

# ==================== UTILITY FUNCTIONS ====================

async def init_db():
    """Initialize database tables"""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

async def close_db():
    """Close database connection"""
    await engine.dispose()