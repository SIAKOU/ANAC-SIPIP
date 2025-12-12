"""
vehicle_detector.py - Détection et classification des véhicules pour parking
================================================================================

Fonctionnalités principales :
- Détection des véhicules (YOLO + DeepSORT tracking)
- Classification par type (voiture, moto, camion, bus, vélo)
- Estimation de la couleur
- Intégration avec les zones de parking
- Comptage et statistiques
- Optimisation pour performance temps réel
"""

import os
import sys
import time
import json
import logging
import threading
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple, Union
from dataclasses import dataclass, field, asdict
from enum import Enum

# Import DetectionModelType from detection module
try:
    from detection.detector import DetectionModelType
except ImportError:
    # Fallback if detection module is not available
    class DetectionModelType(Enum):
        YOLOv8 = "yolov8"
        YOLOv5 = "yolov5"
        SSDMobileNet = "ssd_mobilenet"
        MOG2 = "mog2"
        CUSTOM = "custom"
import warnings

import cv2
import numpy as np
from ultralytics import YOLO
from scipy.spatial import distance as dist
from collections import defaultdict, deque

# Import des utilitaires
try:
    from utils import (
        get_logger, error_handler, retry_on_error, 
        format_duration, Timer, MetricsCollector
    )
except ImportError:
    # Fallback si utils n'est pas disponible
    import logging
    import traceback
    from functools import wraps
    
    def get_logger(name):
        logger = logging.getLogger(name)
        handler = logging.StreamHandler()
        formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        return logger

    def error_handler(default_return=None, log_errors=True):
        def decorator(func):
            @wraps(func)
            def wrapper(*args, **kwargs):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    if log_errors:
                        logging.error(f"Erreur dans {func.__name__}: {e}")
                        logging.debug(traceback.format_exc())
                    return default_return
            return wrapper
        return decorator
    
    def retry_on_error(max_retries=3, delay=1.0, exceptions=(Exception,)):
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
                            logging.warning(
                                f"Attempt {attempt + 1}/{max_retries + 1} failed for {func.__name__}: {e}. "
                                f"Retrying in {delay}s..."
                            )
                            import time
                            time.sleep(delay)
                        else:
                            logging.error(
                                f"All {max_retries + 1} attempts failed for {func.__name__}: {e}"
                            )
                            raise last_exception
                # This should never be reached
                raise last_exception
            return wrapper
        return decorator

    def format_duration(seconds):
        if seconds < 60:
            return f"{seconds:.1f}s"
        elif seconds < 3600:
            minutes = int(seconds // 60)
            secs = seconds % 60
            return f"{minutes}m {secs:.0f}s"
        else:
            hours = int(seconds // 3600)
            minutes = int((seconds % 3600) // 60)
            return f"{hours}h {minutes}m"

# -------------------------------------------------------------------
# Types et Enums
# -------------------------------------------------------------------

class VehicleType(Enum):
    """Types de véhicules détectables"""
    CAR = "car"              # Voiture
    MOTORCYCLE = "motorcycle" # Moto
    TRUCK = "truck"          # Camion
    BUS = "bus"              # Bus / Autocar
    VAN = "van"              # Fourgonnette
    BICYCLE = "bicycle"      # Vélo
    PEDESTRIAN = "pedestrian" # Piéton (dans le contexte parking)
    OTHER = "other"          # Autre type

class VehicleColor(Enum):
    """Couleurs principales des véhicules"""
    WHITE = "white"
    BLACK = "black"
    SILVER = "silver"
    GRAY = "gray"
    RED = "red"
    BLUE = "blue"
    GREEN = "green"
    YELLOW = "yellow"
    BROWN = "brown"
    UNKNOWN = "unknown"

class DetectionStatus(Enum):
    """Statuts de détection de véhicule"""
    ENTERING = "entering"      # Véhicule entre dans une zone
    PARKED = "parked"          # Véhicule stationné
    LEAVING = "leaving"        # Véhicule quitte une zone
    MOVING = "moving"          # Véhicule en mouvement
    UNKNOWN = "unknown"        # Statut indéterminé

# -------------------------------------------------------------------
# Classes de données
# -------------------------------------------------------------------

@dataclass
class VehicleDetection:
    """Détection d'un véhicule"""
    vehicle_id: int                    # ID unique (tracking)
    vehicle_type: VehicleType          # Type de véhicule
    confidence: float                  # Confiance de détection (0-1)
    bbox: List[int]                    # [x1, y1, x2, y2] en pixels
    bbox_normalized: List[float]       # [x1, y1, x2, y2] normalisé (0-1)
    
    # Propriétés additionnelles
    color: VehicleColor = VehicleColor.UNKNOWN
    speed: float = 0.0                 # Vitesse estimée (pixels/sec)
    direction: Optional[Tuple[float, float]] = None  # Vecteur direction
    
    # Métadonnées
    timestamp: float = field(default_factory=time.time)
    frame_id: Optional[int] = None
    zone_id: Optional[str] = None      # Zone de parking associée
    
    # Historique pour tracking
    history: List[Tuple[int, int]] = field(default_factory=list)  # Positions passées
    trail_length: int = 10             # Nombre de points dans l'historique
    
    def to_dict(self) -> Dict[str, Any]:
        """Convertit en dictionnaire"""
        return {
            "vehicle_id": self.vehicle_id,
            "vehicle_type": self.vehicle_type.value,
            "confidence": float(self.confidence),
            "bbox": self.bbox,
            "bbox_normalized": self.bbox_normalized,
            "color": self.color.value,
            "speed": float(self.speed),
            "direction": self.direction,
            "timestamp": self.timestamp,
            "frame_id": self.frame_id,
            "zone_id": self.zone_id,
            "history": self.history[-self.trail_length:] if self.history else []
        }
    
    def get_center(self) -> Tuple[int, int]:
        """Retourne le centre du bounding box"""
        x1, y1, x2, y2 = self.bbox
        return ((x1 + x2) // 2, (y1 + y2) // 2)
    
    def get_area(self) -> int:
        """Calcule l'aire du bounding box"""
        x1, y1, x2, y2 = self.bbox
        return (x2 - x1) * (y2 - y1)
    
    def update_position(self, new_bbox: List[int], timestamp: float):
        """Met à jour la position et calcule la vitesse"""
        old_center = self.get_center() if self.bbox else (0, 0)
        
        # Mettre à jour le bbox
        self.bbox = new_bbox
        
        # Calculer le nouveau centre
        new_center = self.get_center()
        
        # Ajouter à l'historique
        self.history.append(new_center)
        if len(self.history) > self.trail_length:
            self.history.pop(0)
        
        # Calculer la vitesse si on a un timestamp précédent
        if hasattr(self, '_last_timestamp') and self._last_timestamp:
            dt = timestamp - self._last_timestamp
            if dt > 0:
                # Distance parcourue en pixels
                distance = np.sqrt((new_center[0] - old_center[0])**2 + 
                                 (new_center[1] - old_center[1])**2)
                self.speed = distance / dt
                
                # Direction normalisée
                if distance > 0:
                    dx = new_center[0] - old_center[0]
                    dy = new_center[1] - old_center[1]
                    self.direction = (dx/distance, dy/distance)
        
        self._last_timestamp = timestamp

@dataclass
class ParkingZone:
    """Zone de parking"""
    zone_id: str
    name: str
    polygon: List[Tuple[int, int]]  # Points du polygone
    capacity: int = 1                # Capacité en véhicules
    zone_type: str = "regular"       # Type de zone (regular, disabled, electric, etc.)
    
    # Occupation
    occupied: int = 0
    available: int = field(init=False)
    
    # Véhicules actuellement dans la zone
    vehicles: List[VehicleDetection] = field(default_factory=list)
    
    # Métadonnées
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        self.available = self.capacity - self.occupied
    
    def to_dict(self) -> Dict[str, Any]:
        """Convertit en dictionnaire"""
        return {
            "zone_id": self.zone_id,
            "name": self.name,
            "polygon": self.polygon,
            "capacity": self.capacity,
            "zone_type": self.zone_type,
            "occupied": self.occupied,
            "available": self.available,
            "vehicle_count": len(self.vehicles),
            "metadata": self.metadata
        }
    
    def is_point_inside(self, point: Tuple[int, int]) -> bool:
        """Vérifie si un point est à l'intérieur du polygone"""
        if len(self.polygon) < 3:
            return False
        
        # Algorithme ray casting
        x, y = point
        inside = False
        
        for i in range(len(self.polygon)):
            j = (i + 1) % len(self.polygon)
            xi, yi = self.polygon[i]
            xj, yj = self.polygon[j]
            
            intersect = ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi) + xi)
            if intersect:
                inside = not inside
        
        return inside
    
    def is_vehicle_inside(self, vehicle: VehicleDetection, threshold: float = 0.5) -> bool:
        """Vérifie si un véhicule est dans la zone (par seuil de superposition)"""
        vehicle_center = vehicle.get_center()
        
        # Méthode 1: Point central
        if self.is_point_inside(vehicle_center):
            return True
        
        # Méthode 2: Superposition de bbox avec zone bounding box
        zone_bbox = self.get_bounding_box()
        vehicle_bbox = vehicle.bbox
        
        # Calcul de l'intersection
        x1 = max(zone_bbox[0], vehicle_bbox[0])
        y1 = max(zone_bbox[1], vehicle_bbox[1])
        x2 = min(zone_bbox[2], vehicle_bbox[2])
        y2 = min(zone_bbox[3], vehicle_bbox[3])
        
        if x2 <= x1 or y2 <= y1:
            return False
        
        intersection_area = (x2 - x1) * (y2 - y1)
        vehicle_area = vehicle.get_area()
        
        # Si plus de 50% du véhicule est dans la zone
        return (intersection_area / vehicle_area) >= threshold
    
    def get_bounding_box(self) -> Tuple[int, int, int, int]:
        """Retourne le bounding box de la zone"""
        if not self.polygon:
            return (0, 0, 0, 0)
        
        xs = [p[0] for p in self.polygon]
        ys = [p[1] for p in self.polygon]
        
        return (min(xs), min(ys), max(xs), max(ys))

@dataclass
class VehicleDetectorConfig:
    """Configuration du détecteur de véhicules"""
    
    # Modèle IA
    model_type: DetectionModelType = DetectionModelType.YOLOv8
    model_path: str = "models/yolov8n.pt"  # Par défaut YOLOv8 nano
    model_classes: List[int] = field(default_factory=lambda: [2, 3, 5, 7])  # COCO: car, motorcycle, bus, truck
    
    # Paramètres de détection
    confidence_threshold: float = 0.5
    iou_threshold: float = 0.45
    max_detections: int = 50
    
    # Tracking
    enable_tracking: bool = True
    tracker_type: str = "bytetrack"  # bytetrack, deepsort, botsort
    tracker_max_age: int = 30  # Frames avant de perdre un track
    
    # Détection de couleur
    enable_color_detection: bool = True
    color_classes: Dict[str, List[List[int]]] = field(default_factory=lambda: {
        "white": [[0, 0, 180], [180, 30, 255]],
        "black": [[0, 0, 0], [180, 255, 50]],
        "silver": [[0, 0, 150], [180, 30, 220]],
        "red": [[0, 100, 100], [10, 255, 255]],
        "blue": [[100, 100, 100], [140, 255, 255]],
        "green": [[40, 100, 100], [80, 255, 255]],
        "yellow": [[20, 100, 100], [40, 255, 255]],
        "brown": [[10, 50, 20], [20, 255, 150]]
    })
    
    # Zones de parking
    parking_zones: List[Dict] = field(default_factory=list)
    
    # Performance
    inference_size: int = 640
    half_precision: bool = True  # FP16
    gpu_enabled: bool = True
    
    # Temps réel
    real_time_mode: bool = True
    max_queue_size: int = 10
    processing_threads: int = 2
    
    # Alertes
    enable_occupancy_alerts: bool = True
    occupancy_alert_threshold: float = 0.8  # 80% d'occupation
    
    def validate(self) -> List[str]:
        """Valide la configuration"""
        errors = []
        
        if not os.path.exists(self.model_path):
            errors.append(f"Modèle non trouvé: {self.model_path}")
        
        if not 0 <= self.confidence_threshold <= 1:
            errors.append("confidence_threshold doit être entre 0 et 1")
        
        if not 0 <= self.iou_threshold <= 1:
            errors.append("iou_threshold doit être entre 0 et 1")
        
        if self.max_detections <= 0:
            errors.append("max_detections doit être positif")
        
        if self.inference_size <= 0:
            errors.append("inference_size doit être positif")
        
        return errors

# -------------------------------------------------------------------
# Utilitaires de traitement d'image
# -------------------------------------------------------------------

class VehicleImageProcessor:
    """Processeur d'images pour la détection de véhicules"""
    
    @staticmethod
    def extract_vehicle_roi(image: np.ndarray, bbox: List[int], padding: int = 10) -> np.ndarray:
        """
        Extrait la région d'intérêt d'un véhicule
        """
        h, w = image.shape[:2]
        
        x1 = max(0, bbox[0] - padding)
        y1 = max(0, bbox[1] - padding)
        x2 = min(w, bbox[2] + padding)
        y2 = min(h, bbox[3] + padding)
        
        if x2 <= x1 or y2 <= y1:
            return None
        
        return image[y1:y2, x1:x2]
    
    @staticmethod
    def detect_vehicle_color(image: np.ndarray, bbox: List[int]) -> VehicleColor:
        """
        Détecte la couleur dominante d'un véhicule
        """
        roi = VehicleImageProcessor.extract_vehicle_roi(image, bbox, padding=5)
        if roi is None or roi.size == 0:
            return VehicleColor.UNKNOWN
        
        # Convertir en HSV
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        
        # Masquer les parties trop sombres ou trop claires
        mask = cv2.inRange(hsv, np.array([0, 30, 30]), np.array([180, 255, 255]))
        
        # Calculer l'histogramme des couleurs
        hsv_masked = cv2.bitwise_and(hsv, hsv, mask=mask)
        
        # Aplatir l'image
        pixels = hsv_masked.reshape(-1, 3)
        pixels = pixels[pixels.any(axis=1)]  # Supprimer les pixels noirs
        
        if len(pixels) == 0:
            return VehicleColor.UNKNOWN
        
        # Moyenne des couleurs
        avg_hue = np.mean(pixels[:, 0])
        avg_sat = np.mean(pixels[:, 1])
        avg_val = np.mean(pixels[:, 2])
        
        # Classification par règles
        if avg_val < 50:
            return VehicleColor.BLACK
        elif avg_val > 200 and avg_sat < 30:
            return VehicleColor.WHITE
        elif avg_val > 150 and avg_sat < 50:
            return VehicleColor.SILVER
        elif avg_val > 150 and avg_sat < 80:
            return VehicleColor.GRAY
        elif 0 <= avg_hue <= 10 or 170 <= avg_hue <= 180:
            return VehicleColor.RED
        elif 100 <= avg_hue <= 140:
            return VehicleColor.BLUE
        elif 40 <= avg_hue <= 80:
            return VehicleColor.GREEN
        elif 20 <= avg_hue <= 40:
            return VehicleColor.YELLOW
        elif 10 <= avg_hue <= 20:
            return VehicleColor.BROWN
        else:
            return VehicleColor.UNKNOWN
    
    @staticmethod
    def estimate_vehicle_size(bbox: List[int], image_size: Tuple[int, int]) -> Tuple[str, float]:
        """
        Estime la taille relative du véhicule
        Retourne: (catégorie, taille_normalisée)
        """
        x1, y1, x2, y2 = bbox
        width = x2 - x1
        height = y2 - y1
        
        # Taille relative par rapport à l'image
        img_w, img_h = image_size
        rel_width = width / img_w
        rel_height = height / img_h
        rel_area = rel_width * rel_height
        
        # Catégorisation
        if rel_area > 0.1:  # Grande surface
            return "large", rel_area
        elif rel_area > 0.03:  # Moyenne
            return "medium", rel_area
        else:  # Petite
            return "small", rel_area
    
    @staticmethod
    def draw_vehicle_detection(image: np.ndarray, detection: VehicleDetection) -> np.ndarray:
        """
        Dessine une détection de véhicule sur l'image
        """
        result = image.copy()
        x1, y1, x2, y2 = detection.bbox
        
        # Couleur par type de véhicule
        colors = {
            VehicleType.CAR: (0, 255, 0),        # Vert
            VehicleType.MOTORCYCLE: (255, 0, 0), # Bleu
            VehicleType.TRUCK: (0, 0, 255),      # Rouge
            VehicleType.BUS: (255, 255, 0),      # Cyan
            VehicleType.VAN: (255, 0, 255),      # Magenta
            VehicleType.BICYCLE: (0, 255, 255),  # Jaune
            VehicleType.PEDESTRIAN: (128, 128, 128), # Gris
            VehicleType.OTHER: (128, 0, 128)     # Violet
        }
        
        color = colors.get(detection.vehicle_type, (255, 255, 255))
        
        # Dessiner le bounding box
        cv2.rectangle(result, (x1, y1), (x2, y2), color, 2)
        
        # Ajouter l'étiquette
        label = f"{detection.vehicle_type.value} {detection.confidence:.1%}"
        if detection.color != VehicleColor.UNKNOWN:
            label += f" [{detection.color.value}]"
        
        # Fond pour le texte
        (text_width, text_height), baseline = cv2.getTextSize(
            label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 2
        )
        
        cv2.rectangle(
            result, 
            (x1, y1 - text_height - 10),
            (x1 + text_width + 10, y1),
            color,
            -1
        )
        
        cv2.putText(
            result,
            label,
            (x1 + 5, y1 - 5),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (255, 255, 255),
            2
        )
        
        # Dessiner le centre et la direction
        center = detection.get_center()
        cv2.circle(result, center, 3, (0, 0, 255), -1)
        
        if detection.direction:
            dx, dy = detection.direction
            end_point = (int(center[0] + dx * 50), int(center[1] + dy * 50))
            cv2.arrowedLine(result, center, end_point, (0, 0, 255), 2)
        
        # Dessiner l'historique (trail)
        if detection.history:
            for i in range(1, len(detection.history)):
                cv2.line(result, detection.history[i-1], detection.history[i], 
                        (255, 0, 255), 1, cv2.LINE_AA)
        
        return result

# -------------------------------------------------------------------
# Détecteur de véhicules principal
# -------------------------------------------------------------------

class VehicleDetector:
    """
    Détecteur de véhicules principal utilisant YOLO
    """
    
    def __init__(self, config: VehicleDetectorConfig):
        """
        Initialise le détecteur de véhicules
        
        Args:
            config: Configuration du détecteur
        """
        self.config = config
        self.logger = get_logger("vehicle_detector")
        
        # Validation
        errors = config.validate()
        if errors:
            for error in errors:
                self.logger.error(f"Erreur configuration: {error}")
            raise ValueError("Configuration invalide")
        
        # Initialiser le modèle YOLO
        self.logger.info(f"Chargement du modèle: {config.model_path}")
        try:
            self.model = YOLO(config.model_path)
            self.logger.info(f"Modèle chargé: {self.model.model.names}")
        except Exception as e:
            self.logger.error(f"Erreur chargement modèle: {e}")
            raise
        
        # Classes COCO pour les véhicules
        self.coco_vehicle_classes = {
            2: VehicleType.CAR,        # car
            3: VehicleType.MOTORCYCLE, # motorcycle
            5: VehicleType.BUS,        # bus
            7: VehicleType.TRUCK,      # truck
            1: VehicleType.BICYCLE,    # bicycle
            0: VehicleType.PEDESTRIAN  # person
        }
        
        # Tracker
        self.tracker = None
        if config.enable_tracking:
            self._initialize_tracker()
        
        # Zones de parking
        self.parking_zones: Dict[str, ParkingZone] = {}
        self._initialize_parking_zones()
        
        # Compteurs et statistiques
        self.detection_count = 0
        self.vehicle_history: Dict[int, List[VehicleDetection]] = defaultdict(list)
        self.max_history_per_vehicle = 100
        
        # Métriques
        self.metrics = {
            "total_detections": 0,
            "avg_processing_time": 0,
            "fps": 0
        }
        
        # Threading pour traitement temps réel
        self.processing_queue = deque(maxlen=config.max_queue_size)
        self.processing_lock = threading.Lock()
        self.is_processing = False
        
        self.logger.info("Détecteur de véhicules initialisé")
    
    def _initialize_tracker(self):
        """Initialise le tracker selon la configuration"""
        tracker_config = {
            "tracker_type": self.config.tracker_type,
            "track_high_thresh": self.config.confidence_threshold,
            "track_low_thresh": 0.1,
            "new_track_thresh": 0.6,
            "match_thresh": 0.8,
            "frame_rate": 30,
            "track_buffer": self.config.tracker_max_age
        }
        
        try:
            # Utiliser le tracker intégré de YOLO
            if hasattr(self.model, 'tracker'):
                self.tracker = self.model.tracker
                self.logger.info(f"Tracker {self.config.tracker_type} initialisé")
            else:
                self.logger.warning("Tracker non disponible, désactivé")
                self.config.enable_tracking = False
        except Exception as e:
            self.logger.error(f"Erreur initialisation tracker: {e}")
            self.config.enable_tracking = False
    
    def _initialize_parking_zones(self):
        """Initialise les zones de parking depuis la configuration"""
        for zone_config in self.config.parking_zones:
            try:
                zone = ParkingZone(
                    zone_id=zone_config['id'],
                    name=zone_config.get('name', zone_config['id']),
                    polygon=[(int(p[0]), int(p[1])) for p in zone_config['polygon']],
                    capacity=zone_config.get('capacity', 1),
                    zone_type=zone_config.get('type', 'regular'),
                    metadata=zone_config.get('metadata', {})
                )
                self.parking_zones[zone.zone_id] = zone
                self.logger.info(f"Zone de parking chargée: {zone.name} (capacité: {zone.capacity})")
            except Exception as e:
                self.logger.error(f"Erreur chargement zone {zone_config.get('id', 'unknown')}: {e}")
    
    @error_handler()
    @retry_on_error(max_retries=2)
    def detect(self, image: np.ndarray, frame_id: Optional[int] = None) -> List[VehicleDetection]:
        """
        Détecte les véhicules dans une image
        
        Args:
            image: Image numpy array (BGR)
            frame_id: ID de la frame pour le tracking
            
        Returns:
            Liste des détections de véhicules
        """
        start_time = time.time()
        
        if image is None or image.size == 0:
            self.logger.warning("Image vide fournie")
            return []
        
        # Préparer l'image pour l'inférence
        img_h, img_w = image.shape[:2]
        
        # Exécuter l'inférence YOLO
        try:
            if self.config.enable_tracking and self.tracker:
                results = self.model.track(
                    image,
                    conf=self.config.confidence_threshold,
                    iou=self.config.iou_threshold,
                    classes=self.config.model_classes,
                    imgsz=self.config.inference_size,
                    half=self.config.half_precision,
                    verbose=False
                )
            else:
                results = self.model.predict(
                    image,
                    conf=self.config.confidence_threshold,
                    iou=self.config.iou_threshold,
                    classes=self.config.model_classes,
                    imgsz=self.config.inference_size,
                    half=self.config.half_precision,
                    verbose=False
                )
        except Exception as e:
            self.logger.error(f"Erreur inférence YOLO: {e}")
            return []
        
        detections = []
        
        if results and len(results) > 0:
            result = results[0]
            
            if result.boxes is not None:
                boxes = result.boxes.cpu().numpy()
                
                for box in boxes:
                    # Extraire les informations
                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                    confidence = float(box.conf[0])
                    class_id = int(box.cls[0])
                    track_id = int(box.id[0]) if hasattr(box, 'id') and box.id is not None else None
                    
                    # Mapper la classe COCO à notre enum
                    vehicle_type = self.coco_vehicle_classes.get(class_id, VehicleType.OTHER)
                    
                    # Créer la détection
                    detection = VehicleDetection(
                        vehicle_id=track_id or self._generate_vehicle_id(),
                        vehicle_type=vehicle_type,
                        confidence=confidence,
                        bbox=[x1, y1, x2, y2],
                        bbox_normalized=[x1/img_w, y1/img_h, x2/img_w, y2/img_h],
                        frame_id=frame_id
                    )
                    
                    # Détecter la couleur si activé
                    if self.config.enable_color_detection:
                        detection.color = VehicleImageProcessor.detect_vehicle_color(image, detection.bbox)
                    
                    # Mettre à jour l'historique si tracking
                    if track_id is not None:
                        self._update_vehicle_history(detection)
                    
                    # Assigner à une zone de parking
                    self._assign_to_parking_zone(detection)
                    
                    detections.append(detection)
        
        # Mettre à jour les métriques
        processing_time = time.time() - start_time
        self._update_metrics(len(detections), processing_time)
        
        return detections
    
    def _generate_vehicle_id(self) -> int:
        """Génère un ID unique pour un véhicule"""
        self.detection_count += 1
        return self.detection_count
    
    def _update_vehicle_history(self, detection: VehicleDetection):
        """Met à jour l'historique d'un véhicule"""
        vehicle_id = detection.vehicle_id
        
        if vehicle_id not in self.vehicle_history:
            self.vehicle_history[vehicle_id] = []
        
        # Ajouter la détection actuelle
        self.vehicle_history[vehicle_id].append(detection)
        
        # Garder seulement l'historique récent
        if len(self.vehicle_history[vehicle_id]) > self.max_history_per_vehicle:
            self.vehicle_history[vehicle_id] = self.vehicle_history[vehicle_id][-self.max_history_per_vehicle:]
    
    def _assign_to_parking_zone(self, detection: VehicleDetection):
        """Assigne un véhicule à une zone de parking"""
        for zone_id, zone in self.parking_zones.items():
            if zone.is_vehicle_inside(detection):
                detection.zone_id = zone_id
                
                # Vérifier si le véhicule n'est pas déjà dans la liste
                if not any(v.vehicle_id == detection.vehicle_id for v in zone.vehicles):
                    zone.vehicles.append(detection)
                    
                    # Mettre à jour l'occupation
                    zone.occupied = len(zone.vehicles)
                    zone.available = zone.capacity - zone.occupied
                    
                    # Vérifier les alertes d'occupation
                    if (self.config.enable_occupancy_alerts and 
                        zone.capacity > 0 and 
                        zone.occupied / zone.capacity >= self.config.occupancy_alert_threshold):
                        self.logger.warning(
                            f"Zone {zone.name} à {zone.occupied}/{zone.capacity} "
                            f"({zone.occupied/zone.capacity:.1%})"
                        )
                break
    
    def _update_metrics(self, num_detections: int, processing_time: float):
        """Met à jour les métriques de performance"""
        self.metrics["total_detections"] += num_detections
        
        # Temps moyen de traitement
        if self.metrics["avg_processing_time"] == 0:
            self.metrics["avg_processing_time"] = processing_time
        else:
            # Mise à jour incrémentale
            self.metrics["avg_processing_time"] = (
                0.9 * self.metrics["avg_processing_time"] + 0.1 * processing_time
            )
        
        # FPS estimé
        if processing_time > 0:
            self.metrics["fps"] = 1.0 / processing_time
    
    def process_video(self, video_path: str, output_path: Optional[str] = None) -> Dict[str, Any]:
        """
        Traite une vidéo complète pour détecter les véhicules
        
        Args:
            video_path: Chemin de la vidéo d'entrée
            output_path: Chemin pour la vidéo annotée (optionnel)
            
        Returns:
            Statistiques de traitement
        """
        self.logger.info(f"Traitement vidéo: {video_path}")
        
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            raise ValueError(f"Impossible d'ouvrir la vidéo: {video_path}")
        
        # Informations vidéo
        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        
        self.logger.info(f"Vidéo: {width}x{height} @ {fps:.1f} FPS ({total_frames} frames)")
        
        # Writer pour la sortie si demandé
        writer = None
        if output_path:
            fourcc = cv2.VideoWriter_fourcc(*'mp4v')
            writer = cv2.VideoWriter(output_path, fourcc, fps, (width, height))
        
        # Statistiques
        stats = {
            "total_frames": total_frames,
            "processed_frames": 0,
            "total_vehicles": 0,
            "vehicle_types": defaultdict(int),
            "zones_occupancy": {},
            "start_time": time.time()
        }
        
        frame_count = 0
        
        try:
            while True:
                ret, frame = cap.read()
                if not ret:
                    break
                
                # Détecter les véhicules
                detections = self.detect(frame, frame_id=frame_count)
                
                # Mettre à jour les statistiques
                stats["processed_frames"] += 1
                stats["total_vehicles"] += len(detections)
                
                for detection in detections:
                    vehicle_type = detection.vehicle_type.value
                    stats["vehicle_types"][vehicle_type] += 1
                
                # Annoter l'image si nécessaire
                if writer or output_path:
                    annotated_frame = self.draw_detections(frame, detections)
                    if writer:
                        writer.write(annotated_frame)
                    else:
                        # Juste pour le debug
                        pass
                
                # Mettre à jour l'occupation des zones
                for zone_id, zone in self.parking_zones.items():
                    stats["zones_occupancy"][zone_id] = {
                        "occupied": zone.occupied,
                        "available": zone.available,
                        "capacity": zone.capacity
                    }
                
                frame_count += 1
                
                # Log de progression
                if frame_count % 100 == 0:
                    progress = (frame_count / total_frames) * 100
                    self.logger.info(f"Progression: {frame_count}/{total_frames} ({progress:.1f}%)")
        
        finally:
            cap.release()
            if writer:
                writer.release()
            
            # Finaliser les statistiques
            stats["end_time"] = time.time()
            stats["total_duration"] = stats["end_time"] - stats["start_time"]
            stats["processing_fps"] = stats["processed_frames"] / stats["total_duration"]
            
            self.logger.info(f"Traitement terminé: {stats['processed_frames']} frames en {stats['total_duration']:.1f}s")
            self.logger.info(f"Véhicules détectés: {stats['total_vehicles']}")
            
            return stats
    
    def draw_detections(self, image: np.ndarray, detections: List[VehicleDetection]) -> np.ndarray:
        """
        Dessine les détections sur l'image
        
        Args:
            image: Image originale
            detections: Liste des détections
            
        Returns:
            Image annotée
        """
        result = image.copy()
        
        # Dessiner chaque détection
        for detection in detections:
            result = VehicleImageProcessor.draw_vehicle_detection(result, detection)
        
        # Dessiner les zones de parking
        result = self.draw_parking_zones(result)
        
        # Ajouter des informations statistiques
        result = self.draw_statistics(result, detections)
        
        return result
    
    def draw_parking_zones(self, image: np.ndarray) -> np.ndarray:
        """Dessine les zones de parking sur l'image"""
        result = image.copy()
        
        for zone_id, zone in self.parking_zones.items():
            if len(zone.polygon) < 3:
                continue
            
            # Couleur selon l'occupation
            if zone.occupied >= zone.capacity:
                color = (0, 0, 255)  # Rouge (plein)
            elif zone.occupied > 0:
                color = (0, 255, 255)  # Jaune (partiellement occupé)
            else:
                color = (0, 255, 0)  # Vert (vide)
            
            # Dessiner le polygone
            pts = np.array(zone.polygon, np.int32)
            pts = pts.reshape((-1, 1, 2))
            
            cv2.polylines(result, [pts], True, color, 2)
            
            # Remplir avec transparence
            overlay = result.copy()
            cv2.fillPoly(overlay, [pts], color)
            cv2.addWeighted(overlay, 0.2, result, 0.8, 0, result)
            
            # Ajouter l'étiquette de la zone
            if zone.polygon:
                x_coords = [p[0] for p in zone.polygon]
                y_coords = [p[1] for p in zone.polygon]
                center_x = int(sum(x_coords) / len(x_coords))
                center_y = int(sum(y_coords) / len(y_coords))
                
                label = f"{zone.name}: {zone.occupied}/{zone.capacity}"
                cv2.putText(
                    result, label,
                    (center_x - 60, center_y),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5, (255, 255, 255), 2
                )
        
        return result
    
    def draw_statistics(self, image: np.ndarray, detections: List[VehicleDetection]) -> np.ndarray:
        """Ajoute des statistiques à l'image"""
        result = image.copy()
        h, w = result.shape[:2]
        
        # Statistiques par type
        type_counts = {}
        for detection in detections:
            vtype = detection.vehicle_type.value
            type_counts[vtype] = type_counts.get(vtype, 0) + 1
        
        # Créer le panneau de statistiques
        y_start = 30
        line_height = 25
        
        # Fond semi-transparent
        overlay = result.copy()
        cv2.rectangle(overlay, (10, 10), (250, 150), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.7, result, 0.3, 0, result)
        
        # Titre
        cv2.putText(
            result, "📊 STATISTIQUES VÉHICULES",
            (15, y_start),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6, (255, 255, 255), 2
        )
        
        y_start += line_height
        
        # Total
        cv2.putText(
            result, f"Total: {len(detections)} véhicules",
            (15, y_start),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5, (255, 255, 255), 1
        )
        y_start += line_height
        
        # Par type
        for vtype, count in type_counts.items():
            cv2.putText(
                result, f"- {vtype}: {count}",
                (25, y_start),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.4, (200, 200, 200), 1
            )
            y_start += 20
        
        # FPS
        fps_text = f"FPS: {self.metrics['fps']:.1f}"
        cv2.putText(
            result, fps_text,
            (15, h - 20),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5, (0, 255, 255), 2
        )
        
        return result
    
    def get_vehicle_statistics(self, window_minutes: int = 60) -> Dict[str, Any]:
        """Récupère les statistiques des véhicules"""
        cutoff_time = time.time() - (window_minutes * 60)
        
        # Filtrer les détections récentes
        recent_detections = []
        for vehicle_history in self.vehicle_history.values():
            recent = [d for d in vehicle_history if d.timestamp >= cutoff_time]
            recent_detections.extend(recent)
        
        # Calculer les statistiques
        type_counts = defaultdict(int)
        color_counts = defaultdict(int)
        zone_counts = defaultdict(int)
        
        for detection in recent_detections:
            type_counts[detection.vehicle_type.value] += 1
            color_counts[detection.color.value] += 1
            if detection.zone_id:
                zone_counts[detection.zone_id] += 1
        
        # Occupation des zones
        zone_occupancy = {}
        for zone_id, zone in self.parking_zones.items():
            zone_occupancy[zone_id] = {
                "name": zone.name,
                "occupied": zone.occupied,
                "available": zone.available,
                "capacity": zone.capacity,
                "occupancy_rate": zone.occupied / zone.capacity if zone.capacity > 0 else 0
            }
        
        return {
            "total_vehicles": len(recent_detections),
            "by_type": dict(type_counts),
            "by_color": dict(color_counts),
            "by_zone": dict(zone_counts),
            "zone_occupancy": zone_occupancy,
            "window_minutes": window_minutes,
            "timestamp": time.time()
        }
    
    def add_parking_zone(self, zone_config: Dict[str, Any]) -> bool:
        """Ajoute une nouvelle zone de parking"""
        try:
            zone = ParkingZone(
                zone_id=zone_config['id'],
                name=zone_config.get('name', zone_config['id']),
                polygon=[(int(p[0]), int(p[1])) for p in zone_config['polygon']],
                capacity=zone_config.get('capacity', 1),
                zone_type=zone_config.get('type', 'regular'),
                metadata=zone_config.get('metadata', {})
            )
            
            self.parking_zones[zone.zone_id] = zone
            self.logger.info(f"Zone ajoutée: {zone.name}")
            return True
            
        except Exception as e:
            self.logger.error(f"Erreur ajout zone: {e}")
            return False
    
    def remove_parking_zone(self, zone_id: str) -> bool:
        """Supprime une zone de parking"""
        if zone_id in self.parking_zones:
            zone_name = self.parking_zones[zone_id].name
            del self.parking_zones[zone_id]
            self.logger.info(f"Zone supprimée: {zone_name}")
            return True
        return False
    
    def clear_zones(self):
        """Vide toutes les zones de parking"""
        self.parking_zones.clear()
        self.logger.info("Toutes les zones ont été effacées")

# -------------------------------------------------------------------
# Fabrique simplifiée
# -------------------------------------------------------------------

def create_vehicle_detector(config_dict: Dict[str, Any]) -> VehicleDetector:
    """
    Crée un détecteur de véhicules à partir d'un dictionnaire de configuration
    
    Args:
        config_dict: Configuration au format dictionnaire
        
    Returns:
        Instance de VehicleDetector
    """
    config = VehicleDetectorConfig(**config_dict)
    return VehicleDetector(config)

def load_config_from_file(config_path: str) -> VehicleDetectorConfig:
    """
    Charge la configuration depuis un fichier JSON ou YAML
    
    Args:
        config_path: Chemin du fichier de configuration
        
    Returns:
        Configuration chargée
    """
    config_path = Path(config_path)
    
    if not config_path.exists():
        raise FileNotFoundError(f"Fichier de configuration non trouvé: {config_path}")
    
    if config_path.suffix.lower() in ['.json', '.jsonc']:
        with open(config_path, 'r', encoding='utf-8') as f:
            config_data = json.load(f)
    elif config_path.suffix.lower() in ['.yaml', '.yml']:
        with open(config_path, 'r', encoding='utf-8') as f:
            config_data = yaml.safe_load(f)
    else:
        raise ValueError(f"Format non supporté: {config_path.suffix}")
    
    return VehicleDetectorConfig(**config_data)

# -------------------------------------------------------------------
# Test et démonstration
# -------------------------------------------------------------------

def test_vehicle_detector():
    """Test du détecteur de véhicules"""
    print("🚗 TEST DU DÉTECTEUR DE VÉHICULES")
    print("=" * 60)
    
    # Configuration de test
    config = VehicleDetectorConfig(
        model_path="yolov8n.pt",  # Modèle YOLOv8 nano
        confidence_threshold=0.3,
        enable_tracking=True,
        
        # Zones de parking de test
        parking_zones=[
            {
                "id": "zone_a",
                "name": "Zone A - Entrée",
                "polygon": [[100, 100], [400, 100], [400, 300], [100, 300]],
                "capacity": 5,
                "type": "regular"
            },
            {
                "id": "zone_b",
                "name": "Zone B - Handicapé",
                "polygon": [[450, 100], [700, 100], [700, 300], [450, 300]],
                "capacity": 2,
                "type": "disabled"
            }
        ]
    )
    
    try:
        # Créer le détecteur
        detector = VehicleDetector(config)
        
        # Créer une image de test avec des véhicules
        test_image = np.zeros((480, 800, 3), dtype=np.uint8)
        test_image.fill(50)  # Fond gris
        
        # Dessiner quelques véhicules de test
        # Voiture rouge
        cv2.rectangle(test_image, (150, 150), (250, 250), (0, 0, 200), -1)
        # Moto bleue
        cv2.rectangle(test_image, (350, 180), (380, 230), (200, 0, 0), -1)
        # Camion vert
        cv2.rectangle(test_image, (500, 120), (650, 280), (0, 200, 0), -1)
        
        # Zones de parking (déjà dessinées par le détecteur)
        
        print(f"Image de test: {test_image.shape[1]}x{test_image.shape[0]}")
        print(f"Zones de parking configurées: {len(detector.parking_zones)}")
        
        print("\n⏳ Détection des véhicules...")
        start_time = time.time()
        
        detections = detector.detect(test_image, frame_id=1)
        
        processing_time = time.time() - start_time
        
        print(f"✅ Détection terminée en {processing_time*1000:.1f}ms")
        print(f"\n📊 Résultats:")
        print(f"  - Véhicules détectés: {len(detections)}")
        
        for i, detection in enumerate(detections):
            print(f"  {i+1}. {detection.vehicle_type.value} "
                  f"(confiance: {detection.confidence:.1%}, "
                  f"couleur: {detection.color.value})")
            
            if detection.zone_id:
                zone = detector.parking_zones.get(detection.zone_id)
                if zone:
                    print(f"     🅿️  Zone: {zone.name}")
        
        # Test des statistiques
        print("\n📈 Statistiques des zones:")
        for zone_id, zone in detector.parking_zones.items():
            print(f"  - {zone.name}: {zone.occupied}/{zone.capacity} "
                  f"({zone.occupied/zone.capacity:.0%} occupé)")
        
        # Test de visualisation
        print("\n🎨 Test de visualisation...")
        viz_image = detector.draw_detections(test_image, detections)
        
        # Sauvegarder l'image
        output_path = "test_vehicles.jpg"
        cv2.imwrite(output_path, viz_image)
        print(f"  Image sauvegardée: {output_path}")
        
        # Générer un rapport
        print("\n📋 Génération de statistiques...")
        stats = detector.get_vehicle_statistics(window_minutes=60)
        print(f"  - Véhicules récents: {stats['total_vehicles']}")
        print(f"  - Occupation: {stats['zone_occupancy']}")
        
        # Métriques de performance
        print(f"\n⚡ Performance:")
        print(f"  - FPS: {detector.metrics['fps']:.1f}")
        print(f"  - Temps moyen: {detector.metrics['avg_processing_time']*1000:.1f}ms")
        
        print("\n✅ Test terminé avec succès")
        
    except Exception as e:
        print(f"❌ Erreur lors du test: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_vehicle_detector()