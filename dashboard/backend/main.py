"""
FastAPI Backend for Video Supervision Dashboard
================================================

Main entry point for the FastAPI backend that serves the video supervision dashboard.
Handles API routes, database connections, and real-time WebSocket communications.

Features:
- REST API for system management
- WebSocket for real-time updates
- Authentication and authorization
- Database integration
"""

import os
import sys
from pathlib import Path
from contextlib import asynccontextmanager
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import logging

# Handle package context for direct execution
if __name__ == "__main__" and __package__ is None:
    # Add project root to sys.path for direct execution
    current_dir = Path(__file__).parent.resolve()
    project_root = current_dir.parent.parent
    sys.path.insert(0, str(project_root))

# Global variables for database and settings
app = None
settings = None

# Import unified configuration
# Ensure we can import from the project root
import sys
from pathlib import Path

# Add project root to sys.path if not already there
current_dir = Path(__file__).parent
project_root = current_dir.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

# Try to import configuration
try:
    from config_adapter import get_unified_config
    unified_config = get_unified_config()
    settings = unified_config.get_dashboard_settings()
except ImportError:
    # Fallback to direct import
    try:
        from dashboard.backend.config import Settings
        settings = Settings()
    except ImportError as e:
        print(f"Failed to import configuration: {e}")
        sys.exit(1)

# Simplified direct imports
# Use absolute imports for better compatibility
from dashboard.backend.database import engine, Base
from dashboard.backend.auth.security import create_access_token
from dashboard.backend.utils.logger import setup_logger

# Import API routers
from dashboard.api.v1 import (
    auth, cameras, alerts, detections, 
    parking, system, websocket, users, 
    recordings, statistics, reports, chatbot,
    streams
)
# Setup logging with the correct parameters
try:
    logger = setup_logger("dashboard_backend", settings.LOG_FILE)
except Exception:
    # Fallback if logger setup fails
    logger = logging.getLogger("dashboard_backend")
    logger.setLevel(settings.LOG_LEVEL)
    handler = logging.StreamHandler()
    formatter = logging.Formatter('%(asctime)s %(levelname)s %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)

# Lifespan manager for application startup and shutdown
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Handle application startup and shutdown events"""
    # Startup
    logger.info("Starting Video Supervision Dashboard Backend")
    
    # Create database tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    logger.info("Database initialized")
    logger.info(f"API Documentation available at http://localhost:{settings.API_PORT}/api/docs")
    
    yield
    
    # Shutdown
    logger.info("Shutting down Video Supervision Dashboard Backend")
    await engine.dispose()

# Global variables
app = FastAPI(
    title="Video Supervision System API",
    description="REST API for the Video Supervision System with AI-powered detection",
    version="2.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
    lifespan=lifespan
)

# CORS middleware - Allow all origins for development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins for development
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"]
)

# Mount static files
static_dir = Path(__file__).parent / "static"
static_dir.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

# Include API routers
api_prefix = "/api/v1"

app.include_router(auth.router, prefix=api_prefix, tags=["Authentication"])
app.include_router(cameras.router, prefix=api_prefix, tags=["Cameras"])
app.include_router(alerts.router, prefix=api_prefix, tags=["Alerts"])
app.include_router(detections.router, prefix=api_prefix, tags=["Detections"])
app.include_router(parking.router, prefix=api_prefix, tags=["Parking"])
app.include_router(system.router, prefix=api_prefix, tags=["System"])
app.include_router(websocket.router, prefix=api_prefix, tags=["WebSocket"])
app.include_router(users.router, prefix=api_prefix, tags=["Users"])
app.include_router(recordings.router, prefix=api_prefix, tags=["Recordings"])
app.include_router(statistics.router, prefix=api_prefix, tags=["Statistics"])
app.include_router(reports.router, prefix=api_prefix, tags=["Reports"])
app.include_router(chatbot.router, prefix=api_prefix, tags=["Chatbot"])
app.include_router(streams.router, prefix=api_prefix, tags=["Streams"])

@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "Video Supervision System API",
        "version": "2.0.0",
        "docs": "/api/docs",
        "redoc": "/api/redoc"
    }

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "dashboard-backend",
        "timestamp": __import__('datetime').datetime.utcnow().isoformat()
    }

# Only run uvicorn when this script is executed directly (not imported)
if __name__ == "__main__" and __spec__ is None:
    # Ensure we're running from the correct directory
    os.chdir(Path(__file__).parent.parent.parent)
    
    uvicorn.run(
        "dashboard.backend.main:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=settings.ENVIRONMENT == "development",
        log_level=settings.LOG_LEVEL.lower()
    )
elif __name__ == "__main__":
    # Alternative way to run when direct execution fails
    os.chdir(Path(__file__).parent.parent.parent)
    
    # Set environment variables for uvicorn
    os.environ.setdefault('UVICORN_HOST', settings.API_HOST)
    os.environ.setdefault('UVICORN_PORT', str(settings.API_PORT))
    
    # Run uvicorn with module syntax to avoid relative import issues
    uvicorn.run(
        "dashboard.backend.main:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=settings.ENVIRONMENT == "development",
        log_level=settings.LOG_LEVEL.lower()
    )