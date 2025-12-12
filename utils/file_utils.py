"""
File Utilities Module
=====================

Provides file handling utilities for the system.
"""

import os
import hashlib
import shutil
from pathlib import Path
from typing import Optional, Union
import json
import pickle

def ensure_dir(path: Union[str, Path]) -> Path:
    """
    Ensure directory exists, create if not.
    
    Args:
        path: Directory path
        
    Returns:
        Path object of the directory
    """
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    return path

def safe_write(path: Union[str, Path], data: Union[str, bytes], mode: str = 'w', encoding: str = 'utf-8') -> bool:
    """
    Safely write data to file with error handling.
    
    Args:
        path: File path
        data: Data to write
        mode: Write mode ('w' for text, 'wb' for binary)
        encoding: File encoding for text mode
        
    Returns:
        True if successful, False otherwise
    """
    try:
        path = Path(path)
        ensure_dir(path.parent)
        
        if 'b' in mode:
            with open(path, mode) as f:
                f.write(data)
        else:
            with open(path, mode, encoding=encoding) as f:
                f.write(data)
        return True
    except Exception as e:
        print(f"Error writing to {path}: {e}")
        return False

def safe_read(path: Union[str, Path], mode: str = 'r', encoding: str = 'utf-8') -> Optional[Union[str, bytes]]:
    """
    Safely read data from file with error handling.
    
    Args:
        path: File path
        mode: Read mode ('r' for text, 'rb' for binary)
        encoding: File encoding for text mode
        
    Returns:
        File content or None if error
    """
    try:
        path = Path(path)
        if not path.exists():
            return None
            
        if 'b' in mode:
            with open(path, mode) as f:
                return f.read()
        else:
            with open(path, mode, encoding=encoding) as f:
                return f.read()
    except Exception as e:
        print(f"Error reading from {path}: {e}")
        return None

def get_file_hash(path: Union[str, Path], algorithm: str = 'sha256') -> Optional[str]:
    """
    Calculate file hash.
    
    Args:
        path: File path
        algorithm: Hash algorithm
        
    Returns:
        Hash string or None if error
    """
    try:
        path = Path(path)
        if not path.exists():
            return None
            
        hash_obj = hashlib.new(algorithm)
        with open(path, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_obj.update(chunk)
        return hash_obj.hexdigest()
    except Exception as e:
        print(f"Error calculating hash for {path}: {e}")
        return None

def rotate_files(pattern: str, max_files: int = 5) -> None:
    """
    Rotate files matching pattern (e.g., log files).
    
    Args:
        pattern: File pattern (e.g., "logs/app.log.*")
        max_files: Maximum number of files to keep
    """
    try:
        files = sorted(Path().glob(pattern))
        if len(files) > max_files:
            for file in files[max_files:]:
                file.unlink()
    except Exception as e:
        print(f"Error rotating files for pattern {pattern}: {e}")

def sanitize_filename(filename: str) -> str:
    """
    Sanitize filename by removing invalid characters.
    
    Args:
        filename: Original filename
        
    Returns:
        Sanitized filename
    """
    # Remove invalid characters for most filesystems
    invalid_chars = '<>:"/\\|?*\0'
    for char in invalid_chars:
        filename = filename.replace(char, '_')
    
    # Limit length (255 is safe for most filesystems)
    if len(filename) > 255:
        name, ext = os.path.splitext(filename)
        filename = name[:255-len(ext)] + ext
    
    return filename