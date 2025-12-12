"""
occupancy_tracker.py - Système de suivi d'occupation en temps réel
================================================================

Suivi intelligent de l'occupation pour :
- Zones de parking (places individuelles)
- Zones de circulation (couloirs, entrées)
- Salles et espaces intérieurs
- Zones réglementées (accès contrôlé)

Fonctionnalités :
- Détection et comptage d'objets (personnes, véhicules)
- Attribution aux zones définies
- Calcul d'occupation en temps réel
- Prédiction de tendances
- Alertes de sur-occupation
- Statistiques historiques
- Visualisation avancée
"""

import os
import sys
import time
import json
import logging
import threading
import queue
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple, Union, Set, Callable
from dataclasses import dataclass, field, asdict
from enum import Enum
from datetime import datetime, timedelta
import statistics
import warnings

import cv2
import numpy as np
from scipy.spatial import distance
from shapely.geometry import Polygon, Point
from shapely.strtree import STRtree

# Import des utilitaires
from utils import (
    get_logger, error_handler, retry_on_error, 
    format_duration, Timer,
    safe_write, safe_read, ensure_dir
)
# Import MetricsCollector from core/utils.py specifically
from core.utils import MetricsCollector

# -------------------------------------------------------------------
# Types et Enums
# -------------------------------------------------------------------

class ZoneType(Enum):
    """Types de zones de suivi"""
    PARKING_SPOT = "parking_spot"      # Place de parking
    PARKING_AREA = "parking_area"      # Zone de parking
    CORRIDOR = "corridor"              # Couloir de circulation
    ENTRANCE = "entrance"              # Entrée/sortie
    RESTRICTED_AREA = "restricted_area" # Zone réglementée
    WAITING_AREA = "waiting_area"      # Zone d'attente
    WORK_ZONE = "work_zone"            # Zone de travail
    CUSTOM = "custom"                  # Zone personnalisée

class ObjectType(Enum):
    """Types d'objets suivis"""
    PERSON = "person"
    CAR = "car"
    TRUCK = "truck"
    BUS = "bus"
    MOTORCYCLE = "motorcycle"
    BICYCLE = "bicycle"
    OTHER = "other"

class OccupancyStatus(Enum):
    """Statuts d'occupation"""
    EMPTY = "empty"            # 0%
    LOW = "low"               # 1-33%
    MEDIUM = "medium"         # 34-66%
    HIGH = "high"             # 67-99%
    FULL = "full"             # 100%
    OVERFLOW = "overflow"     # >100% (trop d'objets)

class TrackingMethod(Enum):
    """Méthodes de suivi"""
    CENTROID = "centroid"     # Suivi par centroïde
    BOUNDING_BOX = "bbox"     # Suivi par bounding box
    POLYGON = "polygon"       # Suivi par polygone
    DEEP_SORT = "deep_sort"   # Suivi deep learning (si disponible)

# -------------------------------------------------------------------
# Classes de données
# -------------------------------------------------------------------

