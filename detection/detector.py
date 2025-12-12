"""
detector.py - Moteur de détection IA pour la supervision vidéo
==========================================================

Détection intelligente avec :
- Support multi-modèles (YOLO, OpenCV, Custom)
- Détection d'objets (personnes, véhicules, etc.)
- Vérification des équipements de sécurité
- Tracking d'objets
- Optimisation GPU/CPU
- Métriques en temps réel
"""

import os
import sys
import time
import json
import logging
import threading
import queue
import multiprocessing
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple, Union, Callable
from dataclasses import dataclass, field, asdict
from enum import Enum
from datetime import datetime
import warnings

# Suppression des warnings
warnings.filterwarnings('ignore')

# Import des bibliothèques IA
import cv2
import numpy as np

try:
    import torch
    import torchvision
    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False
    print("⚠️ PyTorch non installé, certaines fonctionnalités seront limitées")

try:
    from ultralytics import YOLO
    YOLO_AVAILABLE = True
except ImportError:
    YOLO_AVAILABLE = False
    print("⚠️ Ultralytics YOLO non installé")

# Import des utilitaires
try:
    # Try relative import first (when run as module)
    from ..utils import (
        get_logger, error_handler, retry_on_error,
        resize_image, save_image, format_bytes, format_duration
    )
    from ..utils import Timer
    # Import MetricsCollector from core/utils.py specifically
    from ..core.utils import MetricsCollector
except ImportError:
    # Handle direct execution
    try:
        from utils.logging_utils import get_logger, error_handler, retry_on_error
        from utils.image_utils import resize_image, save_image
        from utils.format_utils import format_bytes, format_duration
        from core.utils import MetricsCollector
        from utils import Timer
    except ImportError:
        # Last resort: add parent directory to path
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).parent.parent))
        from utils.logging_utils import get_logger, error_handler, retry_on_error
        from utils.image_utils import resize_image, save_image
        from utils.format_utils import format_bytes, format_duration
        from core.utils import MetricsCollector
        from utils import Timer

# -------------------------------------------------------------------
# Types et Enums
# -------------------------------------------------------------------

class DetectionModelType(Enum):
    """Types de modèles de détection"""
    YOLOv8 = "yolov8"
    YOLOv5 = "yolov5"
    SSDMobileNet = "ssd_mobilenet"
    MOG2 = "mog2"  # Background subtraction
    CUSTOM = "custom"

class ObjectClass(Enum):
    """Classes d'objets détectables"""
    PERSON = 0
    BICYCLE = 1
    CAR = 2
    MOTORCYCLE = 3
    AIRPLANE = 4
    BUS = 5
    TRAIN = 6
    TRUCK = 7
    BOAT = 8
    TRAFFIC_LIGHT = 9
    FIRE_HYDRANT = 10
    # ... autres classes COCO
    
    @classmethod
    def from_name(cls, name: str):
        """Retourne la classe depuis le nom"""
        name_upper = name.upper()
        for member in cls:
            if member.name == name_upper:
                return member
        return None

class DetectionStatus(Enum):
    """Statuts de détection"""
    INITIALIZING = "initializing"
    READY = "ready"
    PROCESSING = "processing"
    ERROR = "error"
    STOPPED = "stopped"

# -------------------------------------------------------------------
# Classes de données
# -------------------------------------------------------------------

@dataclass
class Detection:
    """
    Résultat de détection d'un objet
    """
    class_id: int
    class_name: str
    confidence: float
    bbox: List[float]  # [x1, y1, x2, y2] normalisé 0-1
    bbox_pixels: List[int]  # [x1, y1, x2, y2] en pixels
    
    # Informations additionnelles
    track_id: Optional[int] = None
    area: float = 0.0
    center: Optional[Tuple[float, float]] = None
    
    # Métadonnées
    frame_id: Optional[int] = None
    timestamp: float = field(default_factory=time.time)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convertit en dictionnaire"""
        return {
            "class_id": self.class_id,
            "class_name": self.class_name,
            "confidence": float(self.confidence),
            "bbox": [float(x) for x in self.bbox],
            "bbox_pixels": self.bbox_pixels,
            "track_id": self.track_id,
            "area": float(self.area),
            "center": self.center,
            "frame_id": self.frame_id,
            "timestamp": self.timestamp
        }

@dataclass
class FrameResult:
    """
    Résultat de détection pour une frame
    """
    frame_id: int
    timestamp: float
    detections: List[Detection]
    processing_time: float
    frame_size: Tuple[int, int]  # (width, height)
    
    # Statistiques
    total_objects: int = 0
    persons_count: int = 0
    vehicles_count: int = 0
    max_confidence: float = 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convertit en dictionnaire"""
        return {
            "frame_id": self.frame_id,
            "timestamp": self.timestamp,
            "processing_time": self.processing_time,
            "frame_size": self.frame_size,
            "total_objects": self.total_objects,
            "persons_count": self.persons_count,
            "vehicles_count": self.vehicles_count,
            "max_confidence": float(self.max_confidence),
            "detections": [d.to_dict() for d in self.detections]
        }

@dataclass
class DetectionConfig:
    """
    Configuration de la détection
    """
    # Modèle
    model_type: DetectionModelType = DetectionModelType.YOLOv8
    model_path: str = "models/yolov8n.pt"
    model_size: str = "n"  # n, s, m, l, x
    
    # Paramètres de détection
    confidence_threshold: float = 0.25
    iou_threshold: float = 0.45
    max_detections: int = 100
    
    # Classes cibles
    target_classes: List[int] = field(default_factory=lambda: [0])  # Personnes par défaut
    class_names: List[str] = field(default_factory=list)
    
    # Traitement d'image
    resize_width: int = 640
    resize_height: int = 360
    normalize: bool = True
    keep_aspect: bool = True
    
    # Performance
    use_gpu: bool = False
    gpu_id: int = 0
    half_precision: bool = False  # FP16
    batch_size: int = 1
    
    # Tracking
    enable_tracking: bool = False
    tracker_type: str = "bytetrack"  # bytetrack, botsort, deepsort
    max_track_age: int = 30  # frames
    min_track_hits: int = 3
    
    # Filtrage
    min_contour_area: int = 500
    motion_threshold: float = 0.01
    
    def validate(self) -> List[str]:
        """Valide la configuration"""
        errors = []
        
        if not 0 <= self.confidence_threshold <= 1:
            errors.append("confidence_threshold doit être entre 0 et 1")
        
        if not 0 <= self.iou_threshold <= 1:
            errors.append("iou_threshold doit être entre 0 et 1")
        
        if self.resize_width <= 0 or self.resize_height <= 0:
            errors.append("Les dimensions de resize doivent être positives")
        
        # Pour MOG2, nous n'avons pas besoin de vérifier l'existence du modèle
        if self.model_type != DetectionModelType.MOG2:
            # Vérifier l'existence du modèle pour les autres types
            model_path = Path(self.model_path)
            if not model_path.exists():
                errors.append(f"Modèle non trouvé: {self.model_path}")
        
        return errors
