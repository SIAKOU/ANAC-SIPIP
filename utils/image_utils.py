"""
Image Utilities Module
======================

Provides image processing utilities for the system.
"""

import cv2
import numpy as np
from typing import Tuple, List, Optional, Union
from PIL import Image, ImageDraw, ImageFont
import io

def resize_image(image: np.ndarray, width: int, height: int, keep_aspect: bool = True) -> np.ndarray:
    """
    Resize image with optional aspect ratio preservation.
    
    Args:
        image: Input image (numpy array)
        width: Target width
        height: Target height
        keep_aspect: Whether to preserve aspect ratio
        
    Returns:
        Resized image
    """
    if keep_aspect:
        # Calculate aspect ratio
        h, w = image.shape[:2]
        aspect_ratio = w / h
        
        # Determine new dimensions
        if width / height > aspect_ratio:
            new_width = int(height * aspect_ratio)
            new_height = height
        else:
            new_width = width
            new_height = int(width / aspect_ratio)
            
        # Resize image
        resized = cv2.resize(image, (new_width, new_height))
        
        # Create canvas and place image in center
        canvas = np.zeros((height, width, 3), dtype=image.dtype)
        y_offset = (height - new_height) // 2
        x_offset = (width - new_width) // 2
        canvas[y_offset:y_offset+new_height, x_offset:x_offset+new_width] = resized
        
        return canvas
    else:
        return cv2.resize(image, (width, height))

def save_image(image: np.ndarray, path: str, quality: int = 95) -> bool:
    """
    Save image to file.
    
    Args:
        image: Image to save
        path: Output path
        quality: JPEG quality (1-100)
        
    Returns:
        True if successful, False otherwise
    """
    try:
        # Handle different image formats
        if path.lower().endswith('.jpg') or path.lower().endswith('.jpeg'):
            cv2.imwrite(path, image, [cv2.IMWRITE_JPEG_QUALITY, quality])
        elif path.lower().endswith('.png'):
            cv2.imwrite(path, image, [cv2.IMWRITE_PNG_COMPRESSION, 9 - (quality // 10)])
        else:
            cv2.imwrite(path, image)
        return True
    except Exception as e:
        print(f"Error saving image to {path}: {e}")
        return False

def load_image(path: str) -> Optional[np.ndarray]:
    """
    Load image from file.
    
    Args:
        path: Image file path
        
    Returns:
        Loaded image or None if error
    """
    try:
        image = cv2.imread(path)
        if image is None:
            print(f"Could not load image from {path}")
            return None
        return image
    except Exception as e:
        print(f"Error loading image from {path}: {e}")
        return None

def extract_frames(video_path: str, interval: float = 1.0) -> List[np.ndarray]:
    """
    Extract frames from video at specified intervals.
    
    Args:
        video_path: Path to video file
        interval: Time interval between frames in seconds
        
    Returns:
        List of extracted frames
    """
    frames = []
    try:
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            print(f"Could not open video {video_path}")
            return frames
            
        fps = cap.get(cv2.CAP_PROP_FPS)
        frame_interval = int(fps * interval)
        frame_count = 0
        
        while True:
            ret, frame = cap.read()
            if not ret:
                break
                
            if frame_count % frame_interval == 0:
                frames.append(frame)
                
            frame_count += 1
            
        cap.release()
    except Exception as e:
        print(f"Error extracting frames from {video_path}: {e}")
        
    return frames

def draw_bounding_box(image: np.ndarray, bbox: List[float], color: Tuple[int, int, int] = (0, 255, 0), thickness: int = 2) -> np.ndarray:
    """
    Draw bounding box on image.
    
    Args:
        image: Input image
        bbox: Bounding box [x1, y1, x2, y2] in pixel coordinates
        color: Box color (B, G, R)
        thickness: Line thickness
        
    Returns:
        Image with bounding box
    """
    x1, y1, x2, y2 = map(int, bbox)
    return cv2.rectangle(image.copy(), (x1, y1), (x2, y2), color, thickness)

def draw_text_with_background(image: np.ndarray, text: str, position: Tuple[int, int], 
                             font_scale: float = 0.6, color: Tuple[int, int, int] = (255, 255, 255),
                             bg_color: Tuple[int, int, int] = (0, 0, 0), thickness: int = 1) -> np.ndarray:
    """
    Draw text with background rectangle.
    
    Args:
        image: Input image
        text: Text to draw
        position: Text position (x, y)
        font_scale: Font scale
        color: Text color (B, G, R)
        bg_color: Background color (B, G, R)
        thickness: Text thickness
        
    Returns:
        Image with text
    """
    image_copy = image.copy()
    x, y = position
    
    # Get text size
    (text_width, text_height), baseline = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, font_scale, thickness)
    
    # Draw background rectangle
    cv2.rectangle(image_copy, (x, y - text_height - baseline), 
                  (x + text_width, y + baseline), bg_color, -1)
    
    # Draw text
    cv2.putText(image_copy, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, font_scale, color, thickness)
    
    return image_copy