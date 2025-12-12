"""
safety_check.py - Vérification des équipements de sécurité
======================================================

Détection et vérification des équipements de sécurité :
- Détection des gilets de sécurité (couleur orange/jaune)
- Détection des casques
- Détection des chaussures de sécurité
- Analyse de posture et comportement
- Intégration avec le système de détection
"""

import os
import sys
import time
import json
import logging
import threading
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple, Union, Callable
from dataclasses import dataclass, field, asdict
from enum import Enum
import warnings

import cv2
import numpy as np
from scipy import ndimage
import colorsys

# Import des utilitaires
try:
    # Try relative import first (when run as module)
    from ..utils import (
        get_logger, error_handler, retry_on_error,
        format_duration
    )
    from ..utils import Timer
    # Import MetricsCollector from core/utils.py specifically
    from ..core.utils import MetricsCollector
except ImportError:
    # Handle direct execution
    try:
        from utils.logging_utils import get_logger, error_handler, retry_on_error
        from utils.format_utils import format_duration
        from core.utils import MetricsCollector
        from utils import Timer
    except ImportError:
        # Last resort: add parent directory to path
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).parent.parent))
        from utils.logging_utils import get_logger, error_handler, retry_on_error
        from utils.format_utils import format_duration
        from core.utils import MetricsCollector
        from utils import Timer

# -------------------------------------------------------------------
# Types et Enums
# -------------------------------------------------------------------

class SafetyEquipment(Enum):
    """Équipements de sécurité"""
    SAFETY_VEST = "safety_vest"      # Gilet de sécurité
    HELMET = "helmet"                # Casque
    SAFETY_SHOES = "safety_shoes"    # Chaussures de sécurité
    GLOVES = "gloves"                # Gants
    GLASSES = "safety_glasses"       # Lunettes de sécurité
    EAR_PROTECTION = "ear_protection" # Protection auditive

class SafetyStatus(Enum):
    """Statuts de sécurité"""
    COMPLIANT = "compliant"          # Conforme
    NON_COMPLIANT = "non_compliant"  # Non conforme
    PARTIAL = "partial"              # Partiellement conforme
    UNKNOWN = "unknown"              # Indéterminé

class SafetyLevel(Enum):
    """Niveaux de sécurité"""
    CRITICAL = "critical"    # Absence d'équipement critique
    HIGH = "high"           # Équipement partiellement manquant
    MEDIUM = "medium"       # Équipement secondaire manquant
    LOW = "low"             # Conforme avec remarques

# -------------------------------------------------------------------
# Classes de données
# -------------------------------------------------------------------

@dataclass
class EquipmentDetection:
    """Détection d'un équipement de sécurité"""
    equipment_type: SafetyEquipment
    confidence: float
    bbox: List[float]  # [x1, y1, x2, y2] normalisé 0-1
    bbox_pixels: List[int]  # [x1, y1, x2, y2] en pixels
    color_dominant: Optional[Tuple[int, int, int]] = None  # RGB
    color_percentage: float = 0.0  # Pourcentage de la couleur dominante
    
    def to_dict(self) -> Dict[str, Any]:
        """Convertit en dictionnaire"""
        return {
            "equipment_type": self.equipment_type.value,
            "confidence": float(self.confidence),
            "bbox": [float(x) for x in self.bbox],
            "bbox_pixels": self.bbox_pixels,
            "color_dominant": self.color_dominant,
            "color_percentage": float(self.color_percentage)
        }