# -------------------------------------------------------------------
# Trackers d'objets
# -------------------------------------------------------------------

class ObjectTracker:
    """Tracker d'objets simple (basé sur IoU)"""
    
    def __init__(self, max_age: int = 30, min_hits: int = 3):
        self.max_age = max_age
        self.min_hits = min_hits
        self.tracks: Dict[int, Dict] = {}
        self.next_id = 1
        
    def update(self, detections: List[Detection]) -> List[Detection]:
        """
        Met à jour les tracks avec de nouvelles détections
        
        Args:
            detections: Liste de nouvelles détections
            
        Returns:
            Détections avec track_id assigné
        """
        # Mettre à jour l'âge des tracks existants
        for track_id in list(self.tracks.keys()):
            self.tracks[track_id]['age'] += 1
            if self.tracks[track_id]['age'] > self.max_age:
                del self.tracks[track_id]
        
        # Si pas de détections, retourner liste vide
        if not detections:
            return []
        
        # Associer les détections aux tracks existants
        matched_detections = []
        unmatched_detections = detections.copy()
        
        for track_id, track in self.tracks.items():
            best_iou = 0
            best_detection = None
            
            for detection in unmatched_detections:
                # Calculer IoU
                iou = self._calculate_iou(track['bbox'], detection.bbox)
                
                if iou > best_iou and iou > 0.3:  # Seuil d'IoU
                    best_iou = iou
                    best_detection = detection
            
            if best_detection:
                # Mettre à jour le track
                track['bbox'] = best_detection.bbox
                track['age'] = 0
                track['hits'] += 1
                
                # Assigner track_id si assez de hits
                if track['hits'] >= self.min_hits:
                    best_detection.track_id = track_id
                
                matched_detections.append(best_detection)
                unmatched_detections.remove(best_detection)
        
        # Créer de nouveaux tracks pour les détections non associées
        for detection in unmatched_detections:
            track_id = self.next_id
            self.next_id += 1
            
            self.tracks[track_id] = {
                'bbox': detection.bbox,
                'age': 0,
                'hits': 1
            }
            
            # Assigner track_id immédiatement ou attendre min_hits
            if self.min_hits <= 1:
                detection.track_id = track_id
        
        return matched_detections + unmatched_detections
    
    def _calculate_iou(self, box1: List[float], box2: List[float]) -> float:
        """Calcule l'IoU entre deux bounding boxes"""
        # Coordonnées de l'intersection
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
        
        return inter_area / union_area if union_area > 0 else 0

# -------------------------------------------------------------------
# Modèles de détection
# -------------------------------------------------------------------

class BaseDetector:
    """Classe de base pour tous les détecteurs"""
    
    def __init__(self, config: DetectionConfig):
        self.config = config
        self.logger = get_logger(f"detector.{config.model_type.value}")
        self.status = DetectionStatus.INITIALIZING
        
        # Métriques
        self.metrics = {
            "frames_processed": 0,
            "total_detections": 0,
            "avg_processing_time": 0,
            "last_frame_time": 0
        }
        
        # Initialisation
        self._initialize()
    
    def _initialize(self):
        """Initialise le détecteur"""
        raise NotImplementedError
    
    def detect(self, image: np.ndarray) -> List[Detection]:
        """
        Détecte les objets dans une image
        
        Args:
            image: Image numpy array (BGR)
            
        Returns:
            Liste de détections
        """
        raise NotImplementedError
    
    def preprocess(self, image: np.ndarray) -> np.ndarray:
        """
        Prétraite l'image avant détection
        
        Args:
            image: Image originale
            
        Returns:
            Image prétraitée
        """
        # Redimensionner si nécessaire
        if self.config.resize_width > 0 and self.config.resize_height > 0:
            image = resize_image(
                image, 
                max_width=self.config.resize_width,
                max_height=self.config.resize_height,
                keep_aspect=self.config.keep_aspect
            )
        
        return image
    
    def postprocess(self, 
                   raw_detections: Any, 
                   original_size: Tuple[int, int],
                   processed_size: Tuple[int, int]) -> List[Detection]:
        """
        Post-traite les détections brutes
        
        Args:
            raw_detections: Détections brutes du modèle
            original_size: Taille originale de l'image (w, h)
            processed_size: Taille après prétraitement (w, h)
            
        Returns:
            Détections post-traitées
        """
        raise NotImplementedError
    
    def get_status(self) -> Dict[str, Any]:
        """Retourne le statut du détecteur"""
        return {
            "status": self.status.value,
            "model_type": self.config.model_type.value,
            "metrics": self.metrics.copy()
        }

