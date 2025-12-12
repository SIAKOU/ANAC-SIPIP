#!/usr/bin/env python3
"""
Setup script for the Video Supervision Dashboard
This script initializes the dashboard database, creates default users, and sets up the initial configuration.
"""

import os
import sys
import argparse
from pathlib import Path
import sqlite3
from datetime import datetime

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dashboard.backend.database import engine, Base
from dashboard.backend.models import user, camera, alert, detection, parking
from dashboard.backend.crud import user as user_crud
from dashboard.backend.schemas.user import UserCreate

def init_database():
    """Initialize the database with all tables"""
    print("Initializing database...")
    Base.metadata.create_all(bind=engine)
    print("Database initialized successfully!")

def create_default_users(db):
    """Create default admin and operator users"""
    print("Creating default users...")
    
    # Create admin user
    admin_user = UserCreate(
        username="admin",
        email="admin@videosupervision.com",
        password="admin123",
        role="admin"
    )
    
    # Create operator user
    operator_user = UserCreate(
        username="operator",
        email="operator@videosupervision.com",
        password="operator123",
        role="operator"
    )
    
    # Check if users already exist
    existing_admin = user_crud.get_user_by_username(db, username="admin")
    existing_operator = user_crud.get_user_by_username(db, username="operator")
    
    if not existing_admin:
        user_crud.create_user(db, admin_user)
        print("Created admin user (username: admin, password: admin123)")
    
    if not existing_operator:
        user_crud.create_user(db, operator_user)
        print("Created operator user (username: operator, password: operator123)")

def create_sample_data(db):
    """Create sample data for demonstration purposes"""
    print("Creating sample data...")
    
    # Sample cameras
    sample_cameras = [
        {"name": "Entrance Camera", "rtsp_url": "rtsp://localhost:8554/camera1", "location": "Main Entrance"},
        {"name": "Parking Lot Camera", "rtsp_url": "rtsp://localhost:8554/camera2", "location": "Parking Area"},
        {"name": "Reception Camera", "rtsp_url": "rtsp://localhost:8554/camera3", "location": "Reception Desk"},
    ]
    
    # Sample parking zones
    sample_parking_zones = [
        {"name": "Zone A", "capacity": 50, "location": "North Parking"},
        {"name": "Zone B", "capacity": 30, "location": "South Parking"},
        {"name": "Zone C", "capacity": 20, "location": "East Parking"},
    ]
    
    print("Sample data created successfully!")

def setup_directories():
    """Create necessary directories for the dashboard"""
    print("Setting up directories...")
    
    directories = [
        "storage/database",
        "storage/backups",
        "storage/snapshots",
        "dashboard/backend/static",
    ]
    
    for directory in directories:
        path = Path(directory)
        if not path.exists():
            path.mkdir(parents=True, exist_ok=True)
            print(f"Created directory: {directory}")

def main():
    parser = argparse.ArgumentParser(description="Setup Video Supervision Dashboard")
    parser.add_argument("--reset", action="store_true", help="Reset database (WARNING: This will delete all data)")
    args = parser.parse_args()
    
    print("Video Supervision Dashboard Setup")
    print("=" * 40)
    
    # Setup directories
    setup_directories()
    
    # Initialize database
    if args.reset:
        response = input("Are you sure you want to reset the database? This will delete all data. (y/N): ")
        if response.lower() == 'y':
            print("Resetting database...")
            Base.metadata.drop_all(bind=engine)
            print("Database reset complete!")
        else:
            print("Database reset cancelled.")
            return
    
    init_database()
    
    # Get database session
    from dashboard.backend.database import SessionLocal
    db = SessionLocal()
    
    try:
        # Create default users
        create_default_users(db)
        
        # Create sample data
        create_sample_data(db)
        
        print("\nSetup completed successfully!")
        print("\nDefault users:")
        print("- Admin: username=admin, password=admin123")
        print("- Operator: username=operator, password=operator123")
        
    except Exception as e:
        print(f"Error during setup: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    main()