@dataclass
class PersonSafetyCheck:
    """Résultat de vérification de sécurité pour une personne"""
    person_id: int  # ID de la personne (tracking)
    person_bbox: List[int]  # [x1, y1, x2, y2]
    
    # Équipements détectés
    detected_equipment: List[EquipmentDetection] = field(default_factory=list)
    
    # Statut
    safety_status: SafetyStatus = SafetyStatus.UNKNOWN
    safety_level: SafetyLevel = SafetyLevel.LOW
    compliance_score: float = 0.0  # 0-1
    
    # Détails
    missing_equipment: List[SafetyEquipment] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    
    # Métadonnées
    timestamp: float = field(default_factory=time.time)
    camera_id: str = "unknown"
    frame_id: Optional[int] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convertit en dictionnaire"""
        return {
            "person_id": self.person_id,
            "person_bbox": self.person_bbox,
            "detected_equipment": [eq.to_dict() for eq in self.detected_equipment],
            "safety_status": self.safety_status.value,
            "safety_level": self.safety_level.value,
            "compliance_score": float(self.compliance_score),
            "missing_equipment": [eq.value for eq in self.missing_equipment],
            "warnings": self.warnings,
            "timestamp": self.timestamp,
            "camera_id": self.camera_id,
            "frame_id": self.frame_id
        }

@dataclass
class SafetyConfig:
    """Configuration de la vérification de sécurité"""
    # Gilets de sécurité
    vest_enabled: bool = True
    vest_required: bool = True
    vest_confidence_threshold: float = 0.6
    vest_color_ranges: List[Dict] = field(default_factory=lambda: [
        # Orange/jaune (gilets standards)
        {"name": "orange", "hsv_low": [10, 100, 100], "hsv_high": [25, 255, 255]},
        {"name": "yellow", "hsv_low": [20, 100, 100], "hsv_high": [35, 255, 255]},
        # Rouge (gilets haute visibilité)
        {"name": "red", "hsv_low": [0, 100, 100], "hsv_high": [10, 255, 255]},
        # Vert fluo
        {"name": "green", "hsv_low": [40, 100, 100], "hsv_high": [80, 255, 255]},
    ])
    vest_min_area_ratio: float = 0.1  # 10% de la zone de la personne
    vest_min_pixel_count: int = 100
    
    # Casques
    helmet_enabled: bool = True
    helmet_required: bool = True
    helmet_confidence_threshold: float = 0.5
    helmet_color_ranges: List[Dict] = field(default_factory=lambda: [
        # Blanc, jaune, orange, rouge
        {"name": "white", "hsv_low": [0, 0, 200], "hsv_high": [180, 50, 255]},
        {"name": "yellow", "hsv_low": [20, 100, 100], "hsv_high": [35, 255, 255]},
        {"name": "orange", "hsv_low": [10, 100, 100], "hsv_high": [25, 255, 255]},
        {"name": "red", "hsv_low": [0, 100, 100], "hsv_high": [10, 255, 255]},
    ])
    helmet_search_region: List[float] = field(default_factory=lambda: [0.2, 0.0, 0.8, 0.3])  # [x1, y1, x2, y2] relatif
    
    # Chaussures de sécurité
    shoes_enabled: bool = True
    shoes_required: bool = True
    shoes_confidence_threshold: float = 0.4
    shoes_color_ranges: List[Dict] = field(default_factory=lambda: [
        # Noir, marron, bleu
        {"name": "black", "hsv_low": [0, 0, 0], "hsv_high": [180, 255, 50]},
        {"name": "brown", "hsv_low": [10, 50, 20], "hsv_high": [20, 255, 150]},
        {"name": "blue", "hsv_low": [100, 50, 50], "hsv_high": [140, 255, 255]},
    ])
    shoes_search_region: List[float] = field(default_factory=lambda: [0.3, 0.7, 0.7, 1.0])  # Bas du corps
    
    # Traitement d'image
    min_person_height: int = 100  # pixels
    roi_padding: int = 10  # pixels autour de la personne
    blur_kernel_size: int = 5
    morph_kernel_size: int = 3
    
    # Performance
    enable_multiprocessing: bool = False
    max_workers: int = 4
    
    # Alertes
    alert_on_missing_vest: bool = True
    alert_on_missing_helmet: bool = True
    alert_on_missing_shoes: bool = False  # Moins critique
    
    def validate(self) -> List[str]:
        """Valide la configuration"""
        errors = []
        
        if not 0 <= self.vest_confidence_threshold <= 1:
            errors.append("vest_confidence_threshold doit être entre 0 et 1")
        
        if not 0 <= self.helmet_confidence_threshold <= 1:
            errors.append("helmet_confidence_threshold doit être entre 0 et 1")
        
        if not 0 <= self.shoes_confidence_threshold <= 1:
            errors.append("shoes_confidence_threshold doit être entre 0 et 1")
        
        if self.min_person_height <= 0:
            errors.append("min_person_height doit être positif")
        
        return errors

# -------------------------------------------------------------------
# Utilitaires de traitement d'image
# -------------------------------------------------------------------

class ImageProcessor:
    """Processeur d'images pour la détection d'équipements"""
    
    @staticmethod
    def extract_roi(image: np.ndarray, bbox: List[int], padding: int = 0) -> np.ndarray:
        """
        Extrait une région d'intérêt (ROI) d'une image
        
        Args:
            image: Image source
            bbox: [x1, y1, x2, y2]
            padding: Padding en pixels
            
        Returns:
            ROI extraite
        """
        h, w = image.shape[:2]
        
        # Appliquer le padding
        x1 = max(0, bbox[0] - padding)
        y1 = max(0, bbox[1] - padding)
        x2 = min(w, bbox[2] + padding)
        y2 = min(h, bbox[3] + padding)
        
        # Vérifier les dimensions
        if x2 <= x1 or y2 <= y1:
            return None
        
        return image[y1:y2, x1:x2]
    
    @staticmethod
    def bbox_to_relative(bbox: List[int], image_size: Tuple[int, int]) -> List[float]:
        """
        Convertit un bbox absolu en relatif (0-1)
        
        Args:
            bbox: [x1, y1, x2, y2] en pixels
            image_size: (width, height)
            
        Returns:
            bbox relatif [x1, y1, x2, y2]
        """
        w, h = image_size
        return [
            bbox[0] / w,
            bbox[1] / h,
            bbox[2] / w,
            bbox[3] / h
        ]
    
    @staticmethod
    def relative_to_bbox(bbox_rel: List[float], image_size: Tuple[int, int]) -> List[int]:
        """
        Convertit un bbox relatif en absolu
        
        Args:
            bbox_rel: [x1, y1, x2, y2] relatif (0-1)
            image_size: (width, height)
            
        Returns:
            bbox absolu [x1, y1, x2, y2] en pixels
        """
        w, h = image_size
        return [
            int(bbox_rel[0] * w),
            int(bbox_rel[1] * h),
            int(bbox_rel[2] * w),
            int(bbox_rel[3] * h)
        ]
    
    @staticmethod
    def apply_morphology(image: np.ndarray, kernel_size: int = 3) -> np.ndarray:
        """
        Applique un traitement morphologique
        
        Args:
            image: Image binaire
            kernel_size: Taille du kernel
            
        Returns:
            Image traitée
        """
        kernel = np.ones((kernel_size, kernel_size), np.uint8)
        
        # Ouverture pour supprimer le bruit
        image = cv2.morphologyEx(image, cv2.MORPH_OPEN, kernel)
        
        # Fermeture pour combler les trous
        image = cv2.morphologyEx(image, cv2.MORPH_CLOSE, kernel)
        
        return image
    
    @staticmethod
    def find_color_regions(image: np.ndarray, 
                          hsv_low: List[int], 
                          hsv_high: List[int],
                          min_area: int = 50) -> List[List[int]]:
        """
        Trouve les régions d'une couleur spécifique
        
        Args:
            image: Image BGR
            hsv_low: Bornes HSV inférieures [H, S, V]
            hsv_high: Bornes HSV supérieures [H, S, V]
            min_area: Aire minimale des régions
            
        Returns:
            Liste de bounding boxes [x1, y1, x2, y2]
        """
        # Convertir en HSV
        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
        
        # Créer le masque
        lower = np.array(hsv_low)
        upper = np.array(hsv_high)
        mask = cv2.inRange(hsv, lower, upper)
        
        # Traitement morphologique
        kernel = np.ones((5, 5), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        
        # Trouver les contours
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        regions = []
        for contour in contours:
            area = cv2.contourArea(contour)
            if area >= min_area:
                x, y, w, h = cv2.boundingRect(contour)
                regions.append([x, y, x + w, y + h])
        
        return regions
    
    @staticmethod
    def calculate_color_percentage(image: np.ndarray, 
                                 hsv_low: List[int], 
                                 hsv_high: List[int]) -> float:
        """
        Calcule le pourcentage d'une couleur dans une image
        
        Args:
            image: Image BGR
            hsv_low: Bornes HSV inférieures
            hsv_high: Bornes HSV supérieures
            
        Returns:
            Pourcentage (0-1)
        """
        if image is None or image.size == 0:
            return 0.0
        
        # Convertir en HSV
        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
        
        # Créer le masque
        lower = np.array(hsv_low)
        upper = np.array(hsv_high)
        mask = cv2.inRange(hsv, lower, upper)
        
        # Calculer le pourcentage
        total_pixels = image.shape[0] * image.shape[1]
        if total_pixels == 0:
            return 0.0
        
        colored_pixels = np.count_nonzero(mask)
        return colored_pixels / total_pixels
    
    @staticmethod
    def get_dominant_color(image: np.ndarray, mask: Optional[np.ndarray] = None) -> Tuple[int, int, int]:
        """
        Trouve la couleur dominante dans une image
        
        Args:
            image: Image BGR
            mask: Masque optionnel
            
        Returns:
            Couleur dominante (B, G, R)
        """
        if image is None or image.size == 0:
            return (0, 0, 0)
        
        # Aplatir l'image
        if mask is not None:
            pixels = image[mask > 0]
        else:
            pixels = image.reshape(-1, 3)
        
        if len(pixels) == 0:
            return (0, 0, 0)
        
        # Calculer la moyenne
        dominant_color = np.mean(pixels, axis=0).astype(int)
        
        return (int(dominant_color[0]), int(dominant_color[1]), int(dominant_color[2]))

# -------------------------------------------------------------------
# Détecteurs d'équipements
# -------------------------------------------------------------------

class SafetyVestDetector:
    """Détecteur de gilets de sécurité"""
    
    def __init__(self, config: SafetyConfig):
        self.config = config
        self.logger = get_logger("safety_vest_detector")
    
    def detect(self, person_roi: np.ndarray, person_bbox: List[int]) -> Optional[EquipmentDetection]:
        """
        Détecte un gilet de sécurité
        
        Args:
            person_roi: ROI de la personne
            person_bbox: Bbox de la personne dans l'image originale
            
        Returns:
            Détection du gilet ou None
        """
        if person_roi is None or person_roi.size == 0:
            return None
        
        h, w = person_roi.shape[:2]
        
        # Zone de recherche pour le gilet (haut du corps)
        vest_zone = person_roi[0:int(h * 0.6), :]
        
        if vest_zone.size == 0:
            return None
        
        best_detection = None
        max_confidence = 0.0
        
        # Tester chaque gamme de couleurs
        for color_range in self.config.vest_color_ranges:
            hsv_low = color_range["hsv_low"]
            hsv_high = color_range["hsv_high"]
            
            # Calculer le pourcentage de la couleur
            color_percentage = ImageProcessor.calculate_color_percentage(vest_zone, hsv_low, hsv_high)
            
            # Si le pourcentage est significatif
            if color_percentage > self.config.vest_min_area_ratio:
                # Trouver les régions de cette couleur
                regions = ImageProcessor.find_color_regions(
                    vest_zone, hsv_low, hsv_high, 
                    min_area=self.config.vest_min_pixel_count
                )
                
                for region in regions:
                    # Calculer la confiance basée sur la taille et la position
                    region_area = (region[2] - region[0]) * (region[3] - region[1])
                    vest_area_ratio = region_area / (w * h)
                    
                    if vest_area_ratio >= self.config.vest_min_area_ratio:
                        # La région est dans la bonne zone (haut du corps)
                        region_center_y = (region[1] + region[3]) / 2
                        vertical_position = region_center_y / h
                        
                        # Le gilet devrait être dans la moitié supérieure
                        position_score = max(0, 1.0 - abs(vertical_position - 0.25) / 0.5)
                        
                        # Confiance combinée
                        confidence = color_percentage * 0.7 + position_score * 0.3
                        
                        if confidence > max_confidence and confidence >= self.config.vest_confidence_threshold:
                            max_confidence = confidence
                            
                            # Convertir en coordonnées de l'image originale
                            region_abs = [
                                person_bbox[0] + region[0],
                                person_bbox[1] + region[1],
                                person_bbox[0] + region[2],
                                person_bbox[1] + region[3]
                            ]
                            
                            # Trouver la couleur dominante
                            region_roi = vest_zone[region[1]:region[3], region[0]:region[2]]
                            mask = cv2.inRange(
                                cv2.cvtColor(region_roi, cv2.COLOR_BGR2HSV),
                                np.array(hsv_low),
                                np.array(hsv_high)
                            )
                            dominant_color = ImageProcessor.get_dominant_color(region_roi, mask)
                            
                            best_detection = EquipmentDetection(
                                equipment_type=SafetyEquipment.SAFETY_VEST,
                                confidence=confidence,
                                bbox=ImageProcessor.bbox_to_relative(region_abs, (w, h)),
                                bbox_pixels=region_abs,
                                color_dominant=dominant_color,
                                color_percentage=color_percentage
                            )
        
        return best_detection

class HelmetDetector:
    """Détecteur de casques"""
    
    def __init__(self, config: SafetyConfig):
        self.config = config
        self.logger = get_logger("helmet_detector")
    
    def detect(self, person_roi: np.ndarray, person_bbox: List[int]) -> Optional[EquipmentDetection]:
        """
        Détecte un casque
        
        Args:
            person_roi: ROI de la personne
            person_bbox: Bbox de la personne dans l'image originale
            
        Returns:
            Détection du casque ou None
        """
        if person_roi is None or person_roi.size == 0:
            return None
        
        h, w = person_roi.shape[:2]
        
        # Zone de recherche pour le casque (haut de la tête)
        head_region_rel = self.config.helmet_search_region
        head_region = [
            int(head_region_rel[0] * w),
            int(head_region_rel[1] * h),
            int(head_region_rel[2] * w),
            int(head_region_rel[3] * h)
        ]
        
        head_roi = person_roi[head_region[1]:head_region[3], head_region[0]:head_region[2]]
        
        if head_roi.size == 0:
            return None
        
        best_detection = None
        max_confidence = 0.0
        
        # Tester chaque gamme de couleurs
        for color_range in self.config.helmet_color_ranges:
            hsv_low = color_range["hsv_low"]
            hsv_high = color_range["hsv_high"]
            
            # Calculer le pourcentage de la couleur
            color_percentage = ImageProcessor.calculate_color_percentage(head_roi, hsv_low, hsv_high)
            
            if color_percentage > 0.1:  # Seuil basique
                # Trouver les régions de cette couleur
                regions = ImageProcessor.find_color_regions(
                    head_roi, hsv_low, hsv_high, 
                    min_area=20  # Les casques peuvent être petits
                )
                
                for region in regions:
                    # Le casque devrait être approximativement circulaire/ovale
                    region_w = region[2] - region[0]
                    region_h = region[3] - region[1]
                    aspect_ratio = region_w / max(region_h, 1)
                    
                    # Ratio d'aspect typique d'un casque (0.8-1.2)
                    aspect_score = 1.0 - min(abs(aspect_ratio - 1.0), 0.5)
                    
                    # Position (devrait être centré)
                    region_center_x = (region[0] + region[2]) / 2
                    horizontal_position = region_center_x / head_roi.shape[1]
                    position_score = 1.0 - abs(horizontal_position - 0.5) * 2
                    
                    # Confiance combinée
                    confidence = color_percentage * 0.5 + aspect_score * 0.3 + position_score * 0.2
                    
                    if confidence > max_confidence and confidence >= self.config.helmet_confidence_threshold:
                        max_confidence = confidence
                        
                        # Convertir en coordonnées de l'image originale
                        region_abs = [
                            person_bbox[0] + head_region[0] + region[0],
                            person_bbox[1] + head_region[1] + region[1],
                            person_bbox[0] + head_region[0] + region[2],
                            person_bbox[1] + head_region[1] + region[3]
                        ]
                        
                        # Trouver la couleur dominante
                        region_roi = head_roi[region[1]:region[3], region[0]:region[2]]
                        mask = cv2.inRange(
                            cv2.cvtColor(region_roi, cv2.COLOR_BGR2HSV),
                            np.array(hsv_low),
                            np.array(hsv_high)
                        )
                        dominant_color = ImageProcessor.get_dominant_color(region_roi, mask)
                        
                        best_detection = EquipmentDetection(
                            equipment_type=SafetyEquipment.HELMET,
                            confidence=confidence,
                            bbox=ImageProcessor.bbox_to_relative(region_abs, (w, h)),
                            bbox_pixels=region_abs,
                            color_dominant=dominant_color,
                            color_percentage=color_percentage
                        )
        
        return best_detection

class SafetyShoesDetector:
    """Détecteur de chaussures de sécurité"""
    
    def __init__(self, config: SafetyConfig):
        self.config = config
        self.logger = get_logger("safety_shoes_detector")
    
    def detect(self, person_roi: np.ndarray, person_bbox: List[int]) -> Optional[EquipmentDetection]:
        """
        Détecte des chaussures de sécurité
        
        Args:
            person_roi: ROI de la personne
            person_bbox: Bbox de la personne dans l'image originale
            
        Returns:
            Détection des chaussures ou None
        """
        if person_roi is None or person_roi.size == 0:
            return None
        
        h, w = person_roi.shape[:2]
        
        # Zone de recherche pour les chaussures (bas du corps)
        shoes_region_rel = self.config.shoes_search_region
        shoes_region = [
            int(shoes_region_rel[0] * w),
            int(shoes_region_rel[1] * h),
            int(shoes_region_rel[2] * w),
            int(shoes_region_rel[3] * h)
        ]
        
        shoes_roi = person_roi[shoes_region[1]:shoes_region[3], shoes_region[0]:shoes_region[2]]
        
        if shoes_roi.size == 0:
            return None
        
        best_detection = None
        max_confidence = 0.0
        
        # Tester chaque gamme de couleurs
        for color_range in self.config.shoes_color_ranges:
            hsv_low = color_range["hsv_low"]
            hsv_high = color_range["hsv_high"]
            
            # Calculer le pourcentage de la couleur
            color_percentage = ImageProcessor.calculate_color_percentage(shoes_roi, hsv_low, hsv_high)
            
            if color_percentage > 0.05:  # Les chaussures sont petites
                # Trouver les régions de cette couleur
                regions = ImageProcessor.find_color_regions(
                    shoes_roi, hsv_low, hsv_high, 
                    min_area=10
                )
                
                # On s'attend à deux régions (une par chaussure)
                if len(regions) >= 1:
                    # Prendre la plus grande région
                    largest_region = max(regions, key=lambda r: (r[2]-r[0])*(r[3]-r[1]))
                    
                    # Les chaussures sont généralement en bas
                    region_center_y = (largest_region[1] + largest_region[3]) / 2
                    vertical_position = region_center_y / shoes_roi.shape[0]
                    position_score = vertical_position  # Plus c'est bas, mieux c'est
                    
                    # Confiance
                    confidence = color_percentage * 0.6 + position_score * 0.4
                    
                    if confidence > max_confidence and confidence >= self.config.shoes_confidence_threshold:
                        max_confidence = confidence
                        
                        # Convertir en coordonnées de l'image originale
                        region_abs = [
                            person_bbox[0] + shoes_region[0] + largest_region[0],
                            person_bbox[1] + shoes_region[1] + largest_region[1],
                            person_bbox[0] + shoes_region[0] + largest_region[2],
                            person_bbox[1] + shoes_region[1] + largest_region[3]
                        ]
                        
                        # Trouver la couleur dominante
                        region_roi = shoes_roi[largest_region[1]:largest_region[3], largest_region[0]:largest_region[2]]
                        mask = cv2.inRange(
                            cv2.cvtColor(region_roi, cv2.COLOR_BGR2HSV),
                            np.array(hsv_low),
                            np.array(hsv_high)
                        )
                        dominant_color = ImageProcessor.get_dominant_color(region_roi, mask)
                        
                        best_detection = EquipmentDetection(
                            equipment_type=SafetyEquipment.SAFETY_SHOES,
                            confidence=confidence,
                            bbox=ImageProcessor.bbox_to_relative(region_abs, (w, h)),
                            bbox_pixels=region_abs,
                            color_dominant=dominant_color,
                            color_percentage=color_percentage
                        )
        
        return best_detection

# -------------------------------------------------------------------
# Vérificateur de sécurité principal
# -------------------------------------------------------------------

class SafetyChecker:
    """
    Vérificateur de sécurité principal
    Analyse les personnes détectées pour vérifier les équipements de sécurité
    """
    
    def __init__(self, config: SafetyConfig):
        """
        Initialise le vérificateur de sécurité
        
        Args:
            config: Configuration de sécurité
        """
        self.config = config
        self.logger = get_logger("safety_checker")
        
        # Validation
        errors = config.validate()
        if errors:
            for error in errors:
                self.logger.error(f"Erreur configuration: {error}")
            raise ValueError("Configuration invalide")
        
        # Initialiser les détecteurs
        self.vest_detector = SafetyVestDetector(config) if config.vest_enabled else None
        self.helmet_detector = HelmetDetector(config) if config.helmet_enabled else None
        self.shoes_detector = SafetyShoesDetector(config) if config.shoes_enabled else None
        
        # Historique pour le tracking
        self.person_history: Dict[int, List[PersonSafetyCheck]] = {}
        self.max_history_per_person = 10
        
        # Métriques
        self.metrics_collector = MetricsCollector()
        self.check_stats = {
            "total_checks": 0,
            "compliant": 0,
            "non_compliant": 0,
            "partial": 0,
            "avg_processing_time": 0
        }
        
        self.logger.info("Vérificateur de sécurité initialisé")
        self.logger.info(f"Gilets: {'activé' if config.vest_enabled else 'désactivé'}")
        self.logger.info(f"Casques: {'activé' if config.helmet_enabled else 'désactivé'}")
        self.logger.info(f"Chaussures: {'activé' if config.shoes_enabled else 'désactivé'}")
    
    def check_person(self, 
                    image: np.ndarray, 
                    person_bbox: List[int], 
                    person_id: Optional[int] = None,
                    camera_id: str = "unknown",
                    frame_id: Optional[int] = None) -> PersonSafetyCheck:
        """
        Vérifie la sécurité d'une personne détectée
        
        Args:
            image: Image complète
            person_bbox: Bounding box de la personne [x1, y1, x2, y2]
            person_id: ID de la personne (pour tracking)
            camera_id: ID de la caméra
            frame_id: ID de la frame
            
        Returns:
            Résultat de la vérification
        """
        start_time = time.time()
        
        # Vérifier les dimensions
        person_height = person_bbox[3] - person_bbox[1]
        if person_height < self.config.min_person_height:
            self.logger.debug(f"Personne trop petite ({person_height}px), ignorée")
            return PersonSafetyCheck(
                person_id=person_id or 0,
                person_bbox=person_bbox,
                safety_status=SafetyStatus.UNKNOWN,
                safety_level=SafetyLevel.LOW,
                compliance_score=0.0,
                warnings=["Personne trop petite pour analyse"],
                camera_id=camera_id,
                frame_id=frame_id
            )
        
        # Extraire la ROI de la personne
        person_roi = ImageProcessor.extract_roi(
            image, person_bbox, padding=self.config.roi_padding
        )
        
        if person_roi is None:
            return PersonSafetyCheck(
                person_id=person_id or 0,
                person_bbox=person_bbox,
                safety_status=SafetyStatus.UNKNOWN,
                safety_level=SafetyLevel.LOW,
                compliance_score=0.0,
                warnings=["Impossible d'extraire la ROI"],
                camera_id=camera_id,
                frame_id=frame_id
            )
        
        # Détecter les équipements
        detected_equipment = []
        
        # Gilet de sécurité
        if self.vest_detector and self.config.vest_required:
            vest_detection = self.vest_detector.detect(person_roi, person_bbox)
            if vest_detection:
                detected_equipment.append(vest_detection)
        
        # Casque
        if self.helmet_detector and self.config.helmet_required:
            helmet_detection = self.helmet_detector.detect(person_roi, person_bbox)
            if helmet_detection:
                detected_equipment.append(helmet_detection)
        
        # Chaussures de sécurité
        if self.shoes_detector and self.config.shoes_required:
            shoes_detection = self.shoes_detector.detect(person_roi, person_bbox)
            if shoes_detection:
                detected_equipment.append(shoes_detection)
        
        # Évaluer la conformité
        safety_result = self._evaluate_compliance(
            detected_equipment, person_id, person_bbox, camera_id, frame_id
        )
        
        # Mettre à jour l'historique
        if person_id is not None:
            self._update_person_history(person_id, safety_result)
        
        # Mettre à jour les métriques
        processing_time = time.time() - start_time
        self._update_metrics(safety_result.safety_status, processing_time)
        
        return safety_result
    
    def _evaluate_compliance(self,
                            detected_equipment: List[EquipmentDetection],
                            person_id: int,
                            person_bbox: List[int],
                            camera_id: str,
                            frame_id: Optional[int]) -> PersonSafetyCheck:
        """
        Évalue la conformité basée sur les équipements détectés
        
        Args:
            detected_equipment: Liste des équipements détectés
            person_id: ID de la personne
            person_bbox: Bbox de la personne
            camera_id: ID de la caméra
            frame_id: ID de la frame
            
        Returns:
            Résultat d'évaluation
        """
        # Déterminer quels équipements sont requis
        required_equipment = []
        if self.config.vest_required and self.config.vest_enabled:
            required_equipment.append(SafetyEquipment.SAFETY_VEST)
        if self.config.helmet_required and self.config.helmet_enabled:
            required_equipment.append(SafetyEquipment.HELMET)
        if self.config.shoes_required and self.config.shoes_enabled:
            required_equipment.append(SafetyEquipment.SAFETY_SHOES)
        
        # Vérifier les équipements détectés
        detected_types = [eq.equipment_type for eq in detected_equipment]
        missing_equipment = [eq for eq in required_equipment if eq not in detected_types]
        
        # Calculer le score de conformité
        total_required = len(required_equipment)
        total_detected = len(detected_types)
        
        if total_required == 0:
            compliance_score = 1.0
        else:
            compliance_score = total_detected / total_required
        
        # Déterminer le statut
        if len(missing_equipment) == 0:
            safety_status = SafetyStatus.COMPLIANT
            safety_level = SafetyLevel.LOW
        else:
            # Vérifier la criticité des équipements manquants
            critical_missing = []
            if SafetyEquipment.SAFETY_VEST in missing_equipment and self.config.vest_required:
                critical_missing.append(SafetyEquipment.SAFETY_VEST)
            if SafetyEquipment.HELMET in missing_equipment and self.config.helmet_required:
                critical_missing.append(SafetyEquipment.HELMET)
            
            if critical_missing:
                safety_status = SafetyStatus.NON_COMPLIANT
                safety_level = SafetyLevel.CRITICAL if SafetyEquipment.SAFETY_VEST in critical_missing else SafetyLevel.HIGH
            else:
                safety_status = SafetyStatus.PARTIAL
                safety_level = SafetyLevel.MEDIUM
        
        # Générer des avertissements
        warnings = []
        if safety_status != SafetyStatus.COMPLIANT:
            if SafetyEquipment.SAFETY_VEST in missing_equipment:
                warnings.append("Gilet de sécurité manquant")
            if SafetyEquipment.HELMET in missing_equipment:
                warnings.append("Casque manquant")
            if SafetyEquipment.SAFETY_SHOES in missing_equipment:
                warnings.append("Chaussures de sécurité manquantes")
        
        # Créer le résultat
        return PersonSafetyCheck(
            person_id=person_id or 0,
            person_bbox=person_bbox,
            detected_equipment=detected_equipment,
            safety_status=safety_status,
            safety_level=safety_level,
            compliance_score=compliance_score,
            missing_equipment=missing_equipment,
            warnings=warnings,
            camera_id=camera_id,
            frame_id=frame_id
        )
    
    def _update_person_history(self, person_id: int, check_result: PersonSafetyCheck):
        """Met à jour l'historique d'une personne"""
        if person_id not in self.person_history:
            self.person_history[person_id] = []
        
        self.person_history[person_id].append(check_result)
        
        # Garder seulement les dernières vérifications
        if len(self.person_history[person_id]) > self.max_history_per_person:
            self.person_history[person_id] = self.person_history[person_id][-self.max_history_per_person:]
    
    def _update_metrics(self, status: SafetyStatus, processing_time: float):
        """Met à jour les métriques"""
        self.check_stats["total_checks"] += 1
        
        if status == SafetyStatus.COMPLIANT:
            self.check_stats["compliant"] += 1
        elif status == SafetyStatus.NON_COMPLIANT:
            self.check_stats["non_compliant"] += 1
        elif status == SafetyStatus.PARTIAL:
            self.check_stats["partial"] += 1
        
        # Mettre à jour le temps moyen
        total_time = self.check_stats["avg_processing_time"] * (self.check_stats["total_checks"] - 1)
        self.check_stats["avg_processing_time"] = (total_time + processing_time) / self.check_stats["total_checks"]
        
        # Enregistrer les métriques détaillées
        self.metrics_collector.record_metric(
            "safety_check_time",
            processing_time,
            tags={"status": status.value}
        )
    
    def check_multiple_persons(self,
                              image: np.ndarray,
                              persons_data: List[Dict[str, Any]],
                              camera_id: str = "unknown",
                              frame_id: Optional[int] = None) -> List[PersonSafetyCheck]:
        """
        Vérifie la sécurité de plusieurs personnes
        
        Args:
            image: Image complète
            persons_data: Liste de données personnes [{"id": ..., "bbox": [...]}, ...]
            camera_id: ID de la caméra
            frame_id: ID de la frame
            
        Returns:
            Liste des résultats de vérification
        """
        results = []
        
        for person_data in persons_data:
            person_id = person_data.get("id")
            person_bbox = person_data.get("bbox")
            
            if person_bbox and len(person_bbox) == 4:
                result = self.check_person(
                    image, person_bbox, person_id, camera_id, frame_id
                )
                results.append(result)
        
        return results
    
    def get_person_history(self, person_id: int, limit: int = 5) -> List[PersonSafetyCheck]:
        """
        Récupère l'historique d'une personne
        
        Args:
            person_id: ID de la personne
            limit: Nombre maximum d'entrées
            
        Returns:
            Historique des vérifications
        """
        if person_id not in self.person_history:
            return []
        
        return self.person_history[person_id][-limit:]
    
    def get_compliance_statistics(self, window_minutes: int = 60) -> Dict[str, Any]:
        """
        Récupère les statistiques de conformité
        
        Args:
            window_minutes: Fenêtre temporelle en minutes
            
        Returns:
            Statistiques
        """
        cutoff_time = time.time() - (window_minutes * 60)
        
        # Filtrer l'historique récent
        recent_checks = []
        for person_checks in self.person_history.values():
            recent_checks.extend([
                check for check in person_checks 
                if check.timestamp >= cutoff_time
            ])
        
        if not recent_checks:
            return {
                "total_checks": 0,
                "compliance_rate": 0.0,
                "by_status": {},
                "by_level": {},
                "window_minutes": window_minutes
            }
        
        # Calculer les statistiques
        total = len(recent_checks)
        by_status = {}
        by_level = {}
        
        for check in recent_checks:
            status = check.safety_status.value
            level = check.safety_level.value
            
            by_status[status] = by_status.get(status, 0) + 1
            by_level[level] = by_level.get(level, 0) + 1
        
        compliant_count = by_status.get(SafetyStatus.COMPLIANT.value, 0)
        compliance_rate = compliant_count / total if total > 0 else 0.0
        
        return {
            "total_checks": total,
            "compliance_rate": compliance_rate,
            "by_status": by_status,
            "by_level": by_level,
            "window_minutes": window_minutes,
            "timestamp": time.time()
        }
    
    def generate_safety_report(self, 
                              output_file: Optional[str] = None,
                              format: str = "json") -> Dict[str, Any]:
        """
        Génère un rapport de sécurité
        
        Args:
            output_file: Fichier de sortie (optionnel)
            format: Format du rapport (json, html, txt)
            
        Returns:
            Données du rapport
        """
        # Statistiques générales
        stats = self.get_compliance_statistics(window_minutes=1440)  # 24 heures
        
        # Détails par équipement
        equipment_stats = {
            "safety_vest": {
                "required": self.config.vest_required,
                "enabled": self.config.vest_enabled,
                "detection_threshold": self.config.vest_confidence_threshold
            },
            "helmet": {
                "required": self.config.helmet_required,
                "enabled": self.config.helmet_enabled,
                "detection_threshold": self.config.helmet_confidence_threshold
            },
            "safety_shoes": {
                "required": self.config.shoes_required,
                "enabled": self.config.shoes_enabled,
                "detection_threshold": self.config.shoes_confidence_threshold
            }
        }
        
        # Personnes non conformes récentes
        non_compliant_persons = []
        for person_id, checks in self.person_history.items():
            if checks:
                latest_check = checks[-1]
                if latest_check.safety_status != SafetyStatus.COMPLIANT:
                    non_compliant_persons.append({
                        "person_id": person_id,
                        "last_check": latest_check.timestamp,
                        "status": latest_check.safety_status.value,
                        "missing_equipment": [eq.value for eq in latest_check.missing_equipment]
                    })
        
        # Construire le rapport
        report = {
            "report_id": f"safety_report_{int(time.time())}",
            "generated_at": time.time(),
            "summary": {
                "total_persons_tracked": len(self.person_history),
                "total_checks": self.check_stats["total_checks"],
                "compliance_rate": f"{stats['compliance_rate']:.1%}",
                "non_compliant_count": len(non_compliant_persons)
            },
            "statistics": stats,
            "equipment_configuration": equipment_stats,
            "non_compliant_persons": non_compliant_persons[:10],  # Limiter à 10
            "system_metrics": self.check_stats.copy()
        }
        
        # Exporter si demandé
        if output_file:
            self._export_report(report, output_file, format)
        
        return report
    
    def _export_report(self, report_data: Dict[str, Any], output_file: str, format: str):
        """Exporte le rapport dans un fichier"""
        try:
            output_path = Path(output_file)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            if format == "json":
                with open(output_path, 'w', encoding='utf-8') as f:
                    json.dump(report_data, f, indent=2, ensure_ascii=False)
            
            elif format == "txt":
                with open(output_path, 'w', encoding='utf-8') as f:
                    f.write("=" * 60 + "\n")
                    f.write("RAPPORT DE SÉCURITÉ\n")
                    f.write("=" * 60 + "\n\n")
                    
                    f.write(f"ID du rapport: {report_data['report_id']}\n")
                    f.write(f"Généré le: {time.ctime(report_data['generated_at'])}\n\n")
                    
                    f.write("RÉSUMÉ:\n")
                    f.write(f"- Personnes suivies: {report_data['summary']['total_persons_tracked']}\n")
                    f.write(f"- Vérifications totales: {report_data['summary']['total_checks']}\n")
                    f.write(f"- Taux de conformité: {report_data['summary']['compliance_rate']}\n")
                    f.write(f"- Personnes non conformes: {report_data['summary']['non_compliant_count']}\n\n")
                    
                    f.write("STATISTIQUES (24h):\n")
                    stats = report_data['statistics']
                    f.write(f"- Vérifications: {stats['total_checks']}\n")
                    f.write(f"- Conforme: {stats['by_status'].get('compliant', 0)}\n")
                    f.write(f"- Non conforme: {stats['by_status'].get('non_compliant', 0)}\n")
                    f.write(f"- Partiel: {stats['by_status'].get('partial', 0)}\n\n")
                    
                    f.write("PERSONNES NON CONFORMES:\n")
                    for person in report_data['non_compliant_persons']:
                        f.write(f"- Personne {person['person_id']}: ")
                        f.write(f"{', '.join(person['missing_equipment'])}\n")
            
            self.logger.info(f"Rapport exporté: {output_path}")
            
        except Exception as e:
            self.logger.error(f"Erreur export rapport: {e}")
    
    def draw_safety_visualization(self,
                                 image: np.ndarray,
                                 safety_check: PersonSafetyCheck,
                                 show_details: bool = True) -> np.ndarray:
        """
        Dessine la visualisation de sécurité sur une image
        
        Args:
            image: Image originale
            safety_check: Résultat de vérification
            show_details: Afficher les détails
            
        Returns:
            Image avec visualisation
        """
        result_image = image.copy()
        
        # Couleurs selon le statut
        status_colors = {
            SafetyStatus.COMPLIANT: (0, 255, 0),      # Vert
            SafetyStatus.NON_COMPLIANT: (0, 0, 255),  # Rouge
            SafetyStatus.PARTIAL: (0, 255, 255),      # Jaune
            SafetyStatus.UNKNOWN: (128, 128, 128)     # Gris
        }
        
        # Dessiner le bounding box de la personne
        bbox = safety_check.person_bbox
        color = status_colors.get(safety_check.safety_status, (128, 128, 128))
        
        cv2.rectangle(result_image, (bbox[0], bbox[1]), (bbox[2], bbox[3]), color, 2)
        
        # Texte de statut
        status_text = f"{safety_check.safety_status.value.upper()} ({safety_check.compliance_score:.0%})"
        cv2.putText(
            result_image,
            status_text,
            (bbox[0], bbox[1] - 10),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            color,
            2
        )
        
        # Dessiner les équipements détectés
        for equipment in safety_check.detected_equipment:
            eq_bbox = equipment.bbox_pixels
            eq_color = (255, 255, 0)  # Cyan pour les équipements
            
            cv2.rectangle(
                result_image,
                (eq_bbox[0], eq_bbox[1]),
                (eq_bbox[2], eq_bbox[3]),
                eq_color,
                1
            )
            
            eq_text = f"{equipment.equipment_type.value}: {equipment.confidence:.0%}"
            cv2.putText(
                result_image,
                eq_text,
                (eq_bbox[0], eq_bbox[1] - 5),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.4,
                eq_color,
                1
            )
        
        # Afficher les détails si demandé
        if show_details and safety_check.warnings:
            y_offset = bbox[3] + 20
            for warning in safety_check.warnings:
                cv2.putText(
                    result_image,
                    f"⚠ {warning}",
                    (bbox[0], y_offset),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.4,
                    (0, 0, 255),  # Rouge pour les avertissements
                    1
                )
                y_offset += 20
        
        # Légende
        legend_y = 30
        for status, color in status_colors.items():
            cv2.putText(
                result_image,
                f"□ {status.value}",
                (10, legend_y),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.4,
                color,
                1
            )
            legend_y += 20
        
        return result_image

# -------------------------------------------------------------------
# Intégration avec le système de détection
# -------------------------------------------------------------------

class SafetyIntegrationManager:
    """
    Manager pour intégrer la vérification de sécurité avec le système de détection
    """
    
    def __init__(self, 
                 detection_engine: Any, 
                 safety_checker: SafetyChecker,
                 alert_callback: Optional[Callable] = None):
        """
        Initialise le manager d'intégration
        
        Args:
            detection_engine: Moteur de détection
            safety_checker: Vérificateur de sécurité
            alert_callback: Callback pour les alertes
        """
        self.detection_engine = detection_engine
        self.safety_checker = safety_checker
        self.alert_callback = alert_callback
        self.logger = get_logger("safety_integration")
        
        # Cache pour éviter les alertes répétitives
        self.alert_cooldown: Dict[int, float] = {}
        self.cooldown_duration = 300  # 5 minutes
        
        self.logger.info("Manager d'intégration sécurité initialisé")
    
    def process_detection_result(self,
                                image: np.ndarray,
                                detection_result: Any,
                                camera_id: str = "unknown",
                                frame_id: Optional[int] = None) -> List[PersonSafetyCheck]:
        """
        Traite un résultat de détection pour vérifier la sécurité
        
        Args:
            image: Image originale
            detection_result: Résultat du détecteur
            camera_id: ID de la caméra
            frame_id: ID de la frame
            
        Returns:
            Liste des vérifications de sécurité
        """
        safety_checks = []
        
        # Extraire les personnes détectées
        persons_data = []
        
        for detection in getattr(detection_result, 'detections', []):
            if detection.class_name == 'person' and detection.confidence > 0.5:
                persons_data.append({
                    "id": detection.track_id or hash(tuple(detection.bbox)),
                    "bbox": detection.bbox_pixels
                })
        
        # Vérifier la sécurité de chaque personne
        if persons_data:
            safety_checks = self.safety_checker.check_multiple_persons(
                image, persons_data, camera_id, frame_id
            )
            
            # Vérifier les alertes
            for check in safety_checks:
                if check.safety_status != SafetyStatus.COMPLIANT:
                    self._check_and_send_alert(check, camera_id)
        
        return safety_checks
    
    def _check_and_send_alert(self, safety_check: PersonSafetyCheck, camera_id: str):
        """Vérifie et envoie une alerte si nécessaire"""
        if not self.alert_callback:
            return
        
        # Vérifier le cooldown
        person_id = safety_check.person_id
        current_time = time.time()
        
        if person_id in self.alert_cooldown:
            time_since_last_alert = current_time - self.alert_cooldown[person_id]
            if time_since_last_alert < self.cooldown_duration:
                return
        
        # Déterminer le niveau d'alerte
        alert_level = "high"
        if safety_check.safety_level == SafetyLevel.CRITICAL:
            alert_level = "critical"
        elif safety_check.safety_level == SafetyLevel.MEDIUM:
            alert_level = "medium"
        
        # Préparer les données d'alerte
        alert_data = {
            "camera_id": camera_id,
            "type": "safety_violation",
            "level": alert_level,
            "message": f"Violation de sécurité: {', '.join(safety_check.warnings)}",
            "data": {
                "person_id": person_id,
                "safety_status": safety_check.safety_status.value,
                "safety_level": safety_check.safety_level.value,
                "compliance_score": safety_check.compliance_score,
                "missing_equipment": [eq.value for eq in safety_check.missing_equipment],
                "person_bbox": safety_check.person_bbox
            },
            "confidence": 1.0 - safety_check.compliance_score,
            "coordinates": safety_check.person_bbox
        }
        
        # Envoyer l'alerte
        try:
            self.alert_callback(alert_data)
            
            # Mettre à jour le cooldown
            self.alert_cooldown[person_id] = current_time
            
            self.logger.info(f"Alerte sécurité envoyée pour personne {person_id}")
            
        except Exception as e:
            self.logger.error(f"Erreur envoi alerte: {e}")
    
    def get_integrated_visualization(self,
                                    image: np.ndarray,
                                    detection_result: Any,
                                    safety_checks: List[PersonSafetyCheck]) -> np.ndarray:
        """
        Crée une visualisation intégrée détection + sécurité
        
        Args:
            image: Image originale
            detection_result: Résultat de détection
            safety_checks: Vérifications de sécurité
            
        Returns:
            Image visualisée
        """
        # Commencer par la visualisation des détections
        result_image = self.detection_engine.draw_detections(image, detection_result)
        
        # Ajouter la visualisation de sécurité
        for check in safety_checks:
            result_image = self.safety_checker.draw_safety_visualization(
                result_image, check, show_details=True
            )
        
        # Ajouter des statistiques
        stats = self.safety_checker.get_compliance_statistics(window_minutes=60)
        
        stats_text = [
            f"Personnes: {len(safety_checks)}",
            f"Conformité: {stats.get('compliance_rate', 0):.1%}",
            f"Non-conformes: {stats.get('by_status', {}).get('non_compliant', 0)}"
        ]
        
        y_offset = result_image.shape[0] - 100
        for text in stats_text:
            cv2.putText(
                result_image,
                text,
                (10, y_offset),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (0, 0, 0),
                3
            )
            cv2.putText(
                result_image,
                text,
                (10, y_offset),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (255, 255, 255),
                1
            )
            y_offset += 25
        
        return result_image

# -------------------------------------------------------------------
# Fabrique simplifiée
# -------------------------------------------------------------------

def create_safety_checker(config_dict: Dict[str, Any]) -> SafetyChecker:
    """
    Crée un vérificateur de sécurité à partir d'un dictionnaire de configuration
    
    Args:
        config_dict: Configuration au format dictionnaire
        
    Returns:
        Instance de SafetyChecker
    """
    config = SafetyConfig(**config_dict)
    return SafetyChecker(config)

def create_safety_integration(detection_engine: Any,
                            safety_config: Dict[str, Any],
                            alert_callback: Optional[Callable] = None) -> SafetyIntegrationManager:
    """
    Crée un manager d'intégration sécurité
    
    Args:
        detection_engine: Moteur de détection
        safety_config: Configuration de sécurité
        alert_callback: Callback pour les alertes
        
    Returns:
        Instance de SafetyIntegrationManager
    """
    safety_checker = create_safety_checker(safety_config)
    return SafetyIntegrationManager(detection_engine, safety_checker, alert_callback)

# -------------------------------------------------------------------
# Test et démonstration
# -------------------------------------------------------------------

def test_safety_checker():
    """Test du vérificateur de sécurité"""
    print("🧪 TEST DU VÉRIFICATEUR DE SÉCURITÉ")
    print("=" * 60)
    
    # Configuration de test
    config = SafetyConfig(
        vest_enabled=True,
        vest_required=True,
        vest_confidence_threshold=0.3,
        helmet_enabled=True,
        helmet_required=True,
        helmet_confidence_threshold=0.3,
        shoes_enabled=True,
        shoes_required=False,
        min_person_height=50
    )
    
    try:
        # Créer le vérificateur
        checker = SafetyChecker(config)
        
        # Créer une image de test avec une personne en gilet orange
        test_image = np.zeros((480, 640, 3), dtype=np.uint8)
        
        # Corps (gris)
        cv2.rectangle(test_image, (200, 150), (400, 400), (128, 128, 128), -1)
        
        # Gilet de sécurité (orange)
        cv2.rectangle(test_image, (200, 150), (400, 250), (0, 165, 255), -1)  # BGR: Orange
        
        # Casque (jaune sur la tête)
        cv2.rectangle(test_image, (280, 120), (320, 150), (0, 255, 255), -1)  # BGR: Jaune
        
        print(f"Image de test: {test_image.shape[1]}x{test_image.shape[0]}")
        
        # Personne à vérifier
        person_bbox = [200, 120, 400, 400]  # Inclut le casque
        
        print("\n⏳ Vérification de sécurité...")
        start_time = time.time()
        
        result = checker.check_person(
            test_image, 
            person_bbox, 
            person_id=1,
            camera_id="test_camera",
            frame_id=1
        )
        
        processing_time = time.time() - start_time
        
        print(f"✅ Vérification terminée en {processing_time*1000:.1f}ms")
        print(f"\n📊 Résultats:")
        print(f"  - Statut: {result.safety_status.value}")
        print(f"  - Niveau: {result.safety_level.value}")
        print(f"  - Score: {result.compliance_score:.1%}")
        
        if result.detected_equipment:
            print(f"\n🎯 Équipements détectés:")
            for eq in result.detected_equipment:
                print(f"  - {eq.equipment_type.value}: {eq.confidence:.1%}")
        
        if result.missing_equipment:
            print(f"\n⚠️  Équipements manquants:")
            for eq in result.missing_equipment:
                print(f"  - {eq.value}")
        
        if result.warnings:
            print(f"\n🚨 Avertissements:")
            for warning in result.warnings:
                print(f"  - {warning}")
        
        # Tester la visualisation
        print("\n🎨 Test de visualisation...")
        viz_image = checker.draw_safety_visualization(test_image, result)
        
        # Sauvegarder l'image
        output_path = "test_safety.jpg"
        cv2.imwrite(output_path, viz_image)
        print(f"  Image sauvegardée: {output_path}")
        
        # Générer un rapport
        print("\n📋 Génération de rapport...")
        report = checker.generate_safety_report()
        print(f"  - Personnes suivies: {report['summary']['total_persons_tracked']}")
        print(f"  - Taux de conformité: {report['summary']['compliance_rate']}")
        
        # Statistiques
        stats = checker.get_compliance_statistics(window_minutes=60)
        print(f"\n📈 Statistiques (60 min):")
        print(f"  - Vérifications: {stats['total_checks']}")
        print(f"  - Conforme: {stats['by_status'].get('compliant', 0)}")
        
        print("\n✅ Test terminé avec succès")
        
    except Exception as e:
        print(f"❌ Erreur lors du test: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_safety_checker()