class YOLOv8Detector(BaseDetector):
    """Détecteur YOLOv8 avec Ultralytics"""
    
    def _initialize(self):
        """Initialise YOLOv8"""
        try:
            if not YOLO_AVAILABLE:
                raise ImportError("Ultralytics YOLO non installé")
            
            self.logger.info(f"Chargement du modèle YOLOv8: {self.config.model_path}")
            
            # Charger le modèle
            self.model = YOLO(self.config.model_path)
            
            # Configurer le modèle
            if self.config.use_gpu and TORCH_AVAILABLE and torch.cuda.is_available():
                device = f"cuda:{self.config.gpu_id}"
                self.logger.info(f"Utilisation GPU: {device}")
            else:
                device = "cpu"
                self.logger.info("Utilisation CPU")
            
            self.model.to(device)
            
            # Demi-précision
            if self.config.half_precision and device != "cpu":
                self.model.half()
            
            # Classes cibles
            if self.config.target_classes:
                self.model.classes = self.config.target_classes
            
            self.status = DetectionStatus.READY
            self.logger.info(f"Modèle YOLOv8 chargé: {self.config.model_path}")
            
        except Exception as e:
            self.status = DetectionStatus.ERROR
            self.logger.error(f"Erreur initialisation YOLOv8: {e}")
            raise
    
    def detect(self, image: np.ndarray) -> List[Detection]:
        """Détecte avec YOLOv8"""
        if self.status != DetectionStatus.READY:
            raise RuntimeError("Détecteur non prêt")
        
        self.status = DetectionStatus.PROCESSING
        
        try:
            start_time = time.time()
            original_size = (image.shape[1], image.shape[0])
            
            # Prétraitement
            processed_image = self.preprocess(image)
            processed_size = (processed_image.shape[1], processed_image.shape[0])
            
            # Exécuter l'inférence
            results = self.model(
                processed_image,
                conf=self.config.confidence_threshold,
                iou=self.config.iou_threshold,
                max_det=self.config.max_detections,
                verbose=False
            )
            
            # Post-traitement
            detections = self.postprocess(results, original_size, processed_size)
            
            # Mettre à jour les métriques
            processing_time = time.time() - start_time
            self._update_metrics(len(detections), processing_time)
            
            self.status = DetectionStatus.READY
            return detections
            
        except Exception as e:
            self.status = DetectionStatus.ERROR
            self.logger.error(f"Erreur détection YOLOv8: {e}")
            raise
    
    def postprocess(self, 
                   raw_detections: Any, 
                   original_size: Tuple[int, int],
                   processed_size: Tuple[int, int]) -> List[Detection]:
        """Post-traite les résultats YOLOv8"""
        detections = []
        
        if not raw_detections:
            return detections
        
        # Prendre le premier résultat (batch size = 1)
        result = raw_detections[0]
        
        # Si pas de détections
        if result.boxes is None:
            return detections
        
        # Récupérer les boxes
        boxes = result.boxes.cpu().numpy()
        
        # Facteur de conversion des coordonnées
        scale_x = original_size[0] / processed_size[0]
        scale_y = original_size[1] / processed_size[1]
        
        for box in boxes:
            # Coordonnées normalisées (0-1)
            x1_norm, y1_norm, x2_norm, y2_norm = box.xyxyn[0]
            
            # Coordonnées en pixels (dans l'image originale)
            x1 = int(x1_norm * original_size[0])
            y1 = int(y1_norm * original_size[1])
            x2 = int(x2_norm * original_size[0])
            y2 = int(y2_norm * original_size[1])
            
            # S'assurer que les coordonnées sont dans les limites
            x1 = max(0, min(x1, original_size[0] - 1))
            y1 = max(0, min(y1, original_size[1] - 1))
            x2 = max(0, min(x2, original_size[0] - 1))
            y2 = max(0, min(y2, original_size[1] - 1))
            
            # Informations de la détection
            class_id = int(box.cls[0])
            confidence = float(box.conf[0])
            class_name = result.names[class_id]
            
            # Calculer l'aire
            area = (x2 - x1) * (y2 - y1)
            center = ((x1 + x2) / 2, (y1 + y2) / 2)
            
            # Créer la détection
            detection = Detection(
                class_id=class_id,
                class_name=class_name,
                confidence=confidence,
                bbox=[float(x1_norm), float(y1_norm), float(x2_norm), float(y2_norm)],
                bbox_pixels=[x1, y1, x2, y2],
                area=area,
                center=center
            )
            
            # Filtrer par classes cibles
            if (not self.config.target_classes or 
                class_id in self.config.target_classes):
                detections.append(detection)
        
        return detections

class MOG2Detector(BaseDetector):
    """Détecteur de mouvement avec MOG2 (OpenCV)"""
    
    def _initialize(self):
        """Initialise le détecteur MOG2"""
        try:
            self.logger.info("Initialisation du détecteur MOG2")
            
            # Créer le soustracteur de fond
            self.subtractor = cv2.createBackgroundSubtractorMOG2(
                history=500,
                varThreshold=16,
                detectShadows=True
            )
            
            # Kernel pour le traitement morphologique
            self.kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
            
            self.status = DetectionStatus.READY
            self.logger.info("Détecteur MOG2 initialisé")
            
        except Exception as e:
            self.status = DetectionStatus.ERROR
            self.logger.error(f"Erreur initialisation MOG2: {e}")
            raise
    
    def detect(self, image: np.ndarray) -> List[Detection]:
        """Détecte le mouvement avec MOG2"""
        if self.status != DetectionStatus.READY:
            raise RuntimeError("Détecteur non prêt")
        
        self.status = DetectionStatus.PROCESSING
        
        try:
            start_time = time.time()
            original_size = (image.shape[1], image.shape[0])
            
            # Prétraitement
            processed_image = self.preprocess(image)
            
            # Convertir en niveaux de gris
            gray = cv2.cvtColor(processed_image, cv2.COLOR_BGR2GRAY)
            
            # Appliquer le soustracteur de fond
            fg_mask = self.subtractor.apply(gray)
            
            # Traitement morphologique
            fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_OPEN, self.kernel, iterations=1)
            
            # Seuillage
            _, thresh = cv2.threshold(fg_mask, 200, 255, cv2.THRESH_BINARY)
            
            # Trouver les contours
            contours, _ = cv2.findContours(
                thresh, 
                cv2.RETR_EXTERNAL, 
                cv2.CHAIN_APPROX_SIMPLE
            )
            
            # Convertir les contours en détections
            detections = []
            processed_size = (processed_image.shape[1], processed_image.shape[0])
            
            for contour in contours:
                area = cv2.contourArea(contour)
                
                # Filtrer par aire minimale
                if area >= self.config.min_contour_area:
                    # Obtenir le bounding rectangle
                    x, y, w, h = cv2.boundingRect(contour)
                    
                    # Convertir en coordonnées normalisées
                    x1_norm = x / processed_size[0]
                    y1_norm = y / processed_size[1]
                    x2_norm = (x + w) / processed_size[0]
                    y2_norm = (y + h) / processed_size[1]
                    
                    # Convertir en coordonnées originales
                    x1 = int(x1_norm * original_size[0])
                    y1 = int(y1_norm * original_size[1])
                    x2 = int(x2_norm * original_size[0])
                    y2 = int(y2_norm * original_size[1])
                    
                    # Calculer la confiance basée sur l'aire (normalisée)
                    confidence = min(1.0, area / (processed_size[0] * processed_size[1]))
                    
                    # Créer la détection (classe "motion")
                    detection = Detection(
                        class_id=-1,  # ID spécial pour mouvement
                        class_name="motion",
                        confidence=confidence,
                        bbox=[float(x1_norm), float(y1_norm), float(x2_norm), float(y2_norm)],
                        bbox_pixels=[x1, y1, x2, y2],
                        area=area
                    )
                    
                    detections.append(detection)
            
            # Mettre à jour les métriques
            processing_time = time.time() - start_time
            self._update_metrics(len(detections), processing_time)
            
            self.status = DetectionStatus.READY
            return detections
            
        except Exception as e:
            self.status = DetectionStatus.ERROR
            self.logger.error(f"Erreur détection MOG2: {e}")
            raise

