"""
Format Utilities Module
=======================

Provides formatting utilities for the system.
"""

from typing import List, Any, Union
from datetime import datetime, timedelta
import math

def format_bytes(bytes_value: Union[int, float]) -> str:
    """
    Format bytes to human readable format.
    
    Args:
        bytes_value: Number of bytes
        
    Returns:
        Formatted string (e.g., "1.5 KB")
    """
    if bytes_value == 0:
        return "0 B"
        
    size_names = ["B", "KB", "MB", "GB", "TB"]
    i = int(math.floor(math.log(bytes_value, 1024)))
    p = math.pow(1024, i)
    s = round(bytes_value / p, 2)
    return f"{s} {size_names[i]}"

def format_duration(seconds: Union[int, float]) -> str:
    """
    Format duration in seconds to human readable format.
    
    Args:
        seconds: Duration in seconds
        
    Returns:
        Formatted string (e.g., "1h 30m 45s")
    """
    if seconds < 0:
        return "0s"
        
    days = int(seconds // 86400)
    hours = int((seconds % 86400) // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    
    parts = []
    if days > 0:
        parts.append(f"{days}d")
    if hours > 0:
        parts.append(f"{hours}h")
    if minutes > 0:
        parts.append(f"{minutes}m")
    if secs > 0 or not parts:
        parts.append(f"{secs}s")
        
    return " ".join(parts)

def format_datetime(timestamp: Union[int, float, datetime], format_str: str = "%Y-%m-%d %H:%M:%S") -> str:
    """
    Format timestamp to readable date/time string.
    
    Args:
        timestamp: Unix timestamp or datetime object
        format_str: Format string
        
    Returns:
        Formatted datetime string
    """
    if isinstance(timestamp, (int, float)):
        dt = datetime.fromtimestamp(timestamp)
    else:
        dt = timestamp
        
    return dt.strftime(format_str)

def print_table(data: List[List[Any]], headers: List[str] = None, column_width: int = 15) -> None:
    """
    Print data as a formatted table.
    
    Args:
        data: 2D list of data rows
        headers: Column headers
        column_width: Width of each column
    """
    # Calculate column widths based on content
    all_data = data[:]
    if headers:
        all_data.insert(0, headers)
        
    col_widths = []
    for col_idx in range(len(all_data[0])):
        max_width = column_width
        for row in all_data:
            if col_idx < len(row):
                cell_width = len(str(row[col_idx]))
                max_width = max(max_width, cell_width)
        col_widths.append(min(max_width, 30))  # Cap at 30 chars
    
    # Print separator line
    def print_separator():
        line = "+" + "+".join("-" * (width + 2) for width in col_widths) + "+"
        print(line)
    
    # Print header
    print_separator()
    if headers:
        header_row = "|"
        for i, header in enumerate(headers):
            header_str = str(header)[:col_widths[i]]
            header_row += f" {header_str:<{col_widths[i]}} |"
        print(header_row)
        print_separator()
    
    # Print data rows
    for row in data:
        data_row = "|"
        for i, cell in enumerate(row):
            cell_str = str(cell)[:col_widths[i]]
            data_row += f" {cell_str:<{col_widths[i]}} |"
        print(data_row)
    
    print_separator()

def human_readable_list(items: List[str], conjunction: str = "and") -> str:
    """
    Format a list of items into a human-readable string.
    
    Args:
        items: List of items
        conjunction: Conjunction word (and/or)
        
    Returns:
        Formatted string (e.g., "item1, item2 and item3")
    """
    if not items:
        return ""
    elif len(items) == 1:
        return items[0]
    elif len(items) == 2:
        return f"{items[0]} {conjunction} {items[1]}"
    else:
        return f"{', '.join(items[:-1])} {conjunction} {items[-1]}"