@dataclass
class Zone:
    """
    Définition d'une zone de suivi
    """
    id: str
    name: str
    zone_type: ZoneType
    polygon: List[List[float]]  # [[x1,y1], [x2,y2], ...] en pixels
    capacity: int = 1           # Capacité max (nombre d'objets)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    # Suivi
    current_objects: Set[str] = field(default_factory=set)  # IDs des objets présents
    current_count: int = 0
    occupancy_rate: float = 0.0  # 0-1
    
    # Statut
    status: OccupancyStatus = OccupancyStatus.EMPTY
    last_update: float = field(default_factory=time.time)
    
    # Visualisation
    color: Tuple[int, int, int] = (0, 255, 0)  # BGR par défaut (vert)
    show_label: bool = True
    show_count: bool = True
    
    def to_dict(self) -> Dict[str, Any]:
        """Convertit en dictionnaire"""
        return {
            "id": self.id,
            "name": self.name,
            "zone_type": self.zone_type.value,
            "polygon": self.polygon,
            "capacity": self.capacity,
            "metadata": self.metadata,
            "current_count": self.current_count,
            "occupancy_rate": float(self.occupancy_rate),
            "status": self.status.value,
            "last_update": self.last_update,
            "color": self.color,
            "current_objects": list(self.current_objects)
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Zone':
        """Crée une instance à partir d'un dictionnaire"""
        # Convertir les strings en Enums
        if isinstance(data.get('zone_type'), str):
            data['zone_type'] = ZoneType(data['zone_type'])
        if isinstance(data.get('status'), str):
            data['status'] = OccupancyStatus(data['status'])
        
        # Convertir les listes en sets
        if 'current_objects' in data and isinstance(data['current_objects'], list):
            data['current_objects'] = set(data['current_objects'])
        
        return cls(**data)
    
    def contains_point(self, point: Tuple[float, float]) -> bool:
        """
        Vérifie si un point est dans la zone
        
        Args:
            point: (x, y) en pixels
            
        Returns:
            True si le point est dans la zone
        """
        if len(self.polygon) < 3:
            return False
        
        # Utiliser shapely pour la détection
        poly = Polygon(self.polygon)
        pt = Point(point)
        
        return poly.contains(pt) or poly.touches(pt)
    
    def contains_bbox(self, bbox: List[float], threshold: float = 0.5) -> bool:
        """
        Vérifie si un bounding box est dans la zone
        
        Args:
            bbox: [x1, y1, x2, y2]
            threshold: Pourcentage de recouvrement requis (0-1)
            
        Returns:
            True si le bbox est suffisamment dans la zone
        """
        if len(self.polygon) < 3:
            return False
        
        # Créer le polygone du bbox
        bbox_poly = Polygon([
            [bbox[0], bbox[1]],
            [bbox[2], bbox[1]],
            [bbox[2], bbox[3]],
            [bbox[0], bbox[3]]
        ])
        
        zone_poly = Polygon(self.polygon)
        
        # Calculer l'intersection
        intersection = zone_poly.intersection(bbox_poly)
        
        if intersection.is_empty:
            return False
        
        # Vérifier le ratio de recouvrement
        bbox_area = bbox_poly.area
        intersection_area = intersection.area
        
        return (intersection_area / bbox_area) >= threshold
    
    def update_occupancy(self, object_ids: Set[str] = None):
        """
        Met à jour les métriques d'occupation
        
        Args:
            object_ids: IDs des objets dans la zone (optionnel)
        """
        if object_ids is not None:
            self.current_objects = object_ids
            self.current_count = len(object_ids)
        
        # Calculer le taux d'occupation
        if self.capacity > 0:
            self.occupancy_rate = min(1.0, self.current_count / self.capacity)
        else:
            self.occupancy_rate = 0.0
        
        # Déterminer le statut
        if self.current_count == 0:
            self.status = OccupancyStatus.EMPTY
        elif self.occupancy_rate <= 0.33:
            self.status = OccupancyStatus.LOW
        elif self.occupancy_rate <= 0.66:
            self.status = OccupancyStatus.MEDIUM
        elif self.occupancy_rate < 1.0:
            self.status = OccupancyStatus.HIGH
        elif self.occupancy_rate == 1.0:
            self.status = OccupancyStatus.FULL
        else:
            self.status = OccupancyStatus.OVERFLOW
        
        self.last_update = time.time()

@dataclass
class TrackedObject:
    """
    Objet suivi dans le système
    """
    id: str
    object_type: ObjectType
    bbox: List[float]  # [x1, y1, x2, y2] en pixels
    centroid: Tuple[float, float]  # (x, y)
    confidence: float = 1.0
    zone_id: Optional[str] = None  # Zone actuelle
    
    # Suivi temporel
    first_seen: float = field(default_factory=time.time)
    last_seen: float = field(default_factory=time.time)
    duration: float = 0.0  # Durée totale dans le système
    
    # Historique
    track_history: List[Tuple[float, float]] = field(default_factory=list)  # Historique des centroïdes
    zone_history: List[Tuple[str, float]] = field(default_factory=list)  # [(zone_id, timestamp), ...]
    
    # Métadonnées
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convertit en dictionnaire"""
        return {
            "id": self.id,
            "object_type": self.object_type.value,
            "bbox": self.bbox,
            "centroid": self.centroid,
            "confidence": float(self.confidence),
            "zone_id": self.zone_id,
            "first_seen": self.first_seen,
            "last_seen": self.last_seen,
            "duration": float(self.duration),
            "track_history": self.track_history,
            "zone_history": self.zone_history,
            "metadata": self.metadata
        }
    
    def update(self, 
               bbox: List[float], 
               confidence: float = 1.0,
               zone_id: Optional[str] = None):
        """
        Met à jour l'objet suivi
        
        Args:
            bbox: Nouveau bounding box
            confidence: Nouvelle confiance
            zone_id: Nouvelle zone (optionnel)
        """
        self.bbox = bbox
        self.confidence = confidence
        
        # Calculer le nouveau centroïde
        self.centroid = (
            (bbox[0] + bbox[2]) / 2,
            (bbox[1] + bbox[3]) / 2
        )
        
        # Ajouter à l'historique
        self.track_history.append(self.centroid)
        
        # Limiter la taille de l'historique
        if len(self.track_history) > 100:
            self.track_history = self.track_history[-100:]
        
        # Mettre à jour la zone si elle a changé
        if zone_id != self.zone_id:
            if self.zone_id:
                self.zone_history.append((self.zone_id, time.time()))
            self.zone_id = zone_id
        
        # Mettre à jour les timestamps
        current_time = time.time()
        self.duration = current_time - self.first_seen
        self.last_seen = current_time

@dataclass
class OccupancyStats:
    """
    Statistiques d'occupation pour une période
    """
    zone_id: str
    period_start: float
    period_end: float
    
    # Données
    min_count: int = 0
    max_count: int = 0
    avg_count: float = 0.0
    median_count: float = 0.0
    
    # Occupation
    min_occupancy: float = 0.0
    max_occupancy: float = 0.0
    avg_occupancy: float = 0.0
    
    # Événements
    peak_times: List[float] = field(default_factory=list)
    empty_periods: int = 0
    full_periods: int = 0
    
    # Tendance
    trend: str = "stable"  # increasing, decreasing, stable
    
    def to_dict(self) -> Dict[str, Any]:
        """Convertit en dictionnaire"""
        return {
            "zone_id": self.zone_id,
            "period_start": self.period_start,
            "period_end": self.period_end,
            "min_count": self.min_count,
            "max_count": self.max_count,
            "avg_count": float(self.avg_count),
            "median_count": float(self.median_count),
            "min_occupancy": float(self.min_occupancy),
            "max_occupancy": float(self.max_occupancy),
            "avg_occupancy": float(self.avg_occupancy),
            "peak_times": self.peak_times,
            "empty_periods": self.empty_periods,
            "full_periods": self.full_periods,
            "trend": self.trend
        }

@dataclass
class OccupancyConfig:
    """
    Configuration du suivi d'occupation
    """
    # Zones
    zones: List[Zone] = field(default_factory=list)
    
    # Suivi
    tracking_method: TrackingMethod = TrackingMethod.CENTROID
    centroid_threshold: float = 0.5  # Seuil pour l'attribution par centroïde
    bbox_overlap_threshold: float = 0.3  # Seuil de recouvrement pour bbox
    
    # Filtrage
    min_object_confidence: float = 0.3
    min_object_size: int = 100  # pixels
    max_object_size: int = 10000  # pixels
    
    # Détection de mouvement
    enable_motion_detection: bool = False
    motion_threshold: float = 0.01
    motion_history: int = 500
    
    # Prédiction
    enable_prediction: bool = True
    prediction_horizon: int = 15  # minutes
    use_historical_data: bool = True
    
    # Alertes
    alert_on_full: bool = True
    alert_on_overflow: bool = True
    alert_threshold: float = 0.8  # 80% d'occupation
    alert_cooldown: int = 300  # secondes
    
    # Performance
    update_interval: float = 1.0  # secondes
    history_retention_days: int = 7
    enable_multiprocessing: bool = False
    
    def validate(self) -> List[str]:
        """Valide la configuration"""
        errors = []
        
        if not 0 <= self.centroid_threshold <= 1:
            errors.append("centroid_threshold doit être entre 0 et 1")
        
        if not 0 <= self.bbox_overlap_threshold <= 1:
            errors.append("bbox_overlap_threshold doit être entre 0 et 1")
        
        if not 0 <= self.min_object_confidence <= 1:
            errors.append("min_object_confidence doit être entre 0 et 1")
        
        if self.min_object_size <= 0:
            errors.append("min_object_size doit être positif")
        
        if self.update_interval <= 0:
            errors.append("update_interval doit être positif")
        
        # Vérifier les zones
        for zone in self.zones:
            if len(zone.polygon) < 3:
                errors.append(f"Zone {zone.id} doit avoir au moins 3 points")
        
        return errors

# -------------------------------------------------------------------
# Suivi d'occupation principal
# -------------------------------------------------------------------

class OccupancyTracker:
    """
    Système principal de suivi d'occupation
    """
    
    def __init__(self, config: OccupancyConfig, alert_callback: Optional[Callable] = None):
        """
        Initialise le suiveur d'occupation
        
        Args:
            config: Configuration
            alert_callback: Callback pour les alertes
        """
        self.config = config
        self.alert_callback = alert_callback
        self.logger = get_logger("occupancy_tracker")
        
        # Validation
        errors = config.validate()
        if errors:
            for error in errors:
                self.logger.error(f"Erreur configuration: {error}")
            raise ValueError("Configuration invalide")
        
        # Structures de données
        self.zones: Dict[str, Zone] = {zone.id: zone for zone in config.zones}
        self.tracked_objects: Dict[str, TrackedObject] = {}
        self.zone_objects: Dict[str, Set[str]] = {zone_id: set() for zone_id in self.zones.keys()}
        
        # Détecteur de mouvement (optionnel)
        self.motion_detector = None
        if config.enable_motion_detection:
            self.motion_detector = cv2.createBackgroundSubtractorMOG2(
                history=config.motion_history,
                varThreshold=16,
                detectShadows=True
            )
        
        # Index spatial pour recherche rapide
        self._build_spatial_index()
        
        # Historique
        self.occupancy_history: Dict[str, List[Tuple[float, int]]] = {}  # zone_id -> [(timestamp, count), ...]
        self._init_history()
        
        # Alertes
        self.last_alerts: Dict[str, float] = {}  # zone_id -> timestamp dernier alerte
        
        # Métriques
        self.metrics_collector = MetricsCollector()
        self.tracking_stats = {
            "total_objects_tracked": 0,
            "current_objects": 0,
            "zones_tracked": len(self.zones),
            "updates_count": 0,
            "avg_update_time": 0.0
        }
        
        # Threads
        self.update_thread = None
        self.history_thread = None
        self.running = False
        
        self.logger.info(f"Suiveur d'occupation initialisé avec {len(self.zones)} zones")
        self.logger.info(f"Méthode de suivi: {config.tracking_method.value}")
        self.logger.info(f"Détection mouvement: {'activée' if config.enable_motion_detection else 'désactivée'}")
    
    def _build_spatial_index(self):
        """Construit l'index spatial pour recherche rapide"""
        self.zone_polygons = {}
        self.zone_rtree = []
        
        for zone_id, zone in self.zones.items():
            if len(zone.polygon) >= 3:
                poly = Polygon(zone.polygon)
                self.zone_polygons[zone_id] = poly
                
                # Bounding box pour R-tree
                minx, miny, maxx, maxy = poly.bounds
                self.zone_rtree.append((minx, miny, maxx, maxy, zone_id))
    
    def _init_history(self):
        """Initialise l'historique pour chaque zone"""
        for zone_id in self.zones.keys():
            self.occupancy_history[zone_id] = []
    
    def start(self):
        """Démarre le suiveur d'occupation"""
        if self.running:
            self.logger.warning("Suiveur d'occupation déjà démarré")
            return
        
        self.running = True
        
        # Thread de mise à jour
        self.update_thread = threading.Thread(
            target=self._update_loop,
            name="OccupancyUpdate",
            daemon=True
        )
        self.update_thread.start()
        
        # Thread d'historique
        self.history_thread = threading.Thread(
            target=self._history_loop,
            name="OccupancyHistory",
            daemon=True
        )
        self.history_thread.start()
        
        self.logger.info("Suiveur d'occupation démarré")
    
    def stop(self):
        """Arrête le suiveur d'occupation"""
        self.running = False
        
        if self.update_thread:
            self.update_thread.join(timeout=5)
        
        if self.history_thread:
            self.history_thread.join(timeout=5)
        
        # Sauvegarder l'historique
        self._save_history()
        
        self.logger.info("Suiveur d'occupation arrêté")
    
    def _update_loop(self):
        """Boucle de mise à jour principale"""
        while self.running:
            try:
                start_time = time.time()
                
                # Mettre à jour les zones (nettoyer les objets disparus)
                self._cleanup_stale_objects()
                
                # Calculer les temps
                update_time = time.time() - start_time
                
                # Mettre à jour les métriques
                self.tracking_stats["updates_count"] += 1
                total_time = self.tracking_stats["avg_update_time"] * (self.tracking_stats["updates_count"] - 1)
                self.tracking_stats["avg_update_time"] = (total_time + update_time) / self.tracking_stats["updates_count"]
                
                # Attendre jusqu'au prochain intervalle
                sleep_time = max(0, self.config.update_interval - update_time)
                time.sleep(sleep_time)
                
            except Exception as e:
                self.logger.error(f"Erreur boucle de mise à jour: {e}")
                time.sleep(1)
    
    def _history_loop(self):
        """Boucle de sauvegarde d'historique"""
        save_interval = 60  # secondes
        
        while self.running:
            try:
                time.sleep(save_interval)
                self._record_current_occupancy()
                
                # Nettoyer l'historique ancien
                self._cleanup_old_history()
                
            except Exception as e:
                self.logger.error(f"Erreur boucle historique: {e}")
    
    def update_with_detections(self, 
                              detections: List[Dict[str, Any]],
                              image: Optional[np.ndarray] = None,
                              camera_id: str = "unknown",
                              frame_id: Optional[int] = None) -> Dict[str, Any]:
        """
        Met à jour le suivi avec de nouvelles détections
        
        Args:
            detections: Liste de détections [{"bbox": [...], "class": "...", "confidence": ...}, ...]
            image: Image source (optionnel, pour mouvement)
            camera_id: ID de la caméra
            frame_id: ID de la frame
            
        Returns:
            Résultats du suivi
        """
        start_time = time.time()
        
        try:
            # Filtrer les détections
            filtered_detections = self._filter_detections(detections)
            
            # Détection de mouvement (si activée et image fournie)
            motion_regions = []
            if self.config.enable_motion_detection and image is not None:
                motion_regions = self._detect_motion(image)
            
            # Mettre à jour les objets suivis
            updated_objects = self._update_tracked_objects(filtered_detections)
            
            # Assigner les objets aux zones
            zone_assignments = self._assign_objects_to_zones(updated_objects)
            
            # Mettre à jour les zones
            self._update_zones_occupancy(zone_assignments)
            
            # Vérifier les alertes
            if self.alert_callback:
                self._check_occupancy_alerts(camera_id, frame_id)
            
            # Enregistrer les métriques
            processing_time = time.time() - start_time
            self.metrics_collector.record_metric(
                "processing_time",
                processing_time,
                tags={"camera": camera_id, "frame_id": str(frame_id)}
            )
            
            # Retourner les résultats
            return {
                "success": True,
                "processing_time": processing_time,
                "objects_tracked": len(self.tracked_objects),
                "zones_updated": len(self.zones),
                "camera_id": camera_id,
                "frame_id": frame_id,
                "timestamp": time.time()
            }
            
        except Exception as e:
            self.logger.error(f"Erreur mise à jour suivi: {e}")
            return {
                "success": False,
                "error": str(e),
                "timestamp": time.time()
            }
    
    def _filter_detections(self, detections: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Filtre les détections selon les critères"""
        filtered = []
        
        for det in detections:
            # Vérifier la confiance
            confidence = det.get('confidence', 1.0)
            if confidence < self.config.min_object_confidence:
                continue
            
            # Vérifier la taille
            bbox = det.get('bbox')
            if bbox and len(bbox) == 4:
                width = bbox[2] - bbox[0]
                height = bbox[3] - bbox[1]
                area = width * height
                
                if (area < self.config.min_object_size or 
                    area > self.config.max_object_size):
                    continue
            
            # Ajouter le type d'objet
            obj_type = det.get('class', 'person')
            try:
                det['object_type'] = ObjectType(obj_type)
            except:
                det['object_type'] = ObjectType.OTHER
            
            filtered.append(det)
        
        return filtered
    
    def _detect_motion(self, image: np.ndarray) -> List[List[int]]:
        """Détecte les régions de mouvement"""
        if self.motion_detector is None:
            return []
        
        # Convertir en niveaux de gris
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # Appliquer le détecteur
        fg_mask = self.motion_detector.apply(gray)
        
        # Seuillage
        _, thresh = cv2.threshold(fg_mask, 200, 255, cv2.THRESH_BINARY)
        
        # Traitement morphologique
        kernel = np.ones((3, 3), np.uint8)
        thresh = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel)
        
        # Trouver les contours
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        regions = []
        for contour in contours:
            area = cv2.contourArea(contour)
            if area > 100:  # Seuil d'aire
                x, y, w, h = cv2.boundingRect(contour)
                regions.append([x, y, x + w, y + h])
        
        return regions
    
    def _update_tracked_objects(self, detections: List[Dict[str, Any]]) -> List[TrackedObject]:
        """Met à jour les objets suivis"""
        updated_objects = []
        
        for det in detections:
            bbox = det.get('bbox')
            confidence = det.get('confidence', 1.0)
            obj_type = det.get('object_type', ObjectType.PERSON)
            
            if not bbox or len(bbox) != 4:
                continue
            
            # Calculer le centroïde
            centroid = (
                (bbox[0] + bbox[2]) / 2,
                (bbox[1] + bbox[3]) / 2
            )
            
            # Chercher un objet existant proche
            matched_object = self._find_matching_object(centroid, bbox, obj_type)
            
            if matched_object:
                # Mettre à jour l'objet existant
                matched_object.update(bbox, confidence)
                updated_objects.append(matched_object)
            else:
                # Créer un nouvel objet
                obj_id = f"{obj_type.value}_{int(time.time() * 1000)}_{len(self.tracked_objects)}"
                
                new_object = TrackedObject(
                    id=obj_id,
                    object_type=obj_type,
                    bbox=bbox,
                    centroid=centroid,
                    confidence=confidence
                )
                
                self.tracked_objects[obj_id] = new_object
                updated_objects.append(new_object)
                self.tracking_stats["total_objects_tracked"] += 1
        
        # Mettre à jour le compteur d'objets actuels
        self.tracking_stats["current_objects"] = len(self.tracked_objects)
        
        return updated_objects
    
    def _find_matching_object(self, 
                             centroid: Tuple[float, float],
                             bbox: List[float],
                             obj_type: ObjectType,
                             max_distance: float = 50.0) -> Optional[TrackedObject]:
        """
        Trouve un objet existant correspondant
        
        Args:
            centroid: Centroïde de la nouvelle détection
            bbox: Bounding box de la nouvelle détection
            obj_type: Type d'objet
            max_distance: Distance max pour le matching
            
        Returns:
            Objet correspondant ou None
        """
        best_match = None
        best_distance = float('inf')
        
        for obj_id, obj in self.tracked_objects.items():
            # Vérifier le type
            if obj.object_type != obj_type:
                continue
            
            # Calculer la distance
            dist = distance.euclidean(centroid, obj.centroid)
            
            # Vérifier le recouvrement des bbox (optionnel)
            if self.config.tracking_method == TrackingMethod.BOUNDING_BOX:
                # Calculer IoU
                iou = self._calculate_iou(bbox, obj.bbox)
                if iou < self.config.bbox_overlap_threshold:
                    continue
            
            if dist < max_distance and dist < best_distance:
                best_distance = dist
                best_match = obj
        
        return best_match
    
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
    
    def _assign_objects_to_zones(self, objects: List[TrackedObject]) -> Dict[str, Set[str]]:
        """Assigne les objets aux zones"""
        assignments = {zone_id: set() for zone_id in self.zones.keys()}
        
        for obj in objects:
            assigned_zone = None
            
            # Déterminer la méthode d'assignation
            if self.config.tracking_method == TrackingMethod.CENTROID:
                assigned_zone = self._assign_by_centroid(obj)
            elif self.config.tracking_method == TrackingMethod.BOUNDING_BOX:
                assigned_zone = self._assign_by_bbox(obj)
            elif self.config.tracking_method == TrackingMethod.POLYGON:
                assigned_zone = self._assign_by_polygon(obj)
            
            if assigned_zone:
                assignments[assigned_zone].add(obj.id)
                obj.zone_id = assigned_zone
        
        return assignments
    
    def _assign_by_centroid(self, obj: TrackedObject) -> Optional[str]:
        """Assigne un objet à une zone par centroïde"""
        for zone_id, poly in self.zone_polygons.items():
            point = Point(obj.centroid)
            if poly.contains(point):
                return zone_id
        
        return None
    
    def _assign_by_bbox(self, obj: TrackedObject) -> Optional[str]:
        """Assigne un objet à une zone par bounding box"""
        for zone_id, zone in self.zones.items():
            if zone.contains_bbox(obj.bbox, self.config.bbox_overlap_threshold):
                return zone_id
        
        return None
    
    def _assign_by_polygon(self, obj: TrackedObject) -> Optional[str]:
        """Assigne un objet à une zone par polygone de l'objet"""
        # Implémentation simplifiée - utiliser le centroïde par défaut
        return self._assign_by_centroid(obj)
    
    def _update_zones_occupancy(self, assignments: Dict[str, Set[str]]):
        """Met à jour l'occupation des zones"""
        for zone_id, object_ids in assignments.items():
            if zone_id in self.zones:
                self.zones[zone_id].update_occupancy(object_ids)
                self.zone_objects[zone_id] = object_ids
    
    def _cleanup_stale_objects(self, max_age: float = 10.0):
        """Nettoie les objets trop anciens"""
        current_time = time.time()
        to_remove = []
        
        for obj_id, obj in self.tracked_objects.items():
            if current_time - obj.last_seen > max_age:
                to_remove.append(obj_id)
                
                # Retirer de la zone
                if obj.zone_id and obj.zone_id in self.zone_objects:
                    self.zone_objects[obj.zone_id].discard(obj_id)
        
        # Supprimer les objets
        for obj_id in to_remove:
            del self.tracked_objects[obj_id]
        
        # Mettre à jour les zones
        for zone_id in self.zones.keys():
            if zone_id in self.zone_objects:
                self.zones[zone_id].update_occupancy(self.zone_objects[zone_id])
        
        if to_remove:
            self.tracking_stats["current_objects"] = len(self.tracked_objects)
    
    def _check_occupancy_alerts(self, camera_id: str, frame_id: Optional[int]):
        """Vérifie et envoie des alertes d'occupation"""
        current_time = time.time()
        
        for zone_id, zone in self.zones.items():
            # Vérifier le cooldown
            if zone_id in self.last_alerts:
                time_since_last = current_time - self.last_alerts[zone_id]
                if time_since_last < self.config.alert_cooldown:
                    continue
            
            # Vérifier les conditions d'alerte
            should_alert = False
            alert_level = "medium"
            alert_message = ""
            
            if zone.status == OccupancyStatus.FULL and self.config.alert_on_full:
                should_alert = True
                alert_level = "high"
                alert_message = f"Zone {zone.name} est pleine ({zone.current_count}/{zone.capacity})"
            
            elif zone.status == OccupancyStatus.OVERFLOW and self.config.alert_on_overflow:
                should_alert = True
                alert_level = "critical"
                alert_message = f"Zone {zone.name} en sur-capacité ({zone.current_count}/{zone.capacity})"
            
            elif zone.occupancy_rate >= self.config.alert_threshold:
                should_alert = True
                alert_level = "medium"
                alert_message = f"Zone {zone.name} à {zone.occupancy_rate:.0%} de capacité"
            
            if should_alert and self.alert_callback:
                alert_data = {
                    "camera_id": camera_id,
                    "type": "occupancy_alert",
                    "level": alert_level,
                    "message": alert_message,
                    "data": {
                        "zone_id": zone_id,
                        "zone_name": zone.name,
                        "zone_type": zone.zone_type.value,
                        "current_count": zone.current_count,
                        "capacity": zone.capacity,
                        "occupancy_rate": zone.occupancy_rate,
                        "status": zone.status.value,
                        "frame_id": frame_id
                    },
                    "confidence": 1.0,
                    "coordinates": zone.polygon[0] if zone.polygon else [0, 0]
                }
                
                try:
                    self.alert_callback(alert_data)
                    self.last_alerts[zone_id] = current_time
                    self.logger.info(f"Alerte occupation envoyée: {alert_message}")
                    
                except Exception as e:
                    self.logger.error(f"Erreur envoi alerte: {e}")
    
    def _record_current_occupancy(self):
        """Enregistre l'occupation actuelle dans l'historique"""
        current_time = time.time()
        
        for zone_id, zone in self.zones.items():
            self.occupancy_history[zone_id].append((current_time, zone.current_count))
            
            # Limiter la taille de l'historique
            max_entries = (self.config.history_retention_days * 24 * 60)  # Une entrée par minute
            if len(self.occupancy_history[zone_id]) > max_entries:
                self.occupancy_history[zone_id] = self.occupancy_history[zone_id][-max_entries:]
    
    def _cleanup_old_history(self):
        """Nettoie l'historique trop ancien"""
        cutoff_time = time.time() - (self.config.history_retention_days * 24 * 3600)
        
        for zone_id in self.occupancy_history.keys():
            self.occupancy_history[zone_id] = [
                entry for entry in self.occupancy_history[zone_id]
                if entry[0] >= cutoff_time
            ]
    
    def _save_history(self):
        """Sauvegarde l'historique sur disque"""
        try:
            history_file = Path("./storage/history/occupancy_history.json")
            ensure_dir(history_file.parent)
            
            history_data = {
                "saved_at": time.time(),
                "zones": {zone_id: data for zone_id, data in self.occupancy_history.items()}
            }
            
            # Convert dictionary to JSON string for safe_write
            import json
            history_json = json.dumps(history_data, indent=2, ensure_ascii=False)
            safe_write(history_file, history_json)
            self.logger.info(f"Historique sauvegardé: {history_file}")
            
        except Exception as e:
            self.logger.error(f"Erreur sauvegarde historique: {e}")
    
    def load_history(self, filepath: str) -> bool:
        """Charge l'historique depuis un fichier"""
        try:
            data = safe_read(filepath)
            if data and 'zones' in data:
                self.occupancy_history = data['zones']
                self.logger.info(f"Historique chargé: {filepath}")
                return True
        except Exception as e:
            self.logger.error(f"Erreur chargement historique: {e}")
        
        return False
    
    # -------------------------------------------------------------------
    # API publique
    # -------------------------------------------------------------------
    
    def get_zone_occupancy(self, zone_id: str) -> Optional[Dict[str, Any]]:
        """Récupère l'occupation d'une zone spécifique"""
        if zone_id not in self.zones:
            return None
        
        zone = self.zones[zone_id]
        return zone.to_dict()
    
    def get_all_occupancy(self) -> Dict[str, Dict[str, Any]]:
        """Récupère l'occupation de toutes les zones"""
        return {zone_id: zone.to_dict() for zone_id, zone in self.zones.items()}
    
    def get_zone_objects(self, zone_id: str) -> List[Dict[str, Any]]:
        """Récupère les objets dans une zone spécifique"""
        if zone_id not in self.zone_objects:
            return []
        
        objects = []
        for obj_id in self.zone_objects[zone_id]:
            if obj_id in self.tracked_objects:
                objects.append(self.tracked_objects[obj_id].to_dict())
        
        return objects
    
    def get_tracked_objects(self) -> List[Dict[str, Any]]:
        """Récupère tous les objets suivis"""
        return [obj.to_dict() for obj in self.tracked_objects.values()]
    
    def get_occupancy_statistics(self, 
                                zone_id: str,
                                start_time: Optional[float] = None,
                                end_time: Optional[float] = None) -> Optional[OccupancyStats]:
        """
        Calcule les statistiques d'occupation pour une période
        
        Args:
            zone_id: ID de la zone
            start_time: Début de la période (timestamp)
            end_time: Fin de la période (timestamp)
            
        Returns:
            Statistiques ou None
        """
        if zone_id not in self.occupancy_history:
            return None
        
        # Définir la période par défaut (dernières 24h)
        if end_time is None:
            end_time = time.time()
        if start_time is None:
            start_time = end_time - (24 * 3600)
        
        # Filtrer l'historique
        history = [
            entry for entry in self.occupancy_history[zone_id]
            if start_time <= entry[0] <= end_time
        ]
        
        if not history:
            return None
        
        # Extraire les comptages
        counts = [count for _, count in history]
        timestamps = [ts for ts, _ in history]
        
        # Calculer les statistiques
        stats = OccupancyStats(
            zone_id=zone_id,
            period_start=start_time,
            period_end=end_time,
            min_count=min(counts) if counts else 0,
            max_count=max(counts) if counts else 0,
            avg_count=statistics.mean(counts) if counts else 0.0,
            median_count=statistics.median(counts) if counts else 0.0
        )
        
        # Calculer les taux d'occupation
        zone = self.zones.get(zone_id)
        if zone and zone.capacity > 0:
            stats.min_occupancy = stats.min_count / zone.capacity
            stats.max_occupancy = stats.max_count / zone.capacity
            stats.avg_occupancy = stats.avg_count / zone.capacity
        
        # Trouver les pics
        if counts:
            max_count = max(counts)
            stats.peak_times = [
                timestamps[i] for i, count in enumerate(counts)
                if count == max_count
            ][:5]  # Limiter à 5
        
        # Compter les périodes vides/pleines
        stats.empty_periods = sum(1 for count in counts if count == 0)
        stats.full_periods = sum(1 for count in counts if count >= zone.capacity) if zone else 0
        
        # Déterminer la tendance
        if len(counts) >= 2:
            recent_trend = counts[-1] - counts[0]
            if recent_trend > 2:
                stats.trend = "increasing"
            elif recent_trend < -2:
                stats.trend = "decreasing"
            else:
                stats.trend = "stable"
        
        return stats
    
    def predict_occupancy(self, 
                         zone_id: str,
                         horizon_minutes: Optional[int] = None) -> Dict[str, Any]:
        """
        Prédit l'occupation future
        
        Args:
            zone_id: ID de la zone
            horizon_minutes: Horizon de prédiction en minutes
            
        Returns:
            Prédiction
        """
        if not self.config.enable_prediction or zone_id not in self.occupancy_history:
            return {"success": False, "error": "Prédiction non disponible"}
        
        if horizon_minutes is None:
            horizon_minutes = self.config.prediction_horizon
        
        # Récupérer l'historique récent
        history = self.occupancy_history[zone_id]
        if len(history) < 10:
            return {"success": False, "error": "Données historiques insuffisantes"}
        
        # Simplification: moyenne mobile
        recent_counts = [count for _, count in history[-30:]]  # Dernières 30 minutes
        
        # Prédiction simple (moyenne récente)
        predicted_count = statistics.mean(recent_counts) if recent_counts else 0
        
        # Zone info
        zone = self.zones.get(zone_id)
        if zone and zone.capacity > 0:
            predicted_rate = min(1.0, predicted_count / zone.capacity)
        else:
            predicted_rate = 0.0
        
        return {
            "success": True,
            "zone_id": zone_id,
            "predicted_count": predicted_count,
            "predicted_rate": predicted_rate,
            "confidence": 0.7,  # Confiance estimée
            "horizon_minutes": horizon_minutes,
            "timestamp": time.time()
        }
    
    def add_zone(self, zone: Zone) -> bool:
        """Ajoute une nouvelle zone de suivi"""
        if zone.id in self.zones:
            self.logger.warning(f"Zone {zone.id} existe déjà")
            return False
        
        self.zones[zone.id] = zone
        self.zone_objects[zone.id] = set()
        self.occupancy_history[zone.id] = []
        
        # Reconstruire l'index spatial
        self._build_spatial_index()
        
        self.logger.info(f"Zone ajoutée: {zone.name} ({zone.id})")
        return True
    
    def remove_zone(self, zone_id: str) -> bool:
        """Supprime une zone de suivi"""
        if zone_id not in self.zones:
            self.logger.warning(f"Zone {zone_id} non trouvée")
            return False
        
        # Retirer les objets de cette zone
        if zone_id in self.zone_objects:
            for obj_id in self.zone_objects[zone_id]:
                if obj_id in self.tracked_objects:
                    self.tracked_objects[obj_id].zone_id = None
        
        # Supprimer la zone
        del self.zones[zone_id]
        del self.zone_objects[zone_id]
        del self.occupancy_history[zone_id]
        
        # Reconstruire l'index spatial
        self._build_spatial_index()
        
        self.logger.info(f"Zone supprimée: {zone_id}")
        return True
    
    def update_zone(self, zone_id: str, **kwargs) -> bool:
        """Met à jour une zone existante"""
        if zone_id not in self.zones:
            self.logger.warning(f"Zone {zone_id} non trouvée")
            return False
        
        zone = self.zones[zone_id]
        
        for key, value in kwargs.items():
            if hasattr(zone, key):
                setattr(zone, key, value)
        
        # Reconstruire l'index spatial
        self._build_spatial_index()
        
        self.logger.info(f"Zone mise à jour: {zone_id}")
        return True
    
    def draw_occupancy_visualization(self,
                                    image: np.ndarray,
                                    show_zones: bool = True,
                                    show_objects: bool = True,
                                    show_stats: bool = True) -> np.ndarray:
        """
        Dessine la visualisation d'occupation
        
        Args:
            image: Image originale
            show_zones: Afficher les zones
            show_objects: Afficher les objets suivis
            show_stats: Afficher les statistiques
            
        Returns:
            Image visualisée
        """
        result_image = image.copy()
        
        # Couleurs par statut d'occupation
        status_colors = {
            OccupancyStatus.EMPTY: (0, 255, 0),      # Vert
            OccupancyStatus.LOW: (0, 255, 255),      # Jaune
            OccupancyStatus.MEDIUM: (0, 165, 255),   # Orange
            OccupancyStatus.HIGH: (0, 0, 255),       # Rouge
            OccupancyStatus.FULL: (0, 0, 139),       # Rouge foncé
            OccupancyStatus.OVERFLOW: (128, 0, 128)  # Violet
        }
        
        # Dessiner les zones
        if show_zones:
            for zone in self.zones.values():
                # Couleur selon le statut
                color = status_colors.get(zone.status, (128, 128, 128))
                
                # Dessiner le polygone
                if len(zone.polygon) >= 3:
                    pts = np.array(zone.polygon, np.int32)
                    pts = pts.reshape((-1, 1, 2))
                    
                    # Contour
                    cv2.polylines(result_image, [pts], True, color, 2)
                    
                    # Remplissage avec transparence
                    overlay = result_image.copy()
                    cv2.fillPoly(overlay, [pts], color)
                    cv2.addWeighted(overlay, 0.2, result_image, 0.8, 0, result_image)
                    
                    # Étiquette
                    if zone.show_label:
                        # Calculer le centre
                        x_coords = [p[0] for p in zone.polygon]
                        y_coords = [p[1] for p in zone.polygon]
                        center_x = int(sum(x_coords) / len(x_coords))
                        center_y = int(sum(y_coords) / len(y_coords))
                        
                        # Texte
                        label = zone.name
                        if zone.show_count:
                            label += f": {zone.current_count}/{zone.capacity}"
                        
                        cv2.putText(
                            result_image,
                            label,
                            (center_x - 50, center_y),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.5,
                            (255, 255, 255),
                            2
                        )
                        cv2.putText(
                            result_image,
                            label,
                            (center_x - 50, center_y),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.5,
                            color,
                            1
                        )
        
        # Dessiner les objets suivis
        if show_objects:
            for obj in self.tracked_objects.values():
                # Couleur par type d'objet
                obj_colors = {
                    ObjectType.PERSON: (0, 255, 0),
                    ObjectType.CAR: (255, 0, 0),
                    ObjectType.TRUCK: (0, 0, 255),
                    ObjectType.BUS: (255, 255, 0),
                    ObjectType.MOTORCYCLE: (255, 0, 255),
                    ObjectType.BICYCLE: (0, 255, 255)
                }
                
                color = obj_colors.get(obj.object_type, (200, 200, 200))
                
                # Bounding box
                bbox = [int(x) for x in obj.bbox]
                cv2.rectangle(
                    result_image,
                    (bbox[0], bbox[1]),
                    (bbox[2], bbox[3]),
                    color,
                    1
                )
                
                # ID et type
                label = f"{obj.object_type.value} {obj.id[-4:]}"
                cv2.putText(
                    result_image,
                    label,
                    (bbox[0], bbox[1] - 5),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.4,
                    color,
                    1
                )
                
                # Centroïde
                cv2.circle(
                    result_image,
                    (int(obj.centroid[0]), int(obj.centroid[1])),
                    3,
                    color,
                    -1
                )
        
        # Statistiques générales
        if show_stats:
            total_objects = len(self.tracked_objects)
            total_capacity = sum(zone.capacity for zone in self.zones.values())
            total_occupied = sum(zone.current_count for zone in self.zones.values())
            
            stats_text = [
                f"Objets: {total_objects}",
                f"Zones: {len(self.zones)}",
                f"Occupation: {total_occupied}/{total_capacity}",
                f"Taux: {total_occupied/total_capacity:.0%}" if total_capacity > 0 else "Taux: N/A"
            ]
            
            y_offset = 30
            for text in stats_text:
                cv2.putText(
                    result_image,
                    text,
                    (image.shape[1] - 200, y_offset),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    (0, 0, 0),
                    3
                )
                cv2.putText(
                    result_image,
                    text,
                    (image.shape[1] - 200, y_offset),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    (255, 255, 255),
                    1
                )
                y_offset += 25
        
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
    
    def export_occupancy_data(self,
                             output_file: str,
                             format: str = "json",
                             include_history: bool = False) -> bool:
        """
        Exporte les données d'occupation
        
        Args:
            output_file: Fichier de sortie
            format: Format d'export (json, csv)
            include_history: Inclure l'historique
            
        Returns:
            True si succès
        """
        try:
            output_path = Path(output_file)
            ensure_dir(output_path.parent)
            
            # Préparer les données
            export_data = {
                "export_time": time.time(),
                "zones": {zone_id: zone.to_dict() for zone_id, zone in self.zones.items()},
                "objects_tracked": len(self.tracked_objects),
                "statistics": self.tracking_stats.copy()
            }
            
            if include_history:
                export_data["history"] = self.occupancy_history
            
            if format == "json":
                safe_write(output_path, export_data)
            
            elif format == "csv":
                import csv
                
                # Créer les lignes pour les zones
                rows = []
                for zone in self.zones.values():
                    row = {
                        "zone_id": zone.id,
                        "zone_name": zone.name,
                        "zone_type": zone.zone_type.value,
                        "current_count": zone.current_count,
                        "capacity": zone.capacity,
                        "occupancy_rate": f"{zone.occupancy_rate:.1%}",
                        "status": zone.status.value,
                        "objects": len(self.zone_objects.get(zone.id, set()))
                    }
                    rows.append(row)
                
                if rows:
                    with open(output_path, 'w', newline='', encoding='utf-8') as f:
                        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
                        writer.writeheader()
                        writer.writerows(rows)
            
            else:
                raise ValueError(f"Format non supporté: {format}")
            
            self.logger.info(f"Données exportées: {output_path}")
            return True
            
        except Exception as e:
            self.logger.error(f"Erreur export données: {e}")
            return False
    
    def get_metrics(self) -> Dict[str, Any]:
        """Retourne les métriques du suiveur"""
        return {
            "tracking": self.tracking_stats.copy(),
            "zones": {
                "total": len(self.zones),
                "by_status": {
                    status.value: sum(1 for z in self.zones.values() if z.status == status)
                    for status in OccupancyStatus
                }
            },
            "objects": {
                "total_tracked": self.tracking_stats["total_objects_tracked"],
                "current": len(self.tracked_objects),
                "by_type": {}
            }
        }

# -------------------------------------------------------------------
# Fabrique simplifiée
# -------------------------------------------------------------------

def create_occupancy_tracker(config_dict: Dict[str, Any], 
                           alert_callback: Optional[Callable] = None) -> OccupancyTracker:
    """
    Crée un suiveur d'occupation à partir d'un dictionnaire de configuration
    
    Args:
        config_dict: Configuration au format dictionnaire
        alert_callback: Callback pour les alertes
        
    Returns:
        Instance de OccupancyTracker
    """
    # Convertir les données des zones
    if 'zones' in config_dict:
        zones_data = config_dict['zones']
        config_dict['zones'] = [Zone.from_dict(z) for z in zones_data]
    
    # Convertir les strings en Enums
    if 'tracking_method' in config_dict and isinstance(config_dict['tracking_method'], str):
        config_dict['tracking_method'] = TrackingMethod(config_dict['tracking_method'])
    
    config = OccupancyConfig(**config_dict)
    return OccupancyTracker(config, alert_callback)

# -------------------------------------------------------------------
# Zones prédéfinies pour parking
# -------------------------------------------------------------------

def create_parking_zones(parking_layout: Dict[str, Any]) -> List[Zone]:
    """
    Crée des zones de parking à partir d'une configuration de layout
    
    Args:
        parking_layout: Configuration du parking
        
    Returns:
        Liste de zones de parking
    """
    zones = []
    
    # Exemple: parking avec 10 places
    spot_width = 100
    spot_height = 200
    spacing = 20
    
    for i in range(10):
        row = i // 5
        col = i % 5
        
        x1 = 50 + col * (spot_width + spacing)
        y1 = 50 + row * (spot_height + spacing)
        x2 = x1 + spot_width
        y2 = y1 + spot_height
        
        zone = Zone(
            id=f"parking_spot_{i+1:02d}",
            name=f"Place {i+1}",
            zone_type=ZoneType.PARKING_SPOT,
            polygon=[
                [x1, y1],
                [x2, y1],
                [x2, y2],
                [x1, y2]
            ],
            capacity=1,
            color=(0, 255, 0) if i % 2 == 0 else (0, 200, 200)
        )
        
        zones.append(zone)
    
    # Zone d'entrée
    entrance_zone = Zone(
        id="entrance",
        name="Entrée parking",
        zone_type=ZoneType.ENTRANCE,
        polygon=[
            [50, 500],
            [300, 500],
            [300, 550],
            [50, 550]
        ],
        capacity=5,
        color=(255, 0, 0)
    )
    
    zones.append(entrance_zone)
    
    return zones

# -------------------------------------------------------------------
# Test et démonstration
# -------------------------------------------------------------------

def test_occupancy_tracker():
    """Test du suiveur d'occupation"""
    print("🧪 TEST DU SUIVEUR D'OCCUPATION")
    print("=" * 60)
    
    # Créer des zones de test
    zones = create_parking_zones({})
    
    # Configuration de test
    config = OccupancyConfig(
        zones=zones,
        tracking_method=TrackingMethod.CENTROID,
        alert_on_full=True,
        alert_threshold=0.8,
        update_interval=0.5
    )
    
    try:
        # Créer le suiveur
        tracker = OccupancyTracker(config)
        tracker.start()
        
        print(f"Zones créées: {len(zones)}")
        
        # Simuler des détections
        test_detections = [
            {
                "bbox": [100, 100, 180, 250],
                "class": "car",
                "confidence": 0.9
            },
            {
                "bbox": [250, 100, 330, 250],
                "class": "car",
                "confidence": 0.8
            },
            {
                "bbox": [400, 100, 480, 250],
                "class": "car",
                "confidence": 0.7
            }
        ]
        
        # Créer une image de test
        test_image = np.zeros((600, 800, 3), dtype=np.uint8)
        
        print("\n⏳ Simulation de détections...")
        
        # Mettre à jour avec les détections
        result = tracker.update_with_detections(
            test_detections,
            image=test_image,
            camera_id="parking_cam",
            frame_id=1
        )
        
        if result["success"]:
            print(f"✅ Mise à jour réussie en {result['processing_time']*1000:.1f}ms")
            print(f"  - Objets suivis: {result['objects_tracked']}")
            print(f"  - Zones mises à jour: {result['zones_updated']}")
        
        # Attendre pour le suivi
        time.sleep(1)
        
        # Afficher l'occupation
        print("\n📊 Occupation actuelle:")
        occupancy = tracker.get_all_occupancy()
        
        for zone_id, zone_data in occupancy.items():
            if zone_data["current_count"] > 0:
                print(f"  - {zone_data['name']}: {zone_data['current_count']}/{zone_data['capacity']} "
                      f"({zone_data['occupancy_rate']:.0%}) - {zone_data['status']}")
        
        # Statistiques
        stats = tracker.get_occupancy_statistics("parking_spot_01")
        if stats:
            print(f"\n📈 Statistiques place 01:")
            print(f"  - Min: {stats.min_count}, Max: {stats.max_count}")
            print(f"  - Moyenne: {stats.avg_count:.1f}")
            print(f"  - Tendance: {stats.trend}")
        
        # Prédiction
        prediction = tracker.predict_occupancy("parking_spot_01")
        if prediction.get("success"):
            print(f"\n🔮 Prédiction place 01:")
            print(f"  - Comptage: {prediction['predicted_count']:.1f}")
            print(f"  - Taux: {prediction['predicted_rate']:.0%}")
        
        # Visualisation
        print("\n🎨 Test de visualisation...")
        viz_image = tracker.draw_occupancy_visualization(
            test_image,
            show_zones=True,
            show_objects=True,
            show_stats=True
        )
        
        output_path = "test_occupancy.jpg"
        cv2.imwrite(output_path, viz_image)
        print(f"  Image sauvegardée: {output_path}")
        
        # Export
        print("\n📤 Export des données...")
        success = tracker.export_occupancy_data(
            "test_occupancy.json",
            format="json",
            include_history=True
        )
        
        if success:
            print("  Données exportées avec succès")
        
        # Métriques
        metrics = tracker.get_metrics()
        print(f"\n📊 Métriques système:")
        print(f"  - Objets totaux: {metrics['tracking']['total_objects_tracked']}")
        print(f"  - Objets actuels: {metrics['tracking']['current_objects']}")
        print(f"  - Zones: {metrics['zones']['total']}")
        
        # Arrêter le tracker
        tracker.stop()
        
        print("\n✅ Test terminé avec succès")
        
    except Exception as e:
        print(f"❌ Erreur lors du test: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_occupancy_tracker()