class SSDMobileNetDetector(BaseDetector):
    """Détecteur SSD MobileNet (OpenCV DNN)"""
    
    def _initialize(self):
        """Initialise SSD MobileNet"""
        try:
            self.logger.info(f"Chargement du modèle SSD MobileNet: {self.config.model_path}")
            
            # Charger le modèle
            model_path = Path(self.config.model_path)
            
            if model_path.suffix == '.pb':
                # TensorFlow model
                net = cv2.dnn.readNetFromTensorflow(
                    str(model_path),
                    str(model_path.with_suffix('.pbtxt'))
                )
            else:
                # Caffe model
                net = cv2.dnn.readNetFromCaffe(
                    str(model_path.with_suffix('.prototxt')),
                    str(model_path)
                )
            
            self.net = net
            
            # Configurer le backend
            if self.config.use_gpu and cv2.cuda.getCudaEnabledDeviceCount() > 0:
                self.net.setPreferableBackend(cv2.dnn.DNN_BACKEND_CUDA)
                self.net.setPreferableTarget(cv2.dnn.DNN_TARGET_CUDA)
                self.logger.info("Utilisation GPU CUDA")
            else:
                self.net.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV)
                self.net.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU)
                self.logger.info("Utilisation CPU")
            
            # Classes COCO
            self.classes = [
                'person', 'bicycle', 'car', 'motorcycle', 'airplane', 'bus', 'train', 'truck',
                'boat', 'traffic light', 'fire hydrant', 'stop sign', 'parking meter', 'bench',
                'bird', 'cat', 'dog', 'horse', 'sheep', 'cow', 'elephant', 'bear', 'zebra',
                'giraffe', 'backpack', 'umbrella', 'handbag', 'tie', 'suitcase', 'frisbee',
                'skis', 'snowboard', 'sports ball', 'kite', 'baseball bat', 'baseball glove',
                'skateboard', 'surfboard', 'tennis racket', 'bottle', 'wine glass', 'cup',
                'fork', 'knife', 'spoon', 'bowl', 'banana', 'apple', 'sandwich', 'orange',
                'broccoli', 'carrot', 'hot dog', 'pizza', 'donut', 'cake', 'chair', 'couch',
                'potted plant', 'bed', 'dining table', 'toilet', 'tv', 'laptop', 'mouse',
                'remote', 'keyboard', 'cell phone', 'microwave', 'oven', 'toaster', 'sink',
                'refrigerator', 'book', 'clock', 'vase', 'scissors', 'teddy bear', 'hair drier',
                'toothbrush'
            ]
            
            self.status = DetectionStatus.READY
            self.logger.info(f"Modèle SSD MobileNet chargé")
            
        except Exception as e:
            self.status = DetectionStatus.ERROR
            self.logger.error(f"Erreur initialisation SSD MobileNet: {e}")
            raise
    
    def detect(self, image: np.ndarray) -> List[Detection]:
        """Détecte avec SSD MobileNet"""
        if self.status != DetectionStatus.READY:
            raise RuntimeError("Détecteur non prêt")
        
        self.status = DetectionStatus.PROCESSING
        
        try:
            start_time = time.time()
            original_size = (image.shape[1], image.shape[0])
            
            # Prétraitement
            processed_image = self.preprocess(image)
            processed_size = (processed_image.shape[1], processed_image.shape[0])
            
            # Créer le blob pour DNN
            blob = cv2.dnn.blobFromImage(
                processed_image,
                scalefactor=1.0 / 127.5,
                size=(300, 300),  # Taille d'entrée SSD
                mean=(127.5, 127.5, 127.5),
                swapRB=True,
                crop=False
            )
            
            # Exécuter l'inférence
            self.net.setInput(blob)
            detections_raw = self.net.forward()
            
            # Post-traitement
            detections = self.postprocess(detections_raw, original_size, processed_size)
            
            # Mettre à jour les métriques
            processing_time = time.time() - start_time
            self._update_metrics(len(detections), processing_time)
            
            self.status = DetectionStatus.READY
            return detections
            
        except Exception as e:
            self.status = DetectionStatus.ERROR
            self.logger.error(f"Erreur détection SSD MobileNet: {e}")
            raise
    
    def postprocess(self, 
                   raw_detections: np.ndarray, 
                   original_size: Tuple[int, int],
                   processed_size: Tuple[int, int]) -> List[Detection]:
        """Post-traite les résultats SSD MobileNet"""
        detections = []
        
        # Dimensions de l'image d'entrée du réseau
        network_width = 300
        network_height = 300
        
        for i in range(raw_detections.shape[2]):
            confidence = raw_detections[0, 0, i, 2]
            
            # Filtrer par confiance
            if confidence > self.config.confidence_threshold:
                class_id = int(raw_detections[0, 0, i, 1])
                
                # Filtrer par classes cibles
                if (self.config.target_classes and 
                    class_id not in self.config.target_classes):
                    continue
                
                # Récupérer le nom de la classe
                class_name = self.classes[class_id] if class_id < len(self.classes) else str(class_id)
                
                # Coordonnées dans l'image du réseau (0-1)
                x1_net = raw_detections[0, 0, i, 3]
                y1_net = raw_detections[0, 0, i, 4]
                x2_net = raw_detections[0, 0, i, 5]
                y2_net = raw_detections[0, 0, i, 6]
                
                # Convertir en pixels dans l'image traitée
                x1_proc = int(x1_net * processed_size[0])
                y1_proc = int(y1_net * processed_size[1])
                x2_proc = int(x2_net * processed_size[0])
                y2_proc = int(y2_net * processed_size[1])
                
                # Coordonnées normalisées (dans l'image originale)
                x1_norm = x1_proc / original_size[0]
                y1_norm = y1_proc / original_size[1]
                x2_norm = x2_proc / original_size[0]
                y2_norm = y2_proc / original_size[1]
                
                # Coordonnées en pixels (dans l'image originale)
                x1 = int(x1_norm * original_size[0])
                y1 = int(y1_norm * original_size[1])
                x2 = int(x2_norm * original_size[0])
                y2 = int(y2_norm * original_size[1])
                
                # S'assurer que les coordonnées sont dans les limites
                x1 = max(0, min(x1, original_size[0] - 1))
                y1 = max(0, min(y1, original_size[1] - 1))
                x2 = max(0, min(x2, original_size[0] - 1))
                y2 = max(0, min(y2, original_size[1] - 1))
                
                # Calculer l'aire
                area = (x2 - x1) * (y2 - y1)
                center = ((x1 + x2) / 2, (y1 + y2) / 2)
                
                # Créer la détection
                detection = Detection(
                    class_id=class_id,
                    class_name=class_name,
                    confidence=float(confidence),
                    bbox=[float(x1_norm), float(y1_norm), float(x2_norm), float(y2_norm)],
                    bbox_pixels=[x1, y1, x2, y2],
                    area=area,
                    center=center
                )
                
                detections.append(detection)
        
        return detections

