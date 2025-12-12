from typing import Optional
import re

def validate_email(email: str) -> bool:
    """Validate email format"""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None

def validate_username(username: str) -> bool:
    """Validate username format"""
    # Username should be 3-20 characters, alphanumeric and underscores only
    pattern = r'^[a-zA-Z0-9_]{3,20}$'
    return re.match(pattern, username) is not None

def validate_password(password: str) -> bool:
    """Validate password strength"""
    # Password should be at least 8 characters with at least one uppercase, one lowercase, and one digit
    if len(password) < 8:
        return False
    
    has_upper = any(c.isupper() for c in password)
    has_lower = any(c.islower() for c in password)
    has_digit = any(c.isdigit() for c in password)
    
    return has_upper and has_lower and has_digit

def validate_rtsp_url(url: str) -> bool:
    """Validate RTSP URL format"""
    pattern = r'^rtsp://[^\s]+$'
    return re.match(pattern, url) is not None

def validate_camera_name(name: str) -> bool:
    """Validate camera name"""
    # Camera name should be 1-50 characters
    return 1 <= len(name) <= 50

def validate_coordinates(latitude: float, longitude: float) -> bool:
    """Validate GPS coordinates"""
    return -90 <= latitude <= 90 and -180 <= longitude <= 180