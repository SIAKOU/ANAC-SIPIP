"""
Validation Utilities Module
===========================

Provides data validation utilities for the system.
"""

import re
from typing import Any, Dict, Optional, Type, TypeVar
from dataclasses import asdict, fields
from urllib.parse import urlparse

T = TypeVar('T')

def validate_email(email: str) -> bool:
    """
    Validate email address format.
    
    Args:
        email: Email address to validate
        
    Returns:
        True if valid, False otherwise
    """
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None

def validate_url(url: str) -> bool:
    """
    Validate URL format.
    
    Args:
        url: URL to validate
        
    Returns:
        True if valid, False otherwise
    """
    try:
        result = urlparse(url)
        return all([result.scheme, result.netloc])
    except Exception:
        return False

def validate_ip(ip: str) -> bool:
    """
    Validate IP address format (IPv4).
    
    Args:
        ip: IP address to validate
        
    Returns:
        True if valid, False otherwise
    """
    pattern = r'^(\d{1,3}\.){3}\d{1,3}$'
    if not re.match(pattern, ip):
        return False
    
    # Check each octet is between 0-255
    octets = ip.split('.')
    return all(0 <= int(octet) <= 255 for octet in octets)

def dict_to_dataclass(data: Dict[str, Any], cls: Type[T]) -> T:
    """
    Convert dictionary to dataclass instance.
    
    Args:
        data: Dictionary data
        cls: Dataclass type
        
    Returns:
        Dataclass instance
    """
    # Filter data to only include fields that exist in the dataclass
    field_names = {field.name for field in fields(cls)}
    filtered_data = {k: v for k, v in data.items() if k in field_names}
    
    return cls(**filtered_data)

def dataclass_to_dict(instance: Any) -> Dict[str, Any]:
    """
    Convert dataclass instance to dictionary.
    
    Args:
        instance: Dataclass instance
        
    Returns:
        Dictionary representation
    """
    return asdict(instance)