# -------------------------------------------------------------------
# Fabrique de détecteurs
# -------------------------------------------------------------------

class DetectorFactory:
    """Fabrique pour créer des détecteurs"""
    
    @staticmethod
    def create_detector(config: DetectionConfig) -> BaseDetector:
        """
        Crée un détecteur basé sur la configuration
        
        Args:
            config: Configuration du détecteur
            
        Returns:
            Instance de BaseDetector
        """
        # Handle both DetectionModel and DetectionModelType enums
        model_type = config.model_type
        if hasattr(model_type, 'value'):
            model_type_value = model_type.value
        else:
            model_type_value = str(model_type)
        
        if model_type_value == "yolov8":
            if not YOLO_AVAILABLE:
                raise ImportError("YOLOv8 nécessite ultralytics. Installer: pip install ultralytics")
            return YOLOv8Detector(config)
        
        elif model_type_value == "yolov5":
            if not TORCH_AVAILABLE:
                raise ImportError("YOLOv5 nécessite PyTorch")
            # Implémentation YOLOv5 similaire à YOLOv8
            return YOLOv8Detector(config)  # Utiliser YOLOv8 comme proxy
        
        elif model_type_value == "ssd_mobilenet":
            return SSDMobileNetDetector(config)
        
        elif model_type_value in ["mog2", "MOG2"]:
            return MOG2Detector(config)
        
        else:
            raise ValueError(f"Type de modèle non supporté: {model_type_value}")

# -------------------------------------------------------------------
# Moteur de détection principal
# -------------------------------------------------------------------

