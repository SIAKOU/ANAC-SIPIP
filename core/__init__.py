# Package: core

"""
Core Package - Cœur du système de supervision vidéo
================================================

Contient les composants centraux :
- Configuration et gestion des paramètres
- Orchestration principale du système
- Gestion des erreurs et logging
- Interfaces et API principales
"""

from .config import (
    get_config,
    ConfigManager,
    CameraConfig,
    DetectionConfig,
    ParkingConfig,
    VideoProcessingConfig,
    AlertConfig,
    AIConfig,
    SystemConfig,
    CameraType,
    AlertLevel,
    DetectionModel
)

from .main import VideoSupervisionSystem

# Exposition des API
__all__ = [
    # Classes principales
    'VideoSupervisionSystem',
    
    # Configuration
    'get_config',
    'ConfigManager',
    'CameraConfig',
    'DetectionConfig',
    'ParkingConfig',
    'VideoProcessingConfig',
    'AlertConfig',
    'AIConfig',
    'SystemConfig',
    
    # Enums
    'CameraType',
    'AlertLevel',
    'DetectionModel',
]

# Version du module core
__version__ = "1.0.0"

# Initialisation
def init_core(config_dir: str = "./config"):
    """
    Initialise le module core avec la configuration
    
    Args:
        config_dir: Répertoire de configuration
        
    Returns:
        Instance de ConfigManager
    """
    return get_config(config_dir)