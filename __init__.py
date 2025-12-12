"""
Video Supervision System - Système de supervision vidéo intelligent
===============================================================

Un système complet pour :
- Détection d'humains sans gilets de sécurité
- Gestion de parking intelligente
- Supervision vidéo en temps réel
- Industrialisation des flux vidéo

Modules :
- core : Configuration et orchestration principale
- video : Gestion des flux vidéo et caméras
- detection : Détection IA et analyse
- parking : Gestion intelligente du parking
- dashboard : Interface web et API
- utils : Fonctions utilitaires
"""

__version__ = "2.0.0"
__author__ = "Video Supervision System Team"
__license__ = "MIT"
__email__ = "contact@videosupervision.com"

# Import des composants principaux
try:
    from .core.config import get_config, ConfigManager, CameraConfig
    from .core.main import VideoSupervisionSystem
    from .core.utils import MetricsCollector
    from .utils import setup_logging, get_logger
except ImportError as e:
    print(f"Import error: {e}")
    print("Make sure all dependencies are installed")
# Exposition des API principales
__all__ = [
    # Core
    'VideoSupervisionSystem',
    'get_config',
    'ConfigManager',
    'CameraConfig',
    
    # Utils
    'setup_logging',
    'get_logger',
    'MetricsCollector',
]

# Message de bienvenue
WELCOME_MESSAGE = f"""
╔══════════════════════════════════════════════════════════╗
║        VIDEO SUPERVISION SYSTEM v{__version__}              ║
║               Système de Supervision Intelligente        ║
╠══════════════════════════════════════════════════════════╣
║  🎯 Détection IA • 🅿️ Gestion Parking • 📹 Flux Temps Réel  ║
║  👥 Humains sans gilets • 🚗 Occupation parking          ║
║  🔧 Industrialisation • 📊 Dashboard                     ║
╚══════════════════════════════════════════════════════════╝

Pour démarrer :
    from videosupervision import VideoSupervisionSystem
    system = VideoSupervisionSystem()
    system.start()

Documentation : https://github.com/videosupervision/docs
Support : {__email__}
"""

def show_welcome():
    """Affiche le message de bienvenue"""
    print(WELCOME_MESSAGE)

# Initialisation au chargement du package
if __name__ != "__main__":
    # Configurer le logging par défaut
    import logging
    logging.getLogger(__name__).addHandler(logging.NullHandler())