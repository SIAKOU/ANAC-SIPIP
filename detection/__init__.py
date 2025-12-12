# Package: detection


"""
Detection Package - Détection IA et analyse vidéo
==============================================

Contient les composants pour :
- Détection d'objets (personnes, véhicules)
- Vérification des équipements de sécurité
- Analyse comportementale
- Gestion des alertes
"""

from .detector import DetectionEngine
from .safety_check import SafetyChecker, SafetyVestDetector
from .alert_manager import AlertManager, Alert
from .object_tracker import ObjectTracker
from .analyzer import VideoAnalyzer

# Exposition des API
__all__ = [
    'DetectionEngine',
    'SafetyChecker',
    'SafetyVestDetector'
    'AlertManager',
    'Alert',
    'ObjectTracker',
    'VideoAnalyzer',
]
# Version du module detection
__version__ = "1.0.0"

# Classes d'exception
class DetectionError(Exception):
    """Exception de base pour les erreurs de détection"""
    pass

class ModelLoadError(DetectionError):
    """Erreur de chargement de modèle"""
    pass

class InferenceError(DetectionError):
    """Erreur d'inférence"""
    pass

# Constantes
SUPPORTED_MODELS = {
    'yolov8': {
        'name': 'YOLOv8',
        'versions': ['n', 's', 'm', 'l', 'x'],
        'format': '.pt',
        'classes': 80  # COCO classes
    },
    'yolov5': {
        'name': 'YOLOv5',
        'versions': ['n', 's', 'm', 'l', 'x'],
        'format': '.pt',
        'classes': 80
    },
    'ssd': {
        'name': 'SSD',
        'versions': ['mobilenet', 'resnet'],
        'format': '.pb',
        'classes': 90
    }
}

COCO_CLASSES = {
    0: 'person',
    1: 'bicycle',
    2: 'car',
    3: 'motorcycle',
    5: 'bus',
    7: 'truck',
    # ... autres classes
}

# Fonctions utilitaires exportées
def get_available_models(models_dir: str = "./models"):
    """
    Liste les modèles disponibles dans un répertoire
    
    Args:
        models_dir: Répertoire des modèles
        
    Returns:
        Liste des modèles disponibles
    """
    import os
    from pathlib import Path
    
    models_dir = Path(models_dir)
    if not models_dir.exists():
        return []
    
    models = []
    
    for file in models_dir.iterdir():
        if file.suffix.lower() in ['.pt', '.pb', '.pth', '.onnx']:
            models.append({
                'name': file.stem,
                'path': str(file),
                'size': file.stat().st_size,
                'modified': file.stat().st_mtime
            })
    
    return models

def get_class_name(class_id: int, dataset: str = 'coco') -> str:
    """
    Retourne le nom d'une classe à partir de son ID
    
    Args:
        class_id: ID de la classe
        dataset: Nom du dataset (coco, voc, custom)
        
    Returns:
        Nom de la classe ou 'unknown'
    """
    if dataset == 'coco':
        return COCO_CLASSES.get(class_id, f'class_{class_id}')
    else:
        return f'class_{class_id}'

def calculate_iou(box1, box2):
    """
    Calcule l'IoU (Intersection over Union) entre deux bounding boxes
    
    Args:
        box1: [x1, y1, x2, y2]
        box2: [x1, y1, x2, y2]
        
    Returns:
        Valeur IoU entre 0 et 1
    """
    # Calcul de l'intersection
    x1 = max(box1[0], box2[0])
    y1 = max(box1[1], box2[1])
    x2 = min(box1[2], box2[2])
    y2 = min(box1[3], box2[3])
    
    # Surface d'intersection
    inter_area = max(0, x2 - x1) * max(0, y2 - y1)
    
    # Surfaces des boxes
    box1_area = (box1[2] - box1[0]) * (box1[3] - box1[1])
    box2_area = (box2[2] - box2[0]) * (box2[3] - box2[1])
    
    # Union
    union_area = box1_area + box2_area - inter_area
    
    # IoU
    return inter_area / union_area if union_area > 0 else 0

# Initialisation
def init_detection_module(use_gpu: bool = False):
    """
    Initialise le module de détection
    
    Args:
        use_gpu: Utiliser le GPU si disponible
        
    Returns:
        Informations sur l'environnement
    """
    import torch
    import cv2
    
    info = {
        'opencv_version': cv2.__version__,
        'pytorch_version': torch.__version__,
        'cuda_available': torch.cuda.is_available(),
        'gpu_enabled': use_gpu and torch.cuda.is_available(),
    }
    
    if info['cuda_available']:
        info['gpu_name'] = torch.cuda.get_device_name(0)
        info['gpu_count'] = torch.cuda.device_count()
    
    return info