class DetectionEngine:
    """
    Moteur de détection principal avec :
    - Support multi-modèles
    - Traitement par lots
    - Tracking d'objets
    - Métriques en temps réel
    - Gestion des alertes
    """
    
    def __init__(self, 
                 config: DetectionConfig,
                 alert_callback: Optional[Callable] = None):
        """
        Initialise le moteur de détection
        
        Args:
            config: Configuration de détection
            alert_callback: Callback pour envoyer des alertes
        """
        self.config = config
        self.alert_callback = alert_callback
        self.logger = get_logger("detection_engine")
        
        # Validation
        errors = config.validate()
        if errors:
            for error in errors:
                self.logger.error(f"Erreur configuration: {error}")
            raise ValueError("Configuration invalide")
        
        # Créer le détecteur
        self.detector = DetectorFactory.create_detector(config)
        
        # Tracker d'objets
        self.tracker = ObjectTracker(
            max_age=config.max_track_age,
            min_hits=config.min_track_hits
        ) if config.enable_tracking else None
        
        # File d'attente pour les frames
        self.frame_queue = queue.Queue(maxsize=100)
        self.result_queue = queue.Queue(maxsize=100)
        
        # Métriques
        self.metrics_collector = MetricsCollector()
        self.frame_counter = 0
        self.processing_stats = {
            "total_frames": 0,
            "total_detections": 0,
            "total_processing_time": 0,
            "avg_fps": 0,
            "last_frame_time": 0
        }
        
        # Threads
        self.processing_thread = None
        self.metrics_thread = None
        self.running = False
        
        # Cache pour les résultats
        self.recent_results: List[FrameResult] = []
        self.max_recent_results = 100
        
        self.logger.info(f"Moteur de détection initialisé avec {config.model_type.value}")
        self.logger.info(f"Classes cibles: {config.target_classes}")
        self.logger.info(f"GPU: {'activé' if config.use_gpu else 'désactivé'}")
        self.logger.info(f"Tracking: {'activé' if config.enable_tracking else 'désactivé'}")
    
    def start(self):
        """Démarre le moteur de détection"""
        if self.running:
            self.logger.warning("Moteur de détection déjà démarré")
            return
        
        self.running = True
        
        # Thread de traitement
        self.processing_thread = threading.Thread(
            target=self._processing_loop,
            name="DetectionProcessor"
        )
        self.processing_thread.start()
        
        # Thread de métriques
        self.metrics_thread = threading.Thread(
            target=self._metrics_loop,
            name="DetectionMetrics"
        )
        self.metrics_thread.start()
        
        self.logger.info("Moteur de détection démarré")
    
    def stop(self):
        """Arrête le moteur de détection"""
        self.running = False
        
        if self.processing_thread:
            self.processing_thread.join(timeout=5)
        
        if self.metrics_thread:
            self.metrics_thread.join(timeout=5)
        
        self.logger.info("Moteur de détection arrêté")
    
    def process_frame(self, 
                     image: np.ndarray, 
                     camera_id: str = "unknown",
                     frame_id: Optional[int] = None) -> Optional[FrameResult]:
        """
        Traite une frame (méthode synchrone)
        
        Args:
            image: Image numpy array (BGR)
            camera_id: ID de la caméra
            frame_id: ID de la frame (optionnel)
            
        Returns:
            Résultat de détection ou None
        """
        try:
            if frame_id is None:
                frame_id = self.frame_counter
                self.frame_counter += 1
            
            start_time = time.time()
            
            # Détecter les objets
            detections = self.detector.detect(image)
            
            # Appliquer le tracking si activé
            if self.tracker and detections:
                detections = self.tracker.update(detections)
            
            # Calculer les statistiques
            processing_time = time.time() - start_time
            frame_size = (image.shape[1], image.shape[0])
            
            # Compter les personnes et véhicules
            persons_count = sum(1 for d in detections if d.class_name == 'person')
            vehicles_count = sum(1 for d in detections if d.class_name in ['car', 'truck', 'bus', 'motorcycle'])
            
            max_confidence = max((d.confidence for d in detections), default=0.0)
            
            # Créer le résultat
            result = FrameResult(
                frame_id=frame_id,
                timestamp=start_time,
                detections=detections,
                processing_time=processing_time,
                frame_size=frame_size,
                total_objects=len(detections),
                persons_count=persons_count,
                vehicles_count=vehicles_count,
                max_confidence=max_confidence
            )
            
            # Mettre à jour les métriques
            self._update_processing_stats(len(detections), processing_time)
            
            # Enregistrer les métriques
            self.metrics_collector.record_metric(
                "detection_time", 
                processing_time,
                tags={"camera": camera_id, "frame_id": str(frame_id)}
            )
            
            self.metrics_collector.record_metric(
                "detections_count",
                len(detections),
                tags={"camera": camera_id, "frame_id": str(frame_id)}
            )
            
            # Stocker dans le cache récent
            self.recent_results.append(result)
            if len(self.recent_results) > self.max_recent_results:
                self.recent_results.pop(0)
            
            # Envoyer une alerte si nécessaire
            self._check_for_alerts(result, camera_id)
            
            return result
            
        except Exception as e:
            self.logger.error(f"Erreur traitement frame: {e}")
            return None
    
    def _check_for_alerts(self, result: FrameResult, camera_id: str):
        """Vérifie si des alertes doivent être envoyées"""
        if not self.alert_callback:
            return
        
        try:
            # Alertes pour personnes sans gilet (à combiner avec safety_checker)
            persons = [d for d in result.detections if d.class_name == 'person']
            
            for person in persons:
                # Ici, on pourrait ajouter la logique de vérification des gilets
                # Pour l'instant, on envoie une alerte pour chaque personne détectée
                if person.confidence > 0.7:  # Seuil de confiance
                    alert_data = {
                        "camera_id": camera_id,
                        "type": "person",
                        "level": "medium",
                        "message": f"Personne détectée (confiance: {person.confidence:.1%})",
                        "data": {
                            "detection": person.to_dict(),
                            "frame_id": result.frame_id,
                            "persons_count": len(persons)
                        },
                        "confidence": person.confidence,
                        "coordinates": person.bbox_pixels
                    }
                    
                    self.alert_callback(alert_data)
            
            # Alertes pour zones surpeuplées
            if result.persons_count > 5:  # Seuil arbitraire
                alert_data = {
                    "camera_id": camera_id,
                    "type": "crowd",
                    "level": "high",
                    "message": f"Foule détectée: {result.persons_count} personnes",
                    "data": {
                        "persons_count": result.persons_count,
                        "frame_id": result.frame_id
                    },
                    "confidence": 1.0
                }
                
                self.alert_callback(alert_data)
                
        except Exception as e:
            self.logger.error(f"Erreur vérification alertes: {e}")
    
    def _update_processing_stats(self, detections_count: int, processing_time: float):
        """Met à jour les statistiques de traitement"""
        self.processing_stats["total_frames"] += 1
        self.processing_stats["total_detections"] += detections_count
        self.processing_stats["total_processing_time"] += processing_time
        
        # Calculer FPS moyen
        if self.processing_stats["total_processing_time"] > 0:
            self.processing_stats["avg_fps"] = (
                self.processing_stats["total_frames"] / 
                self.processing_stats["total_processing_time"]
            )
        
        self.processing_stats["last_frame_time"] = time.time()
    
    def _processing_loop(self):
        """Boucle de traitement asynchrone"""
        self.logger.info("Démarrage de la boucle de traitement")
        
        while self.running:
            try:
                # Récupérer une frame de la queue
                try:
                    item = self.frame_queue.get(timeout=1)
                    if item is None:  # Signal d'arrêt
                        break
                    
                    camera_id, image, frame_id = item
                    
                except queue.Empty:
                    continue
                
                # Traiter la frame
                result = self.process_frame(image, camera_id, frame_id)
                
                if result:
                    # Mettre le résultat dans la queue de résultats
                    try:
                        self.result_queue.put((camera_id, result), timeout=0.1)
                    except queue.Full:
                        self.logger.warning("Queue de résultats pleine")
                
                # Marquer comme terminé
                self.frame_queue.task_done()
                
            except Exception as e:
                self.logger.error(f"Erreur boucle de traitement: {e}")
                time.sleep(0.1)
    
    def _metrics_loop(self):
        """Boucle de mise à jour des métriques"""
        update_interval = 10  # secondes
        
        while self.running:
            try:
                time.sleep(update_interval)
                
                # Calculer les métriques actuelles
                if self.processing_stats["total_frames"] > 0:
                    avg_processing_time = (
                        self.processing_stats["total_processing_time"] / 
                        self.processing_stats["total_frames"]
                    )
                    
                    # Enregistrer les métriques agrégées
                    self.metrics_collector.record_metric(
                        "avg_processing_time",
                        avg_processing_time
                    )
                    
                    self.metrics_collector.record_metric(
                        "fps",
                        self.processing_stats["avg_fps"]
                    )
                    
            except Exception as e:
                self.logger.error(f"Erreur boucle métriques: {e}")
    
    def enqueue_frame(self, 
                     camera_id: str, 
                     image: np.ndarray, 
                     frame_id: Optional[int] = None) -> bool:
        """
        Ajoute une frame à la queue de traitement
        
        Args:
            camera_id: ID de la caméra
            image: Image numpy array
            frame_id: ID de la frame (optionnel)
            
        Returns:
            True si ajouté avec succès
        """
        try:
            if frame_id is None:
                frame_id = self.frame_counter
                self.frame_counter += 1
            
            self.frame_queue.put((camera_id, image, frame_id), timeout=0.1)
            return True
            
        except queue.Full:
            self.logger.warning("Queue de frames pleine")
            return False
    
    def get_next_result(self, timeout: float = 1.0) -> Optional[Tuple[str, FrameResult]]:
        """
        Récupère le prochain résultat de traitement
        
        Args:
            timeout: Timeout en secondes
            
        Returns:
            Tuple (camera_id, result) ou None
        """
        try:
            return self.result_queue.get(timeout=timeout)
        except queue.Empty:
            return None
    
    def get_detector_status(self) -> Dict[str, Any]:
        """Retourne le statut du détecteur"""
        return self.detector.get_status()
    
    def get_metrics(self) -> Dict[str, Any]:
        """Retourne les métriques actuelles"""
        # Statistiques de base
        metrics = {
            "processing": self.processing_stats.copy(),
            "queue_sizes": {
                "frame_queue": self.frame_queue.qsize(),
                "result_queue": self.result_queue.qsize()
            },
            "recent_results": len(self.recent_results),
            "detector_status": self.detector.status.value
        }
        
        # Statistiques agrégées
        stats_10s = self.metrics_collector.get_metric_stats("detection_time", window_seconds=10)
        stats_60s = self.metrics_collector.get_metric_stats("detection_time", window_seconds=60)
        
        if stats_10s:
            metrics["last_10s"] = {
                "avg_detection_time": stats_10s["mean"],
                "min_detection_time": stats_10s["min"],
                "max_detection_time": stats_10s["max"],
                "detections_per_second": stats_10s["count"] / 10 if stats_10s["count"] > 0 else 0
            }
        
        if stats_60s:
            metrics["last_60s"] = {
                "avg_detection_time": stats_60s["mean"],
                "min_detection_time": stats_60s["min"],
                "max_detection_time": stats_60s["max"],
                "detections_per_second": stats_60s["count"] / 60 if stats_60s["count"] > 0 else 0
            }
        
        return metrics
    
    def get_recent_results(self, limit: int = 10) -> List[FrameResult]:
        """Retourne les résultats récents"""
        return self.recent_results[-limit:] if self.recent_results else []
    
    def draw_detections(self, 
                       image: np.ndarray, 
                       result: FrameResult,
                       show_labels: bool = True,
                       show_confidences: bool = True,
                       show_tracks: bool = True) -> np.ndarray:
        """
        Dessine les détections sur une image
        
        Args:
            image: Image originale
            result: Résultat de détection
            show_labels: Afficher les labels
            show_confidences: Afficher les confiances
            show_tracks: Afficher les IDs de track
            
        Returns:
            Image avec détections dessinées
        """
        result_image = image.copy()
        
        # Couleurs par classe
        colors = {
            'person': (0, 255, 0),      # Vert
            'car': (255, 0, 0),        # Bleu
            'truck': (0, 0, 255),      # Rouge
            'bus': (255, 255, 0),      # Cyan
            'motorcycle': (255, 0, 255), # Magenta
            'bicycle': (0, 255, 255),  # Jaune
            'motion': (128, 128, 128)  # Gris
        }
        
        for detection in result.detections:
            # Couleur par classe
            color = colors.get(detection.class_name, (200, 200, 200))
            
            # Coordonnées
            x1, y1, x2, y2 = detection.bbox_pixels
            
            # Dessiner le rectangle
            cv2.rectangle(result_image, (x1, y1), (x2, y2), color, 2)
            
            # Texte à afficher
            text_parts = []
            
            if show_labels:
                text_parts.append(detection.class_name)
            
            if show_confidences:
                text_parts.append(f"{detection.confidence:.1%}")
            
            if show_tracks and detection.track_id is not None:
                text_parts.append(f"ID:{detection.track_id}")
            
            if text_parts:
                text = " ".join(text_parts)
                
                # Calculer la taille du texte
                font = cv2.FONT_HERSHEY_SIMPLEX
                font_scale = 0.5
                thickness = 1
                
                text_size = cv2.getTextSize(text, font, font_scale, thickness)[0]
                text_width, text_height = text_size
                
                # Fond pour le texte
                cv2.rectangle(
                    result_image,
                    (x1, y1 - text_height - 5),
                    (x1 + text_width + 5, y1),
                    color,
                    -1  # Rempli
                )
                
                # Texte
                cv2.putText(
                    result_image,
                    text,
                    (x1 + 3, y1 - 5),
                    font,
                    font_scale,
                    (255, 255, 255),  # Blanc
                    thickness
                )
        
        # Ajouter les statistiques dans un coin
        stats_text = [
            f"Objets: {result.total_objects}",
            f"Personnes: {result.persons_count}",
            f"Véhicules: {result.vehicles_count}",
            f"Temps: {result.processing_time*1000:.1f}ms"
        ]
        
        y_offset = 30
        for stat in stats_text:
            cv2.putText(
                result_image,
                stat,
                (10, y_offset),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (0, 0, 0),  # Noir
                2
            )
            cv2.putText(
                result_image,
                stat,
                (10, y_offset),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (255, 255, 255),  # Blanc
                1
            )
            y_offset += 25
        
        return result_image
    
    def export_detections(self, 
                         output_dir: str,
                         format: str = "json",
                         limit: int = 100) -> bool:
        """
        Exporte les détections récentes
        
        Args:
            output_dir: Répertoire de sortie
            format: Format d'export (json, csv)
            limit: Nombre max de résultats à exporter
            
        Returns:
            True si succès
        """
        try:
            output_dir = Path(output_dir)
            output_dir.mkdir(parents=True, exist_ok=True)
            
            # Récupérer les résultats récents
            results = self.get_recent_results(limit=limit)
            
            if not results:
                self.logger.warning("Aucun résultat à exporter")
                return False
            
            if format == "json":
                output_file = output_dir / f"detections_{int(time.time())}.json"
                
                data = {
                    "export_time": time.time(),
                    "count": len(results),
                    "results": [r.to_dict() for r in results]
                }
                
                with open(output_file, 'w', encoding='utf-8') as f:
                    json.dump(data, f, indent=2, ensure_ascii=False)
                
                self.logger.info(f"{len(results)} détections exportées vers {output_file}")
                
            elif format == "csv":
                output_file = output_dir / f"detections_{int(time.time())}.csv"
                
                import csv
                
                # Préparer les données
                rows = []
                for result in results:
                    for detection in result.detections:
                        row = {
                            "timestamp": format_datetime(result.timestamp),
                            "frame_id": result.frame_id,
                            "class_name": detection.class_name,
                            "confidence": detection.confidence,
                            "x1": detection.bbox_pixels[0],
                            "y1": detection.bbox_pixels[1],
                            "x2": detection.bbox_pixels[2],
                            "y2": detection.bbox_pixels[3],
                            "track_id": detection.track_id or "",
                            "area": detection.area
                        }
                        rows.append(row)
                
                # Écrire le CSV
                if rows:
                    with open(output_file, 'w', newline='', encoding='utf-8') as f:
                        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
                        writer.writeheader()
                        writer.writerows(rows)
                    
                    self.logger.info(f"{len(rows)} détections exportées vers {output_file}")
                
            else:
                raise ValueError(f"Format non supporté: {format}")
            
            return True
            
        except Exception as e:
            self.logger.error(f"Erreur export détections: {e}")
            return False

