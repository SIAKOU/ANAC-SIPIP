"""
Logging Utilities Module
========================

Provides logging setup and utility functions for the system.
"""

import logging
import os
import sys
from pathlib import Path
from typing import Optional
import traceback
from functools import wraps

# Custom exceptions
class AppError(Exception):
    """Base application error"""
    pass

class ConfigError(AppError):
    """Configuration error"""
    pass

class CameraError(AppError):
    """Camera-related error"""
    pass

class DetectionError(AppError):
    """Detection-related error"""
    pass

class VideoStreamError(AppError):
    """Video stream error"""
    pass

# Color formatter for console output
class ColorFormatter(logging.Formatter):
    """Custom formatter with colors for console output"""
    
    # ANSI color codes
    COLORS = {
        'DEBUG': '\033[36m',    # Cyan
        'INFO': '\033[32m',     # Green
        'WARNING': '\033[33m',  # Yellow
        'ERROR': '\033[31m',    # Red
        'CRITICAL': '\033[35m', # Magenta
    }
    RESET = '\033[0m'
    
    def format(self, record):
        # Add color to levelname
        if record.levelname in self.COLORS:
            record.levelname = f"{self.COLORS[record.levelname]}{record.levelname}{self.RESET}"
        
        return super().format(record)

# Global logger storage
_loggers = {}

def get_logger(name: str) -> logging.Logger:
    """
    Get a logger with the specified name.
    
    Args:
        name: Logger name
        
    Returns:
        Logger instance
    """
    if name in _loggers:
        return _loggers[name]
    
    logger = logging.getLogger(name)
    _loggers[name] = logger
    return logger

def setup_logging(
    log_dir: str = "logs",
    log_level: int = logging.INFO,
    console_output: bool = True,
    file_output: bool = True,
    colored_output: bool = True
) -> None:
    """
    Setup logging configuration.
    
    Args:
        log_dir: Directory for log files
        log_level: Logging level
        console_output: Enable console output
        file_output: Enable file output
        colored_output: Enable colored console output
    """
    # Create log directory
    Path(log_dir).mkdir(exist_ok=True)
    
    # Clear existing handlers
    logging.getLogger().handlers.clear()
    
    # Setup formatters
    file_formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(funcName)s() - %(message)s'
    )
    
    console_formatter = file_formatter
    if colored_output:
        console_formatter = ColorFormatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
    
    # Setup handlers
    handlers = []
    
    if file_output:
        # File handler
        file_handler = logging.FileHandler(
            Path(log_dir) / "app.log",
            encoding='utf-8'
        )
        file_handler.setLevel(log_level)
        file_handler.setFormatter(file_formatter)
        handlers.append(file_handler)
    
    if console_output:
        # Console handler
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(log_level)
        console_handler.setFormatter(console_formatter)
        handlers.append(console_handler)
    
    # Configure root logger
    logging.basicConfig(
        level=log_level,
        handlers=handlers,
        force=True
    )

def error_handler(default_return=None, log_errors=True):
    """
    Decorator for handling exceptions in functions.
    
    Args:
        default_return: Value to return if an exception occurs
        log_errors: Whether to log errors
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                if log_errors:
                    logger = get_logger(func.__module__)
                    logger.error(f"Error in {func.__name__}: {str(e)}")
                    logger.debug(traceback.format_exc())
                return default_return
        return wrapper
    return decorator

def retry_on_error(max_retries: int = 3, delay: float = 1.0, exceptions=(Exception,)):
    """
    Decorator to retry a function on exception.
    
    Args:
        max_retries: Maximum number of retries
        delay: Delay between retries in seconds
        exceptions: Tuple of exceptions to catch
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None
            
            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt < max_retries:
                        logger = get_logger(func.__module__)
                        logger.warning(
                            f"Attempt {attempt + 1}/{max_retries + 1} failed for {func.__name__}: {e}. "
                            f"Retrying in {delay}s..."
                        )
                        import time
                        time.sleep(delay)
                    else:
                        logger = get_logger(func.__module__)
                        logger.error(
                            f"All {max_retries + 1} attempts failed for {func.__name__}: {e}"
                        )
                        raise last_exception
            
            # This should never be reached
            raise last_exception
        return wrapper
    return decorator

# Initialize default logging
setup_logging()