"""
Utils Package - Fonctions utilitaires système
==========================================

Contient les utilitaires pour :
- Logging et gestion des erreurs
- Traitement d'images et vidéo
- Validation et conversion
- Monitoring système
- Gestion des fichiers
- Divers utilitaires
"""

from .logging_utils import (
    setup_logging,
    get_logger,
    ColorFormatter,
    AppError,
    ConfigError,
    CameraError,
    DetectionError,
    VideoStreamError,
    error_handler,
    retry_on_error
)

from .file_utils import (
    ensure_dir,
    safe_write,
    safe_read,
    get_file_hash,
    rotate_files,
    sanitize_filename
)

from .image_utils import (
    resize_image,
    save_image,
    load_image,
    extract_frames,
    draw_bounding_box,
    draw_text_with_background
)

from .validation_utils import (
    validate_email,
    validate_url,
    validate_ip,
    dict_to_dataclass,
    dataclass_to_dict
)

from .format_utils import (
    format_bytes,
    format_duration,
    format_datetime,
    print_table,
    human_readable_list
)

from .monitoring_utils import (
    SystemMonitor,
    HealthChecker,
    MetricsCollector
)

from .misc_utils import (
    generate_id,
    time_execution,
    batch_process,
    calculate_iou,
    get_class_name
)

# Exposition des API
__all__ = [
    # Logging
    'setup_logging',
    'get_logger',
    'ColorFormatter',
    
    # Gestion des erreurs
    'AppError',
    'ConfigError',
    'CameraError',
    'DetectionError',
    'VideoStreamError',
    'error_handler',
    'retry_on_error',
    
    # Fichiers
    'ensure_dir',
    'safe_write',
    'safe_read',
    'get_file_hash',
    'rotate_files',
    'sanitize_filename',
    
    # Images
    'resize_image',
    'save_image',
    'load_image',
    'extract_frames',
    'draw_bounding_box',
    'draw_text_with_background',
    
    # Validation
    'validate_email',
    'validate_url',
    'validate_ip',
    'dict_to_dataclass',
    'dataclass_to_dict',
    
    # Formatage
    'format_bytes',
    'format_duration',
    'format_datetime',
    'print_table',
    'human_readable_list',
    
    # Monitoring
    'SystemMonitor',
    'HealthChecker',
    'MetricsCollector',
    
    # Divers
    'generate_id',
    'time_execution',
    'batch_process',
    'calculate_iou',
    'get_class_name',
]

# Version du module utils
__version__ = "1.0.0"

# Classes utilitaires additionnelles
class Singleton(type):
    """
    Metaclass pour implémenter le pattern Singleton
    
    Usage:
        class MyClass(metaclass=Singleton):
            pass
    """
    _instances = {}
    
    def __call__(cls, *args, **kwargs):
        if cls not in cls._instances:
            cls._instances[cls] = super(Singleton, cls).__call__(*args, **kwargs)
        return cls._instances[cls]

class Timer:
    """
    Chronomètre pour mesurer le temps d'exécution
    
    Usage:
        with Timer("My operation"):
            # code à mesurer
    """
    
    def __init__(self, name: str = "Operation"):
        self.name = name
        self.start_time = None
    
    def __enter__(self):
        self.start_time = time.time()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        elapsed = time.time() - self.start_time
        logger = get_logger("timer")
        logger.debug(f"{self.name} terminé en {elapsed:.3f}s")
    
    def start(self):
        """Démarre le timer"""
        self.start_time = time.time()
    
    def stop(self) -> float:
        """
        Arrête le timer et retourne le temps écoulé
        
        Returns:
            Temps écoulé en secondes
        """
        if self.start_time is None:
            raise ValueError("Timer non démarré")
        
        elapsed = time.time() - self.start_time
        self.start_time = None
        return elapsed

# Fonctions utilitaires exportées supplémentaires
import time

def benchmark(func: callable, *args, **kwargs) -> dict:
    """
    Benchmark une fonction
    
    Args:
        func: Fonction à benchmarker
        *args: Arguments de la fonction
        **kwargs: Arguments nommés de la fonction
        
    Returns:
        Résultats du benchmark
    """
    import timeit
    
    # Temps d'exécution
    start = time.time()
    result = func(*args, **kwargs)
    elapsed = time.time() - start
    
    # Benchmark plus précis
    timer = timeit.Timer(lambda: func(*args, **kwargs))
    runs = 3
    times = timer.repeat(repeat=runs, number=1)
    
    return {
        'result': result,
        'elapsed': elapsed,
        'benchmark': {
            'runs': runs,
            'times': times,
            'average': sum(times) / len(times),
            'min': min(times),
            'max': max(times)
        }
    }

def memory_usage(func: callable, *args, **kwargs) -> dict:
    """
    Mesure l'utilisation mémoire d'une fonction
    
    Args:
        func: Fonction à mesurer
        *args: Arguments de la fonction
        **kwargs: Arguments nommés de la fonction
        
    Returns:
        Utilisation mémoire
    """
    import tracemalloc
    
    # Démarrer le tracking mémoire
    tracemalloc.start()
    
    # Exécuter la fonction
    result = func(*args, **kwargs)
    
    # Obtenir les statistiques mémoire
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    
    return {
        'result': result,
        'memory': {
            'current_bytes': current,
            'peak_bytes': peak,
            'current_mb': current / 1024 / 1024,
            'peak_mb': peak / 1024 / 1024
        }
    }

# Initialisation
def init_utils_module():
    """
    Initialise le module utils
    
    Returns:
        Informations d'initialisation
    """
    return {
        'module': 'utils',
        'version': __version__,
        'timestamp': time.time(),
        'features': [
            'logging',
            'file_management',
            'image_processing',
            'validation',
            'formatting',
            'monitoring',
            'miscellaneous'
        ],
        'initialized': True
    }

# Message au chargement du module
if __name__ != "__main__":
    logger = get_logger("utils")
    logger.debug(f"Utils module v{__version__} chargé")