# -------------------------------------------------------------------
# Fabrique simplifiée
# -------------------------------------------------------------------

def create_detection_engine(config_dict: Dict[str, Any], 
                          alert_callback: Optional[Callable] = None) -> DetectionEngine:
    """
    Crée un moteur de détection à partir d'un dictionnaire de configuration
    
    Args:
        config_dict: Configuration au format dictionnaire
        alert_callback: Callback pour les alertes
        
    Returns:
        Instance de DetectionEngine
    """
    # Convertir les strings en Enums
    if 'model_type' in config_dict and isinstance(config_dict['model_type'], str):
        config_dict['model_type'] = DetectionModelType(config_dict['model_type'])
    
    # Créer la configuration
    config = DetectionConfig(**config_dict)
    
    return DetectionEngine(config, alert_callback)

# -------------------------------------------------------------------
# Test et démonstration
# -------------------------------------------------------------------

def test_detector():
    """Test du détecteur"""
    print("🧪 TEST DU DÉTECTEUR IA")
    print("=" * 60)
    
    # Configuration de test
    config = DetectionConfig(
        model_type=DetectionModelType.YOLOv8,
        model_path="models/yolov8n.pt",
        confidence_threshold=0.25,
        target_classes=[0],  # Personnes seulement
        resize_width=640,
        resize_height=360,
        use_gpu=False,
        enable_tracking=True
    )
    
    try:
        # Créer le moteur de détection
        engine = DetectionEngine(config)
        
        # Créer une image de test (noire avec un rectangle blanc)
        test_image = np.zeros((480, 640, 3), dtype=np.uint8)
        cv2.rectangle(test_image, (100, 100), (300, 300), (255, 255, 255), -1)
        
        print(f"Image de test: {test_image.shape[1]}x{test_image.shape[0]}")
        
        # Traiter l'image
        print("\n⏳ Traitement de l'image...")
        start_time = time.time()
        
        result = engine.process_frame(test_image, camera_id="test_camera")
        
        processing_time = time.time() - start_time
        
        if result:
            print(f"✅ Traitement réussi en {processing_time*1000:.1f}ms")
            print(f"\n📊 Résultats:")
            print(f"  - Total objets: {result.total_objects}")
            print(f"  - Personnes: {result.persons_count}")
            print(f"  - Véhicules: {result.vehicles_count}")
            print(f"  - Confiance max: {result.max_confidence:.1%}")
            
            if result.detections:
                print(f"\n🎯 Détections:")
                for i, detection in enumerate(result.detections[:3]):  # Afficher les 3 premières
                    print(f"  {i+1}. {detection.class_name} ({detection.confidence:.1%}) "
                          f"[{detection.bbox_pixels[0]},{detection.bbox_pixels[1]}]->"
                          f"[{detection.bbox_pixels[2]},{detection.bbox_pixels[3]}]")
            
            # Tester le dessin
            print("\n🎨 Test de visualisation...")
            result_image = engine.draw_detections(test_image, result)
            
            # Sauvegarder l'image
            output_path = "test_detection.jpg"
            cv2.imwrite(output_path, result_image)
            print(f"  Image sauvegardée: {output_path}")
            
        else:
            print("❌ Échec du traitement")
        
        # Afficher les métriques
        print("\n📈 Métriques:")
        metrics = engine.get_metrics()
        for key, value in metrics["processing"].items():
            if isinstance(value, (int, float)):
                print(f"  {key}: {value}")
        
        print("\n✅ Test terminé avec succès")
        
    except Exception as e:
        print(f"❌ Erreur lors du test: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_detector()