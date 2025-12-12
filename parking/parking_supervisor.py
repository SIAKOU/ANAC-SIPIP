"""
parking_supervisor.py - Système de supervision intelligent de parking
====================================================================

Système complet de gestion et supervision de parking avec :
- Détection et suivi des véhicules en temps réel
- Gestion des places de parking
- Calcul d'occupation et statistiques
- Détection d'incidents et anomalies
- Intégration avec les systèmes de paiement
- Dashboard et reporting
- Alertes intelligentes
"""

import os
import sys
import time
import json
import logging
import threading
import queue
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple, Union, Callable
from dataclasses import dataclass, field, asdict
from enum import Enum
from datetime import datetime, timedelta
import statistics

import cv2
import numpy as np

# Import des composants
from detection.detector import DetectionEngine, DetectionConfig, DetectionModelType
from detection.safety_check import SafetyChecker, SafetyConfig
from parking.occupancy_tracker import OccupancyTracker, OccupancyConfig, Zone, ZoneType
from utils import (
    get_logger, error_handler, retry_on_error, 
    format_duration, Timer,
    safe_write, safe_read, ensure_dir,
    resize_image, save_image
)
# Import MetricsCollector from core/utils.py specifically
from core.utils import MetricsCollector

# -------------------------------------------------------------------
# Types et Enums
# -------------------------------------------------------------------

class ParkingType(Enum):
    """Types de parking"""
    SURFACE = "surface"          # Parking de surface
    UNDERGROUND = "underground"  # Parking souterrain
    MULTI_LEVEL = "multi_level"  # Parking à étages
    PRIVATE = "private"          # Parking privé
    PUBLIC = "public"           # Parking public
    SHOPPING = "shopping"       # Parking de centre commercial
    HOSPITAL = "hospital"       # Parking d'hôpital
    AIRPORT = "airport"         # Parking d'aéroport

class VehicleStatus(Enum):
    """Statuts des véhicules"""
    ENTERING = "entering"        # En train d'entrer
    PARKED = "parked"           # Stationné
    LEAVING = "leaving"         # En train de sortir
    EXITED = "exited"           # Sorti
    VIOLATION = "violation"     # Infraction
    RESERVED = "reserved"       # Réservé
    DISABLED = "disabled"       # Place handicapée

class IncidentType(Enum):
    """Types d'incidents"""
    DOUBLE_PARKING = "double_parking"      # Double stationnement
    WRONG_SPOT = "wrong_spot"             # Mauvaise place
    TIME_EXCEEDED = "time_exceeded"       # Temps dépassé
    NO_PAYMENT = "no_payment"             # Non-paiement
    UNAUTHORIZED_ACCESS = "unauthorized_access" # Accès non autorisé
    OBSTRUCTION = "obstruction"           # Obstruction
    ACCIDENT = "accident"                 # Accident
    THEFT = "theft"                       # Vol/tentative
    VANDALISM = "vandalism"               # Vandalisme
    FIRE = "fire"                         # Incendie
    FLOOD = "flood"                       # Inondation

class AlertPriority(Enum):
    """Priorités des alertes"""
    LOW = "low"           # Basse priorité
    MEDIUM = "medium"     # Moyenne priorité
    HIGH = "high"         # Haute priorité
    CRITICAL = "critical" # Priorité critique

# -------------------------------------------------------------------
# Classes de données
# -------------------------------------------------------------------

@dataclass
class ParkingSpot:
    """Place de parking individuelle"""
    id: str
    zone_id: str
    spot_number: str
    spot_type: str = "regular"  # regular, disabled, electric, reserved, family
    status: VehicleStatus = VehicleStatus.PARKED
    vehicle_id: Optional[str] = None
    vehicle_type: Optional[str] = None
    license_plate: Optional[str] = None
    entry_time: Optional[float] = None
    exit_time: Optional[float] = None
    duration: float = 0.0
    paid: bool = False
    payment_amount: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    # Coordonnées
    polygon: List[List[float]] = field(default_factory=list)  # [[x1,y1], ...]
    center: Tuple[float, float] = (0, 0)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convertit en dictionnaire"""
        return {
            "id": self.id,
            "zone_id": self.zone_id,
            "spot_number": self.spot_number,
            "spot_type": self.spot_type,
            "status": self.status.value,
            "vehicle_id": self.vehicle_id,
            "vehicle_type": self.vehicle_type,
            "license_plate": self.license_plate,
            "entry_time": self.entry_time,
            "exit_time": self.exit_time,
            "duration": self.duration,
            "paid": self.paid,
            "payment_amount": float(self.payment_amount),
            "metadata": self.metadata,
            "polygon": self.polygon,
            "center": self.center
        }
    
    def is_occupied(self) -> bool:
        """Vérifie si la place est occupée"""
        return self.status in [VehicleStatus.PARKED, VehicleStatus.ENTERING, VehicleStatus.LEAVING]
    
    def calculate_duration(self) -> float:
        """Calcule la durée de stationnement"""
        if self.entry_time is None:
            return 0.0
        
        end_time = self.exit_time if self.exit_time else time.time()
        return end_time - self.entry_time
    
    def update_status(self, new_status: VehicleStatus, vehicle_data: Dict[str, Any] = None):
        """Met à jour le statut de la place"""
        old_status = self.status
        self.status = new_status
        
        if vehicle_data:
            self.vehicle_id = vehicle_data.get("id")
            self.vehicle_type = vehicle_data.get("type")
            self.license_plate = vehicle_data.get("license_plate")
        
        # Gérer les timestamps
        if new_status == VehicleStatus.ENTERING:
            self.entry_time = time.time()
            self.exit_time = None
            self.duration = 0.0
        
        elif new_status == VehicleStatus.PARKED:
            if self.entry_time is None:
                self.entry_time = time.time()
        
        elif new_status == VehicleStatus.LEAVING:
            self.exit_time = time.time()
            if self.entry_time:
                self.duration = self.exit_time - self.entry_time
        
        elif new_status == VehicleStatus.EXITED:
            if self.exit_time is None:
                self.exit_time = time.time()
            if self.entry_time:
                self.duration = self.exit_time - self.entry_time
            # Réinitialiser
            self.vehicle_id = None
            self.vehicle_type = None
            self.license_plate = None

@dataclass
class ParkingZone:
    """Zone de parking (groupe de places)"""
    id: str
    name: str
    level: int = 1
    zone_type: str = "general"
    capacity: int = 0
    occupied: int = 0
    available: int = 0
    occupancy_rate: float = 0.0
    spots: Dict[str, ParkingSpot] = field(default_factory=dict)
    
    # Tarification
    hourly_rate: float = 2.5
    daily_max: float = 20.0
    free_minutes: int = 15
    
    # Statistiques
    total_vehicles_today: int = 0
    revenue_today: float = 0.0
    avg_duration: float = 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convertit en dictionnaire"""
        return {
            "id": self.id,
            "name": self.name,
            "level": self.level,
            "zone_type": self.zone_type,
            "capacity": self.capacity,
            "occupied": self.occupied,
            "available": self.available,
            "occupancy_rate": float(self.occupancy_rate),
            "spots_count": len(self.spots),
            "hourly_rate": float(self.hourly_rate),
            "daily_max": float(self.daily_max),
            "free_minutes": self.free_minutes,
            "total_vehicles_today": self.total_vehicles_today,
            "revenue_today": float(self.revenue_today),
            "avg_duration": float(self.avg_duration)
        }
    
    def update_statistics(self):
        """Met à jour les statistiques de la zone"""
        self.capacity = len(self.spots)
        self.occupied = sum(1 for spot in self.spots.values() if spot.is_occupied())
        self.available = self.capacity - self.occupied
        self.occupancy_rate = self.occupied / self.capacity if self.capacity > 0 else 0.0
        
        # Calculer la durée moyenne
        durations = [spot.duration for spot in self.spots.values() if spot.duration > 0]
        if durations:
            self.avg_duration = statistics.mean(durations)

@dataclass
class ParkingIncident:
    """Incident détecté dans le parking"""
    id: str
    incident_type: IncidentType
    spot_id: Optional[str] = None
    zone_id: Optional[str] = None
    vehicle_id: Optional[str] = None
    license_plate: Optional[str] = None
    description: str = ""
    priority: AlertPriority = AlertPriority.MEDIUM
    timestamp: float = field(default_factory=time.time)
    resolved: bool = False
    resolved_by: Optional[str] = None
    resolved_at: Optional[float] = None
    evidence_images: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convertit en dictionnaire"""
        return {
            "id": self.id,
            "incident_type": self.incident_type.value,
            "spot_id": self.spot_id,
            "zone_id": self.zone_id,
            "vehicle_id": self.vehicle_id,
            "license_plate": self.license_plate,
            "description": self.description,
            "priority": self.priority.value,
            "timestamp": self.timestamp,
            "resolved": self.resolved,
            "resolved_by": self.resolved_by,
            "resolved_at": self.resolved_at,
            "evidence_images": self.evidence_images,
            "metadata": self.metadata
        }

@dataclass
class ParkingConfig:
    """Configuration du système de parking"""
    # Général
    parking_id: str
    parking_name: str
    parking_type: ParkingType
    address: str = ""
    total_capacity: int = 100
    levels: int = 1
    
    # Détection
    detection_config: DetectionConfig = field(default_factory=lambda: DetectionConfig(
        model_type=DetectionModelType.YOLOv8,
        model_path="models/yolov8n.pt",
        target_classes=[2, 5, 7],  # voitures, bus, camions
        confidence_threshold=0.3,
        resize_width=1280,
        resize_height=720,
        enable_tracking=True
    ))
    
    # Suivi d'occupation
    occupancy_config: OccupancyConfig = field(default_factory=lambda: OccupancyConfig(
        tracking_method="centroid",
        enable_motion_detection=True,
        alert_on_full=True,
        alert_threshold=0.9
    ))
    
    # Sécurité
    safety_config: SafetyConfig = field(default_factory=lambda: SafetyConfig(
        vest_enabled=True,
        helmet_enabled=True,
        vest_required=True,
        helmet_required=True
    ))
    
    # Zones et places
    zones: List[ParkingZone] = field(default_factory=list)
    
    # Entrées/sorties
    entrances: List[Dict] = field(default_factory=list)
    exits: List[Dict] = field(default_factory=list)
    
    # Tarification
    pricing_strategy: str = "hourly"  # hourly, daily, fixed
    base_hourly_rate: float = 2.5
    peak_hour_multiplier: float = 1.5
    free_period_minutes: int = 15
    
    # Alertes
    alert_on_double_parking: bool = True
    alert_on_time_exceeded: bool = True
    alert_on_wrong_spot: bool = True
    alert_on_no_payment: bool = True
    
    # Performance
    processing_interval: float = 1.0
    history_retention_days: int = 30
    
    def __post_init__(self):
        """Convertit les dictionnaires de zones en objets ParkingZone si nécessaire"""
        if self.zones and isinstance(self.zones[0], dict):
            # Convertir les dictionnaires en objets ParkingZone
            converted_zones = []
            for zone_dict in self.zones:
                # Créer un objet ParkingZone à partir du dictionnaire
                zone_obj = ParkingZone(
                    id=zone_dict["id"],
                    name=zone_dict["name"],
                    level=zone_dict.get("level", 1),
                    zone_type=zone_dict.get("zone_type", "general"),
                    hourly_rate=zone_dict.get("hourly_rate", 2.5)
                )
                converted_zones.append(zone_obj)
            self.zones = converted_zones
    
    def validate(self) -> List[str]:
        """Valide la configuration"""
        errors = []
        
        if not self.parking_id:
            errors.append("parking_id est requis")
        
        if not self.parking_name:
            errors.append("parking_name est requis")
        
        if self.total_capacity <= 0:
            errors.append("total_capacity doit être positif")
        
        if self.levels <= 0:
            errors.append("levels doit être positif")
        
        # Valider les sous-configurations
        detection_errors = self.detection_config.validate()
        errors.extend([f"Detection: {e}" for e in detection_errors])
        
        occupancy_errors = self.occupancy_config.validate()
        errors.extend([f"Occupancy: {e}" for e in occupancy_errors])
        
        return errors

# -------------------------------------------------------------------
# Système de reconnaissance de plaques
# -------------------------------------------------------------------

class LicensePlateRecognizer:
    """Reconnaissance simplifiée de plaques d'immatriculation"""
    
    def __init__(self):
        self.logger = get_logger("license_plate_recognizer")
        self.enabled = False
        
        # Essayer de charger un modèle de reconnaissance
        try:
            # Ici, on pourrait intégrer EasyOCR, Tesseract, ou un modèle custom
            # Pour l'instant, simulation basique
            self.enabled = True
            self.logger.info("Reconnaissance de plaques initialisée (mode simulation)")
            
        except Exception as e:
            self.logger.warning(f"Reconnaissance de plaques non disponible: {e}")
    
    def recognize(self, vehicle_roi: np.ndarray) -> Optional[str]:
        """
        Reconnaît la plaque d'immatriculation
        
        Args:
            vehicle_roi: ROI du véhicule
            
        Returns:
            Numéro de plaque ou None
        """
        if not self.enabled or vehicle_roi is None:
            return None
        
        try:
            # Simulation: générer un faux numéro de plaque
            # Dans un vrai système, utiliser EasyOCR ou Tesseract
            
            # Format français: AA-123-AA
            import random
            letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
            numbers = "0123456789"
            
            plate = (
                random.choice(letters) + random.choice(letters) + "-"
                + random.choice(numbers) + random.choice(numbers) + random.choice(numbers) + "-"
                + random.choice(letters) + random.choice(letters)
            )
            
            return plate
            
        except Exception as e:
            self.logger.error(f"Erreur reconnaissance plaque: {e}")
            return None

# -------------------------------------------------------------------
# Gestionnaire de paiement
# -------------------------------------------------------------------

class PaymentManager:
    """Gestionnaire des paiements de parking"""
    
    def __init__(self, base_rate: float = 2.5, daily_max: float = 20.0):
        self.base_rate = base_rate
        self.daily_max = daily_max
        self.logger = get_logger("payment_manager")
        
        # Transactions
        self.transactions: Dict[str, List[Dict]] = {}
        
        # Tarifs spéciaux
        self.special_rates = {
            "disabled": 0.0,        # Gratuit pour handicapés
            "electric": base_rate * 0.8,  # 20% de réduction pour électriques
            "family": base_rate * 0.9,    # 10% de réduction famille
            "reserved": base_rate * 1.2   # 20% plus cher pour réservé
        }
    
    def calculate_fee(self, 
                     duration_minutes: float, 
                     spot_type: str = "regular",
                     peak_hours: bool = False) -> float:
        """
        Calcule les frais de stationnement
        
        Args:
            duration_minutes: Durée en minutes
            spot_type: Type de place
            peak_hours: Heures de pointe
            
        Returns:
            Montant à payer
        """
        # Période gratuite
        if duration_minutes <= 15:  # 15 minutes gratuites
            return 0.0
        
        # Tarif de base
        rate = self.special_rates.get(spot_type, self.base_rate)
        
        if peak_hours:
            rate *= 1.5  # 50% supplémentaire heures de pointe
        
        # Calcul par tranches
        hours = duration_minutes / 60.0
        
        if hours <= 1:
            amount = rate
        elif hours <= 3:
            amount = rate + (rate * 0.8 * (hours - 1))
        elif hours <= 6:
            amount = rate * 2.5 + (rate * 0.6 * (hours - 3))
        else:
            amount = rate * 4.3 + (rate * 0.4 * (hours - 6))
        
        # Plafond journalier
        amount = min(amount, self.daily_max)
        
        # Arrondir à 2 décimales
        return round(amount, 2)
    
    def record_payment(self, 
                      spot_id: str, 
                      amount: float, 
                      payment_method: str = "cash",
                      paid_by: Optional[str] = None) -> bool:
        """
        Enregistre un paiement
        
        Args:
            spot_id: ID de la place
            amount: Montant payé
            payment_method: Méthode de paiement
            paid_by: Payer par
            
        Returns:
            True si succès
        """
        try:
            transaction = {
                "spot_id": spot_id,
                "amount": amount,
                "payment_method": payment_method,
                "paid_by": paid_by,
                "timestamp": time.time(),
                "transaction_id": f"TX{int(time.time() * 1000)}"
            }
            
            if spot_id not in self.transactions:
                self.transactions[spot_id] = []
            
            self.transactions[spot_id].append(transaction)
            
            self.logger.info(f"Paiement enregistré: {spot_id} - {amount}€")
            return True
            
        except Exception as e:
            self.logger.error(f"Erreur enregistrement paiement: {e}")
            return False
    
    def get_transactions(self, 
                        spot_id: Optional[str] = None,
                        start_time: Optional[float] = None,
                        end_time: Optional[float] = None) -> List[Dict]:
        """Récupère les transactions"""
        all_transactions = []
        
        if spot_id:
            if spot_id in self.transactions:
                all_transactions.extend(self.transactions[spot_id])
        else:
            for spot_transactions in self.transactions.values():
                all_transactions.extend(spot_transactions)
        
        # Filtrer par période
        if start_time or end_time:
            filtered = []
            for tx in all_transactions:
                timestamp = tx.get("timestamp", 0)
                
                if start_time and timestamp < start_time:
                    continue
                if end_time and timestamp > end_time:
                    continue
                
                filtered.append(tx)
            
            return filtered
        
        return all_transactions
    
    def get_revenue_statistics(self, 
                              period_hours: int = 24) -> Dict[str, Any]:
        """Calcule les statistiques de revenus"""
        cutoff = time.time() - (period_hours * 3600)
        
        transactions = []
        for spot_transactions in self.transactions.values():
            for tx in spot_transactions:
                if tx.get("timestamp", 0) >= cutoff:
                    transactions.append(tx)
        
        if not transactions:
            return {
                "period_hours": period_hours,
                "total_transactions": 0,
                "total_revenue": 0.0,
                "avg_transaction": 0.0
            }
        
        total_revenue = sum(tx.get("amount", 0) for tx in transactions)
        
        return {
            "period_hours": period_hours,
            "total_transactions": len(transactions),
            "total_revenue": total_revenue,
            "avg_transaction": total_revenue / len(transactions),
            "by_payment_method": {},
            "timestamp": time.time()
        }

# -------------------------------------------------------------------
# Système principal de supervision de parking
# -------------------------------------------------------------------

class ParkingSupervisor:
    """
    Système principal de supervision de parking
    Coordonne tous les composants pour la gestion intelligente du parking
    """
    
    def __init__(self, 
                 config: ParkingConfig,
                 alert_callback: Optional[Callable] = None):
        """
        Initialise le superviseur de parking
        
        Args:
            config: Configuration du parking
            alert_callback: Callback pour les alertes
        """
        self.config = config
        self.alert_callback = alert_callback
        self.logger = get_logger("parking_supervisor")
        
        # Validation
        errors = config.validate()
        if errors:
            for error in errors:
                self.logger.error(f"Erreur configuration: {error}")
            raise ValueError("Configuration invalide")
        
        # Composants
        self.detection_engine = None
        self.occupancy_tracker = None
        self.safety_checker = None
        self.license_plate_recognizer = LicensePlateRecognizer()
        self.payment_manager = PaymentManager(
            base_rate=config.base_hourly_rate,
            daily_max=config.daily_max
        )
        
        # Données
        self.parking_spots: Dict[str, ParkingSpot] = {}
        self.parking_zones: Dict[str, ParkingZone] = {}
        self.active_incidents: Dict[str, ParkingIncident] = {}
        self.vehicle_tracking: Dict[str, Dict] = {}
        
        # File d'attente pour le traitement
        self.processing_queue = queue.Queue(maxsize=100)
        
        # Métriques
        self.metrics_collector = MetricsCollector()
        self.daily_stats = {
            "date": datetime.now().date().isoformat(),
            "total_vehicles": 0,
            "current_occupancy": 0,
            "total_revenue": 0.0,
            "incidents_count": 0,
            "avg_duration": 0.0
        }
        
        # Initialisation
        self._initialize_components()
        self._initialize_zones()
        self._load_data()
        
        # Threads
        self.processing_thread = None
        self.monitoring_thread = None
        self.running = False
        
        self.logger.info(f"Superviseur de parking initialisé: {config.parking_name}")
        self.logger.info(f"Capacité: {config.total_capacity} places")
        self.logger.info(f"Niveaux: {config.levels}")
    
    def _initialize_components(self):
        """Initialise tous les composants"""
        try:
            # Moteur de détection
            self.logger.info("Initialisation du moteur de détection...")
            # Convert dict to DetectionConfig
            if isinstance(self.config.detection_config, dict):
                # Make a copy to avoid modifying the original config
                detection_config_dict = self.config.detection_config.copy()
                # Convert model_type string to enum if needed
                if 'model_type' in detection_config_dict and isinstance(detection_config_dict['model_type'], str):
                    try:
                        detection_config_dict['model_type'] = DetectionModelType(detection_config_dict['model_type'])
                    except ValueError:
                        # If conversion fails, use MOG2 as fallback
                        detection_config_dict['model_type'] = DetectionModelType.MOG2
                detection_config = DetectionConfig(**detection_config_dict)
            else:
                detection_config = self.config.detection_config                
            self.detection_engine = DetectionEngine(
                detection_config,
                alert_callback=self._handle_detection_alert
            )
            
            # Suiveur d'occupation
            self.logger.info("Initialisation du suiveur d'occupation...")
            # Convert dict to OccupancyConfig
            if isinstance(self.config.occupancy_config, dict):
                # Convert tracking_method string to enum if needed
                occupancy_dict = self.config.occupancy_config.copy()
                if 'tracking_method' in occupancy_dict and isinstance(occupancy_dict['tracking_method'], str):
                    from parking.occupancy_tracker import TrackingMethod
                    occupancy_dict['tracking_method'] = TrackingMethod(occupancy_dict['tracking_method'])
                occupancy_config = OccupancyConfig(**occupancy_dict)
            else:
                occupancy_config = self.config.occupancy_config
                
            self.occupancy_tracker = OccupancyTracker(
                occupancy_config,
                alert_callback=self._handle_occupancy_alert
            )
            
            # Vérificateur de sécurité
            self.logger.info("Initialisation du vérificateur de sécurité...")
            # Convert dict to SafetyConfig
            if isinstance(self.config.safety_config, dict):
                safety_config = SafetyConfig(**self.config.safety_config)
            else:
                safety_config = self.config.safety_config
                
            self.safety_checker = SafetyChecker(safety_config)
            
            self.logger.info("Tous les composants initialisés")
            
        except Exception as e:
            self.logger.error(f"Erreur initialisation composants: {e}")
            raise
    
    def _initialize_zones(self):
        """Initialise les zones et places de parking"""
        self.logger.info("Initialisation des zones de parking...")
        
        # Créer les zones à partir de la configuration
        for zone_config in self.config.zones:
            # Gérer les deux cas : zone_config peut être un dictionnaire ou un objet ParkingZone
            if isinstance(zone_config, dict):
                zone = ParkingZone(
                    id=zone_config["id"],
                    name=zone_config["name"],
                    level=zone_config.get("level", 1),
                    zone_type=zone_config.get("zone_type", "general"),
                    hourly_rate=zone_config.get("hourly_rate", self.config.base_hourly_rate)
                )
                spots_data = zone_config.get("spots", [])
            else:
                # zone_config est déjà un objet ParkingZone
                zone = zone_config
                spots_data = getattr(zone_config, 'spots', [])
                # Si spots_data est un dict, le convertir en liste
                if isinstance(spots_data, dict):
                    spots_data = list(spots_data.values())
            
            self.parking_zones[zone.id] = zone
            
            # Créer les places pour cette zone
            for spot_data in spots_data:
                # Gérer le cas où spot_data peut être un dictionnaire ou un objet
                if isinstance(spot_data, dict):
                    spot = ParkingSpot(
                        id=spot_data["id"],
                        zone_id=zone.id,
                        spot_number=spot_data["spot_number"],
                    spot_type=spot_data.get("spot_type", "regular"),
                        polygon=spot_data.get("polygon", []),
                        center=spot_data.get("center", (0, 0))
                    )
                else:
                    # spot_data est déjà un objet ParkingSpot
                    spot = spot_data
                    # S'assurer que le zone_id est correct
                    spot.zone_id = zone.id
                
                self.parking_spots[spot.id] = spot
                zone.spots[spot.id] = spot
            
            # Mettre à jour les statistiques de la zone
            zone.update_statistics()
        
        self.logger.info(f"{len(self.parking_zones)} zones créées")
        self.logger.info(f"{len(self.parking_spots)} places créées")
        
        # Configurer le suiveur d'occupation avec les zones
        occupancy_zones = []
        for spot in self.parking_spots.values():
            if spot.polygon and len(spot.polygon) >= 3:
                zone = Zone(
                    id=spot.id,
                    name=f"Place {spot.spot_number}",
                    zone_type=ZoneType.PARKING_SPOT,
                    polygon=spot.polygon,
                    capacity=1,
                    metadata={"spot_type": spot.spot_type}
                )
                occupancy_zones.append(zone)
        
        # Ajouter les zones au tracker
        for zone in occupancy_zones:
            self.occupancy_tracker.add_zone(zone)
    
    def _load_data(self):
        """Charge les données persistantes"""
        try:
            data_file = Path(f"./storage/parking/{self.config.parking_id}/data.json")
            if data_file.exists():
                # Read raw data
                raw_data = safe_read(data_file)
                if raw_data is None:
                    data = {}
                else:
                    # Parse JSON data
                    import json
                    data = json.loads(raw_data)
                
                # Charger les transactions
                if "transactions" in data:
                    self.payment_manager.transactions = data["transactions"]
                
                # Charger les statistiques quotidiennes
                if "daily_stats" in data:
                    today = datetime.now().date().isoformat()
                    if data["daily_stats"].get("date") == today:
                        self.daily_stats = data["daily_stats"]
                
                self.logger.info("Données historiques chargées")
                
        except Exception as e:
            self.logger.error(f"Erreur chargement données: {e}")
    
    def _save_data(self):
        """Sauvegarde les données persistantes"""
        try:
            data_dir = Path(f"./storage/parking/{self.config.parking_id}")
            ensure_dir(data_dir)
            
            data = {
                "parking_id": self.config.parking_id,
                "last_saved": time.time(),
                "transactions": self.payment_manager.transactions,
                "daily_stats": self.daily_stats,
                "parking_spots": {k: v.to_dict() for k, v in self.parking_spots.items()}
            }
            
            # Convert dictionary to JSON string for safe_write
            import json
            data_json = json.dumps(data, indent=2, ensure_ascii=False)
            safe_write(data_dir / "data.json", data_json)
            
        except Exception as e:
            self.logger.error(f"Erreur sauvegarde données: {e}")
    
    def start(self):
        """Démarre le superviseur de parking"""
        if self.running:
            self.logger.warning("Superviseur de parking déjà démarré")
            return
        
        self.running = True
        
        # Démarrer les composants
        if self.detection_engine:
            self.detection_engine.start()
        
        if self.occupancy_tracker:
            self.occupancy_tracker.start()
        
        # Thread de traitement
        self.processing_thread = threading.Thread(
            target=self._processing_loop,
            name="ParkingProcessing"
        )
        self.processing_thread.start()
        
        # Thread de monitoring
        self.monitoring_thread = threading.Thread(
            target=self._monitoring_loop,
            name="ParkingMonitoring"
        )
        self.monitoring_thread.start()
        
        self.logger.info("Superviseur de parking démarré")
    
    def stop(self):
        """Arrête le superviseur de parking"""
        self.running = False
        
        # Arrêter les composants
        if self.detection_engine:
            self.detection_engine.stop()
        
        if self.occupancy_tracker:
            self.occupancy_tracker.stop()
        
        # Attendre les threads
        if self.processing_thread:
            self.processing_thread.join(timeout=5)
        
        if self.monitoring_thread:
            self.monitoring_thread.join(timeout=5)
        
        # Sauvegarder les données
        self._save_data()
        
        self.logger.info("Superviseur de parking arrêté")
    
    def _processing_loop(self):
        """Boucle de traitement principale"""
        self.logger.info("Démarrage de la boucle de traitement")
        
        while self.running:
            try:
                # Traiter les éléments de la queue
                self._process_queue_items()
                
                # Mettre à jour les statistiques
                self._update_statistics()
                
                # Vérifier les incidents
                self._check_for_incidents()
                
                # Attendre l'intervalle de traitement
                time.sleep(self.config.processing_interval)
                
            except Exception as e:
                self.logger.error(f"Erreur boucle de traitement: {e}")
                time.sleep(1)
    
    def _monitoring_loop(self):
        """Boucle de monitoring"""
        monitor_interval = 60  # secondes
        
        while self.running:
            try:
                time.sleep(monitor_interval)
                
                # Vérifier la santé du système
                self._check_system_health()
                
                # Nettoyer les anciens incidents
                self._cleanup_old_incidents()
                
                # Mettre à jour les données quotidiennes
                self._update_daily_stats()
                
            except Exception as e:
                self.logger.error(f"Erreur boucle monitoring: {e}")
    
    def process_frame(self, 
                     image: np.ndarray, 
                     camera_id: str = "unknown",
                     frame_id: Optional[int] = None) -> Dict[str, Any]:
        """
        Traite une frame vidéo
        
        Args:
            image: Image à traiter
            camera_id: ID de la caméra
            frame_id: ID de la frame
            
        Returns:
            Résultats du traitement
        """
        start_time = time.time()
        
        try:
            # Détecter les véhicules
            detection_result = self.detection_engine.process_frame(
                image, camera_id, frame_id
            )
            
            # Mettre à jour le suivi d'occupation
            occupancy_result = self.occupancy_tracker.update_with_detections(
                [
                    {
                        "bbox": det.bbox_pixels,
                        "class": det.class_name,
                        "confidence": det.confidence
                    }
                    for det in detection_result.detections
                    if det.class_name in ["car", "truck", "bus"]
                ],
                image,
                camera_id,
                frame_id
            )
            
            # Traiter les véhicules détectés
            vehicle_detections = [
                det for det in detection_result.detections
                if det.class_name in ["car", "truck", "bus"]
            ]
            
            self._process_vehicle_detections(
                vehicle_detections, image, camera_id, frame_id
            )
            
            # Vérifier la sécurité du personnel
            safety_checks = []
            person_detections = [
                det for det in detection_result.detections
                if det.class_name == "person"
            ]
            
            if person_detections:
                persons_data = [
                    {"id": f"person_{i}", "bbox": det.bbox_pixels}
                    for i, det in enumerate(person_detections)
                ]
                
                safety_checks = self.safety_checker.check_multiple_persons(
                    image, persons_data, camera_id, frame_id
                )
            
            # Calculer le temps de traitement
            processing_time = time.time() - start_time
            
            # Enregistrer les métriques
            self.metrics_collector.record_metric(
                "frame_processing_time",
                processing_time,
                tags={"camera": camera_id, "frame_id": str(frame_id)}
            )
            
            return {
                "success": True,
                "processing_time": processing_time,
                "vehicles_detected": len(vehicle_detections),
                "persons_detected": len(person_detections),
                "safety_violations": len([c for c in safety_checks if c.safety_status != "compliant"]),
                "occupancy_data": self.occupancy_tracker.get_all_occupancy(),
                "camera_id": camera_id,
                "frame_id": frame_id,
                "timestamp": time.time()
            }
            
        except Exception as e:
            self.logger.error(f"Erreur traitement frame: {e}")
            return {
                "success": False,
                "error": str(e),
                "timestamp": time.time()
            }
    
    def _process_vehicle_detections(self,
                                  detections: List,
                                  image: np.ndarray,
                                  camera_id: str,
                                  frame_id: Optional[int]):
        """Traite les détections de véhicules"""
        for detection in detections:
            # Trouver la place correspondante
            spot_id = self._find_parking_spot_for_vehicle(detection)
            
            if spot_id:
                # Reconnaître la plaque (si activé)
                license_plate = None
                if self.license_plate_recognizer.enabled:
                    vehicle_roi = image[
                        detection.bbox_pixels[1]:detection.bbox_pixels[3],
                        detection.bbox_pixels[0]:detection.bbox_pixels[2]
                    ]
                    license_plate = self.license_plate_recognizer.recognize(vehicle_roi)
                
                # Mettre à jour l'état de la place
                self._update_parking_spot(
                    spot_id,
                    detection,
                    license_plate,
                    camera_id,
                    frame_id
                )
    
    def _find_parking_spot_for_vehicle(self, detection) -> Optional[str]:
        """Trouve la place de parking correspondant à un véhicule"""
        # Récupérer les zones d'occupation
        occupancy_zones = self.occupancy_tracker.get_all_occupancy()
        
        for zone_id, zone_data in occupancy_zones.items():
            if zone_data.get("current_count", 0) > 0:
                # Vérifier si cette zone correspond à une place de parking
                if zone_id in self.parking_spots:
                    # Vérifier si le véhicule est dans cette zone
                    spot = self.parking_spots[zone_id]
                    
                    if spot.contains_bbox(detection.bbox_pixels, threshold=0.6):
                        return zone_id
        
        return None
    
    def _update_parking_spot(self,
                           spot_id: str,
                           detection,
                           license_plate: Optional[str],
                           camera_id: str,
                           frame_id: Optional[int]):
        """Met à jour l'état d'une place de parking"""
        if spot_id not in self.parking_spots:
            return
        
        spot = self.parking_spots[spot_id]
        current_status = spot.status
        
        # Déterminer le nouveau statut
        new_status = self._determine_vehicle_status(
            spot, detection, camera_id
        )
        
        # Données du véhicule
        vehicle_data = {
            "id": f"vehicle_{int(time.time() * 1000)}",
            "type": detection.class_name,
            "license_plate": license_plate,
            "detection_confidence": detection.confidence,
            "camera_id": camera_id,
            "frame_id": frame_id
        }
        
        # Mettre à jour la place
        spot.update_status(new_status, vehicle_data)
        
        # Enregistrer l'événement
        if new_status != current_status:
            self._record_parking_event(
                spot_id, current_status, new_status, vehicle_data
            )
            
            # Gérer les transitions importantes
            if new_status == VehicleStatus.PARKED:
                self._handle_vehicle_parked(spot, vehicle_data)
            elif new_status == VehicleStatus.EXITED:
                self._handle_vehicle_exited(spot, vehicle_data)
    
    def _determine_vehicle_status(self,
                                 spot: ParkingSpot,
                                 detection,
                                 camera_id: str) -> VehicleStatus:
        """Détermine le statut d'un véhicule"""
        current_status = spot.status
        
        # Si la place était vide
        if current_status in [VehicleStatus.EXITED, None]:
            return VehicleStatus.ENTERING
        
        # Si le véhicule était en train d'entrer
        elif current_status == VehicleStatus.ENTERING:
            # Vérifier si le véhicule est maintenant complètement sur la place
            bbox_overlap = self._calculate_bbox_overlap(
                spot.polygon, detection.bbox_pixels
            )
            
            if bbox_overlap > 0.8:  # 80% de recouvrement
                return VehicleStatus.PARKED
            else:
                return VehicleStatus.ENTERING
        
        # Si le véhicule était stationné
        elif current_status == VehicleStatus.PARKED:
            # Vérifier si le véhicule commence à bouger
            # (implémenter un suivi de mouvement)
            return VehicleStatus.PARKED
        
        # Si le véhicule était en train de sortir
        elif current_status == VehicleStatus.LEAVING:
            # Vérifier si le véhicule a quitté la place
            bbox_overlap = self._calculate_bbox_overlap(
                spot.polygon, detection.bbox_pixels
            )
            
            if bbox_overlap < 0.2:  # 20% de recouvrement
                return VehicleStatus.EXITED
            else:
                return VehicleStatus.LEAVING
        
        return current_status
    
    def _calculate_bbox_overlap(self, polygon: List[List[float]], bbox: List[int]) -> float:
        """Calcule le recouvrement entre un polygone et un bbox"""
        # Simplification: utiliser le rectangle englobant du polygone
        if not polygon:
            return 0.0
        
        poly_x = [p[0] for p in polygon]
        poly_y = [p[1] for p in polygon]
        
        poly_bbox = [
            min(poly_x), min(poly_y),
            max(poly_x), max(poly_y)
        ]
        
        # Calculer l'intersection
        x1 = max(poly_bbox[0], bbox[0])
        y1 = max(poly_bbox[1], bbox[1])
        x2 = min(poly_bbox[2], bbox[2])
        y2 = min(poly_bbox[3], bbox[3])
        
        if x2 <= x1 or y2 <= y1:
            return 0.0
        
        intersection_area = (x2 - x1) * (y2 - y1)
        bbox_area = (bbox[2] - bbox[0]) * (bbox[3] - bbox[1])
        
        return intersection_area / bbox_area if bbox_area > 0 else 0.0
    
    def _record_parking_event(self,
                             spot_id: str,
                             old_status: VehicleStatus,
                             new_status: VehicleStatus,
                             vehicle_data: Dict[str, Any]):
        """Enregistre un événement de parking"""
        event = {
            "spot_id": spot_id,
            "old_status": old_status.value if old_status else None,
            "new_status": new_status.value,
            "vehicle_id": vehicle_data.get("id"),
            "vehicle_type": vehicle_data.get("type"),
            "license_plate": vehicle_data.get("license_plate"),
            "timestamp": time.time(),
            "event_id": f"EV{int(time.time() * 1000)}"
        }
        
        # Enregistrer dans les métriques
        self.metrics_collector.record_metric(
            "parking_event",
            1.0,
            tags={
                "spot_id": spot_id,
                "event_type": f"{old_status}_{new_status}",
                "vehicle_type": vehicle_data.get("type", "unknown")
            }
        )
        
        self.logger.info(
            f"Événement parking: {spot_id} - {old_status} -> {new_status} "
            f"({vehicle_data.get('type', 'unknown')})"
        )
    
    def _handle_vehicle_parked(self, spot: ParkingSpot, vehicle_data: Dict[str, Any]):
        """Gère l'événement de stationnement d'un véhicule"""
        self.logger.info(f"Véhicule stationné: {spot.spot_number} - {vehicle_data.get('license_plate', 'Inconnu')}")
        
        # Mettre à jour les statistiques
        self.daily_stats["total_vehicles"] += 1
        
        # Vérifier si c'est une place handicapée
        if spot.spot_type == "disabled" and vehicle_data.get("type") != "disabled_vehicle":
            self._create_incident(
                spot.id,
                IncidentType.WRONG_SPOT,
                f"Véhicule non-autorisé sur place handicapée: {vehicle_data.get('license_plate', 'Inconnu')}",
                AlertPriority.HIGH,
                vehicle_data
            )
    
    def _handle_vehicle_exited(self, spot: ParkingSpot, vehicle_data: Dict[str, Any]):
        """Gère l'événement de sortie d'un véhicule"""
        duration = spot.calculate_duration()
        self.logger.info(
            f"Véhicule sorti: {spot.spot_number} - "
            f"Durée: {duration/60:.1f}min - "
            f"Plaque: {vehicle_data.get('license_plate', 'Inconnu')}"
        )
        
        # Calculer les frais
        if duration > 900:  # Plus de 15 minutes
            fee = self.payment_manager.calculate_fee(
                duration / 60,  # Convertir en minutes
                spot.spot_type,
                peak_hours=self._is_peak_hours()
            )
            
            # Si non payé, créer un incident
            if not spot.paid and fee > 0:
                self._create_incident(
                    spot.id,
                    IncidentType.NO_PAYMENT,
                    f"Véhicule sorti sans paiement: {vehicle_data.get('license_plate', 'Inconnu')} - "
                    f"Durée: {duration/60:.1f}min - "
                    f"Frais: {fee}€",
                    AlertPriority.MEDIUM,
                    vehicle_data
                )
        
        # Réinitialiser la place
        spot.paid = False
        spot.payment_amount = 0.0
        spot.update_status(VehicleStatus.EXITED)
    
    def _is_peak_hours(self) -> bool:
        """Vérifie si on est en heures de pointe"""
        now = datetime.now()
        hour = now.hour
        
        # Heures de pointe: 8h-10h et 17h-19h
        return (8 <= hour <= 10) or (17 <= hour <= 19)
    
    def _check_for_incidents(self):
        """Vérifie les incidents potentiels"""
        current_time = time.time()
        
        # Vérifier les doubles stationnements
        if self.config.alert_on_double_parking:
            self._check_double_parking()
        
        # Vérifier les temps dépassés
        if self.config.alert_on_time_exceeded:
            self._check_time_exceeded()
        
        # Vérifier les mauvaises places
        if self.config.alert_on_wrong_spot:
            self._check_wrong_spots()
    
    def _check_double_parking(self):
        """Vérifie les doubles stationnements"""
        # Utiliser les données d'occupation
        occupancy_data = self.occupancy_tracker.get_all_occupancy()
        
        for zone_id, zone_data in occupancy_data.items():
            if zone_id in self.parking_spots:
                if zone_data.get("current_count", 0) > 1:
                    spot = self.parking_spots[zone_id]
                    
                    if not any(inc.spot_id == spot.id and not inc.resolved 
                             for inc in self.active_incidents.values()):
                        
                        self._create_incident(
                            spot.id,
                            IncidentType.DOUBLE_PARKING,
                            f"Double stationnement détecté: {spot.spot_number}",
                            AlertPriority.HIGH
                        )
    
    def _check_time_exceeded(self):
        """Vérifie les temps de stationnement dépassés"""
        max_duration = 24 * 3600  # 24 heures maximum
        
        for spot in self.parking_spots.values():
            if spot.status == VehicleStatus.PARKED and spot.entry_time:
                duration = time.time() - spot.entry_time
                
                if duration > max_duration:
                    if not any(inc.spot_id == spot.id and inc.incident_type == IncidentType.TIME_EXCEEDED
                             and not inc.resolved for inc in self.active_incidents.values()):
                        
                        self._create_incident(
                            spot.id,
                            IncidentType.TIME_EXCEEDED,
                            f"Temps de stationnement dépassé: {spot.spot_number} - "
                            f"Durée: {duration/3600:.1f}h",
                            AlertPriority.MEDIUM
                        )
    
    def _check_wrong_spots(self):
        """Vérifie les véhicules sur de mauvaises places"""
        # Vérifier les places électriques
        electric_spots = [s for s in self.parking_spots.values() 
                         if s.spot_type == "electric" and s.is_occupied()]
        
        for spot in electric_spots:
            # Vérifier si c'est un véhicule électrique
            # (simplifié - dans la réalité, vérifier via la plaque ou la détection)
            if spot.vehicle_type and "electric" not in spot.vehicle_type.lower():
                self._create_incident(
                    spot.id,
                    IncidentType.WRONG_SPOT,
                    f"Véhicule non-électrique sur place électrique: {spot.spot_number}",
                    AlertPriority.MEDIUM
                )
    
    def _create_incident(self,
                        spot_id: str,
                        incident_type: IncidentType,
                        description: str,
                        priority: AlertPriority,
                        vehicle_data: Optional[Dict[str, Any]] = None):
        """Crée un nouvel incident"""
        incident_id = f"INC{int(time.time() * 1000)}"
        
        incident = ParkingIncident(
            id=incident_id,
            incident_type=incident_type,
            spot_id=spot_id,
            zone_id=self.parking_spots.get(spot_id, ParkingSpot(id="")).zone_id if spot_id in self.parking_spots else None,
            vehicle_id=vehicle_data.get("id") if vehicle_data else None,
            license_plate=vehicle_data.get("license_plate") if vehicle_data else None,
            description=description,
            priority=priority,
            timestamp=time.time()
        )
        
        self.active_incidents[incident_id] = incident
        self.daily_stats["incidents_count"] += 1
        
        # Envoyer une alerte
        if self.alert_callback:
            alert_data = {
                "type": "parking_incident",
                "level": priority.value,
                "message": description,
                "data": incident.to_dict(),
                "timestamp": time.time()
            }
            
            self.alert_callback(alert_data)
        
        self.logger.warning(f"Incident créé: {incident_type.value} - {description}")
        
        # Sauvegarder une image de l'incident
        self._save_incident_evidence(incident_id)
    
    def _save_incident_evidence(self, incident_id: str):
        """Sauvegarde des preuves pour un incident"""
        try:
            if incident_id in self.active_incidents:
                incident = self.active_incidents[incident_id]
                
                # Créer un dossier pour l'incident
                evidence_dir = Path(f"./storage/incidents/{incident_id}")
                ensure_dir(evidence_dir)
                
                # Sauvegarder les données de l'incident
                safe_write(evidence_dir / "incident.json", incident.to_dict())
                
                # Marquer pour ajouter des images plus tard
                incident.evidence_images.append(str(evidence_dir / "evidence.jpg"))
                
        except Exception as e:
            self.logger.error(f"Erreur sauvegarde preuves incident: {e}")
    
    def _handle_detection_alert(self, alert_data: Dict[str, Any]):
        """Gère les alertes du système de détection"""
        # Transmettre l'alerte si nécessaire
        if self.alert_callback:
            self.alert_callback({
                **alert_data,
                "source": "detection_system"
            })
    
    def _handle_occupancy_alert(self, alert_data: Dict[str, Any]):
        """Gère les alertes du système d'occupation"""
        # Transmettre l'alerte si nécessaire
        if self.alert_callback:
            self.alert_callback({
                **alert_data,
                "source": "occupancy_tracker"
            })
    
    def _process_queue_items(self):
        """Traite les éléments de la file d'attente"""
        # Pour l'instant, file d'attente vide
        # À étendre pour traiter les commandes asynchrones
        pass
    
    def _update_statistics(self):
        """Met à jour les statistiques"""
        # Mettre à jour les zones
        for zone in self.parking_zones.values():
            zone.update_statistics()
        
        # Calculer l'occupation totale
        total_occupied = sum(zone.occupied for zone in self.parking_zones.values())
        self.daily_stats["current_occupancy"] = total_occupied
        
        # Mettre à jour les revenus
        revenue_stats = self.payment_manager.get_revenue_statistics(24)
        self.daily_stats["total_revenue"] = revenue_stats.get("total_revenue", 0.0)
    
    def _check_system_health(self):
        """Vérifie la santé du système"""
        # Vérifier les composants
        components_healthy = True
        
        if self.detection_engine:
            detector_status = self.detection_engine.get_detector_status()
            if detector_status.get("status") == "error":
                components_healthy = False
                self.logger.error("Moteur de détection en erreur")
        
        if self.occupancy_tracker:
            tracker_metrics = self.occupancy_tracker.get_metrics()
            if tracker_metrics.get("tracking", {}).get("current_objects", 0) > 1000:
                self.logger.warning("Trop d'objets suivis, risque de performance")
        
        # Enregistrer les métriques de santé
        self.metrics_collector.record_metric(
            "system_health",
            1.0 if components_healthy else 0.0,
            tags={"check_time": time.time()}
        )
    
    def _cleanup_old_incidents(self):
        """Nettoie les anciens incidents"""
        cutoff_time = time.time() - (7 * 24 * 3600)  # 7 jours
        
        to_remove = []
        for incident_id, incident in self.active_incidents.items():
            if incident.resolved and incident.timestamp < cutoff_time:
                to_remove.append(incident_id)
        
        for incident_id in to_remove:
            del self.active_incidents[incident_id]
    
    def _update_daily_stats(self):
        """Met à jour les statistiques quotidiennes"""
        today = datetime.now().date().isoformat()
        
        if self.daily_stats["date"] != today:
            # Nouveau jour, réinitialiser les statistiques
            self.daily_stats = {
                "date": today,
                "total_vehicles": 0,
                "current_occupancy": 0,
                "total_revenue": 0.0,
                "incidents_count": 0,
                "avg_duration": 0.0
            }
            
            self.logger.info(f"Nouvelles statistiques quotidiennes: {today}")
    
    # -------------------------------------------------------------------
    # API publique
    # -------------------------------------------------------------------
    
    def get_parking_status(self) -> Dict[str, Any]:
        """Retourne le statut complet du parking"""
        zones_status = {}
        for zone_id, zone in self.parking_zones.items():
            zones_status[zone_id] = zone.to_dict()
        
        return {
            "parking_id": self.config.parking_id,
            "parking_name": self.config.parking_name,
            "timestamp": time.time(),
            "total_capacity": self.config.total_capacity,
            "current_occupancy": self.daily_stats["current_occupancy"],
            "occupancy_rate": self.daily_stats["current_occupancy"] / self.config.total_capacity 
                              if self.config.total_capacity > 0 else 0.0,
            "zones": zones_status,
            "daily_stats": self.daily_stats,
            "active_incidents": len(self.active_incidents),
            "system_health": "healthy"  # Simplifié
        }
    
    def get_zone_status(self, zone_id: str) -> Optional[Dict[str, Any]]:
        """Retourne le statut d'une zone spécifique"""
        if zone_id not in self.parking_zones:
            return None
        
        zone = self.parking_zones[zone_id]
        spots_status = {}
        
        for spot_id, spot in zone.spots.items():
            spots_status[spot_id] = spot.to_dict()
        
        return {
            **zone.to_dict(),
            "spots": spots_status
        }
    
    def get_spot_status(self, spot_id: str) -> Optional[Dict[str, Any]]:
        """Retourne le statut d'une place spécifique"""
        if spot_id not in self.parking_spots:
            return None
        
        spot = self.parking_spots[spot_id]
        return spot.to_dict()
    
    def get_available_spots(self, zone_id: Optional[str] = None, 
                          spot_type: Optional[str] = None) -> List[Dict[str, Any]]:
        """Retourne la liste des places disponibles"""
        available_spots = []
        
        for spot in self.parking_spots.values():
            if not spot.is_occupied():
                # Filtrer par zone
                if zone_id and spot.zone_id != zone_id:
                    continue
                
                # Filtrer par type
                if spot_type and spot.spot_type != spot_type:
                    continue
                
                available_spots.append(spot.to_dict())
        
        return available_spots
    
    def get_incidents(self, resolved: Optional[bool] = None) -> List[Dict[str, Any]]:
        """Retourne la liste des incidents"""
        incidents = []
        
        for incident in self.active_incidents.values():
            if resolved is None or incident.resolved == resolved:
                incidents.append(incident.to_dict())
        
        # Trier par timestamp (plus récent d'abord)
        incidents.sort(key=lambda x: x.get("timestamp", 0), reverse=True)
        
        return incidents
    
    def resolve_incident(self, incident_id: str, resolved_by: str) -> bool:
        """Marque un incident comme résolu"""
        if incident_id not in self.active_incidents:
            return False
        
        incident = self.active_incidents[incident_id]
        incident.resolved = True
        incident.resolved_by = resolved_by
        incident.resolved_at = time.time()
        
        self.logger.info(f"Incident résolu: {incident_id} par {resolved_by}")
        return True
    
    def record_payment(self, spot_id: str, amount: float, 
                      payment_method: str = "cash") -> bool:
        """Enregistre un paiement pour une place"""
        if spot_id not in self.parking_spots:
            return False
        
        spot = self.parking_spots[spot_id]
        
        # Enregistrer le paiement
        success = self.payment_manager.record_payment(
            spot_id, amount, payment_method
        )
        
        if success:
            spot.paid = True
            spot.payment_amount = amount
            
            # Marquer les incidents de non-paiement comme résolus
            for incident in self.active_incidents.values():
                if (incident.spot_id == spot_id and 
                    incident.incident_type == IncidentType.NO_PAYMENT and
                    not incident.resolved):
                    
                    incident.resolved = True
                    incident.resolved_by = "payment_system"
                    incident.resolved_at = time.time()
            
            self.logger.info(f"Paiement enregistré pour {spot_id}: {amount}€")
        
        return success
    
    def get_revenue_report(self, period_hours: int = 24) -> Dict[str, Any]:
        """Génère un rapport de revenus"""
        return self.payment_manager.get_revenue_statistics(period_hours)
    
    def get_occupancy_history(self, 
                             zone_id: str,
                             start_time: Optional[float] = None,
                             end_time: Optional[float] = None) -> Optional[Dict[str, Any]]:
        """Récupère l'historique d'occupation d'une zone"""
        return self.occupancy_tracker.get_occupancy_statistics(
            zone_id, start_time, end_time
        )
    
    def predict_occupancy(self, zone_id: str, horizon_minutes: int = 60) -> Dict[str, Any]:
        """Prédit l'occupation future"""
        return self.occupancy_tracker.predict_occupancy(zone_id, horizon_minutes)
    
    def draw_parking_visualization(self, 
                                  image: np.ndarray,
                                  show_occupancy: bool = True,
                                  show_incidents: bool = True,
                                  show_stats: bool = True) -> np.ndarray:
        """
        Dessine la visualisation du parking
        
        Args:
            image: Image originale
            show_occupancy: Afficher l'occupation
            show_incidents: Afficher les incidents
            show_stats: Afficher les statistiques
            
        Returns:
            Image visualisée
        """
        result_image = image.copy()
        
        # Ajouter la visualisation d'occupation
        if show_occupancy and self.occupancy_tracker:
            result_image = self.occupancy_tracker.draw_occupancy_visualization(
                result_image,
                show_zones=True,
                show_objects=True,
                show_stats=False  # On ajoutera nos propres stats
            )
        
        # Ajouter les incidents
        if show_incidents:
            for incident in self.active_incidents.values():
                if not incident.resolved and incident.spot_id:
                    spot = self.parking_spots.get(incident.spot_id)
                    if spot and spot.polygon:
                        # Dessiner le polygone en rouge pour les incidents
                        pts = np.array(spot.polygon, np.int32)
                        pts = pts.reshape((-1, 1, 2))
                        
                        cv2.polylines(
                            result_image,
                            [pts],
                            True,
                            (0, 0, 255),  # Rouge
                            3
                        )
                        
                        # Ajouter une icône d'avertissement
                        if len(spot.polygon) > 0:
                            center_x = int(sum(p[0] for p in spot.polygon) / len(spot.polygon))
                            center_y = int(sum(p[1] for p in spot.polygon) / len(spot.polygon))
                            
                            cv2.putText(
                                result_image,
                                "⚠",
                                (center_x - 10, center_y + 10),
                                cv2.FONT_HERSHEY_SIMPLEX,
                                1.0,
                                (0, 0, 255),
                                3
                            )
        
        # Ajouter les statistiques
        if show_stats:
            stats = self.get_parking_status()
            
            stats_text = [
                f"Parking: {stats['parking_name']}",
                f"Occupation: {stats['current_occupancy']}/{stats['total_capacity']} "
                f"({stats['occupancy_rate']:.0%})",
                f"Véhicules aujourd'hui: {self.daily_stats['total_vehicles']}",
                f"Revenus: {self.daily_stats['total_revenue']:.2f}€",
                f"Incidents actifs: {len(self.active_incidents)}"
            ]
            
            y_offset = 30
            for text in stats_text:
                cv2.putText(
                    result_image,
                    text,
                    (10, y_offset),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (0, 0, 0),
                    3
                )
                cv2.putText(
                    result_image,
                    text,
                    (10, y_offset),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (255, 255, 255),
                    1
                )
                y_offset += 30
        
        return result_image
    
    def export_report(self, 
                     output_file: str,
                     format: str = "json",
                     include_details: bool = True) -> bool:
        """
        Exporte un rapport complet du parking
        
        Args:
            output_file: Fichier de sortie
            format: Format d'export
            include_details: Inclure les détails
            
        Returns:
            True si succès
        """
        try:
            # Collecter les données
            report_data = {
                "parking_id": self.config.parking_id,
                "parking_name": self.config.parking_name,
                "generated_at": time.time(),
                "status": self.get_parking_status(),
                "daily_statistics": self.daily_stats,
                "revenue_report": self.get_revenue_report(24),
                "active_incidents": len(self.active_incidents)
            }
            
            if include_details:
                report_data["zones_details"] = {
                    zone_id: self.get_zone_status(zone_id)
                    for zone_id in self.parking_zones.keys()
                }
                report_data["incidents_list"] = self.get_incidents(resolved=False)
            
            # Exporter
            output_path = Path(output_file)
            ensure_dir(output_path.parent)
            
            if format == "json":
                safe_write(output_path, report_data)
            else:
                # Pour d'autres formats, ajouter la conversion ici
                raise ValueError(f"Format non supporté: {format}")
            
            self.logger.info(f"Rapport exporté: {output_path}")
            return True
            
        except Exception as e:
            self.logger.error(f"Erreur export rapport: {e}")
            return False

# -------------------------------------------------------------------
# Fabrique simplifiée
# -------------------------------------------------------------------

def create_parking_supervisor(config_dict: Dict[str, Any],
                            alert_callback: Optional[Callable] = None) -> ParkingSupervisor:
    """
    Crée un superviseur de parking à partir d'un dictionnaire de configuration
    
    Args:
        config_dict: Configuration au format dictionnaire
        alert_callback: Callback pour les alertes
        
    Returns:
        Instance de ParkingSupervisor
    """
    # Convertir les strings en Enums
    if 'parking_type' in config_dict and isinstance(config_dict['parking_type'], str):
        config_dict['parking_type'] = ParkingType(config_dict['parking_type'])
    
    # Convertir les sous-configurations
    if 'detection_config' in config_dict:
        detection_data = config_dict['detection_config']
        if 'model_type' in detection_data and isinstance(detection_data['model_type'], str):
            detection_data['model_type'] = DetectionModelType(detection_data['model_type'])
        config_dict['detection_config'] = DetectionConfig(**detection_data)
    
    if 'occupancy_config' in config_dict:
        occupancy_data = config_dict['occupancy_config']
        config_dict['occupancy_config'] = OccupancyConfig(**occupancy_data)
    
    if 'safety_config' in config_dict:
        safety_data = config_dict['safety_config']
        config_dict['safety_config'] = SafetyConfig(**safety_data)
    
    config = ParkingConfig(**config_dict)
    return ParkingSupervisor(config, alert_callback)

# -------------------------------------------------------------------
# Configuration de parking par défaut
# -------------------------------------------------------------------

def create_default_parking_config() -> ParkingConfig:
    """Crée une configuration de parking par défaut"""
    # Zones de parking
    zones = []
    
    # Zone A (rez-de-chaussée)
    zone_a_spots = []
    for i in range(1, 21):
        # Coordonnées simulées (à adapter à la réalité)
        x1 = 100 + ((i - 1) % 10) * 80
        y1 = 100 + ((i - 1) // 10) * 150
        x2 = x1 + 60
        y2 = y1 + 120
        
        spot_type = "regular"
        if i == 1:
            spot_type = "disabled"
        elif i == 2:
            spot_type = "electric"
        elif i == 3:
            spot_type = "family"
        
        zone_a_spots.append({
            "id": f"spot_a_{i:02d}",
            "spot_number": f"A{i:02d}",
            "spot_type": spot_type,
            "polygon": [[x1, y1], [x2, y1], [x2, y2], [x1, y2]],
            "center": ((x1 + x2) / 2, (y1 + y2) / 2)
        })
    
    zones.append({
        "id": "zone_a",
        "name": "Zone A - Rez-de-chaussée",
        "level": 1,
        "zone_type": "general",
        "hourly_rate": 2.5,
        "spots": zone_a_spots
    })
    
    # Zone B (rez-de-chaussée)
    zone_b_spots = []
    for i in range(1, 16):
        x1 = 100 + ((i - 1) % 10) * 80
        y1 = 400 + ((i - 1) // 10) * 150
        x2 = x1 + 60
        y2 = y1 + 120
        
        zone_b_spots.append({
            "id": f"spot_b_{i:02d}",
            "spot_number": f"B{i:02d}",
            "spot_type": "regular",
            "polygon": [[x1, y1], [x2, y1], [x2, y2], [x1, y2]],
            "center": ((x1 + x2) / 2, (y1 + y2) / 2)
        })
    
    zones.append({
        "id": "zone_b",
        "name": "Zone B - Rez-de-chaussée",
        "level": 1,
        "zone_type": "general",
        "hourly_rate": 2.5,
        "spots": zone_b_spots
    })
    
    # Entrées/sorties
    entrances = [
        {
            "id": "entrance_1",
            "name": "Entrée principale",
            "location": [50, 300, 90, 350],
            "cameras": ["cam_entrance_1", "cam_entrance_2"]
        }
    ]
    
    exits = [
        {
            "id": "exit_1",
            "name": "Sortie principale",
            "location": [800, 300, 840, 350],
            "cameras": ["cam_exit_1"]
        }
    ]
    
    return ParkingConfig(
        parking_id="parking_001",
        parking_name="Parking Centre-Ville",
        parking_type=ParkingType.SURFACE,
        address="123 Rue du Commerce, 75000 Paris",
        total_capacity=35,
        levels=1,
        zones=zones,
        entrances=entrances,
        exits=exits,
        base_hourly_rate=2.5,
        daily_max=20.0
    )

# -------------------------------------------------------------------
# Test et démonstration
# -------------------------------------------------------------------

def test_parking_supervisor():
    """Test du superviseur de parking"""
    print("🧪 TEST DU SUPERVISEUR DE PARKING")
    print("=" * 60)
    
    try:
        # Créer une configuration par défaut
        config = create_default_parking_config()
        
        # Créer le superviseur
        supervisor = ParkingSupervisor(config)
        supervisor.start()
        
        print(f"Parking: {config.parking_name}")
        print(f"Capacité: {config.total_capacity} places")
        print(f"Zones: {len(config.zones)}")
        
        # Créer une image de test
        test_image = np.zeros((600, 900, 3), dtype=np.uint8)
        
        # Dessiner les places
        for zone in config.zones:
            for spot_data in zone["spots"]:
                polygon = spot_data["polygon"]
                if len(polygon) >= 4:
                    pts = np.array(polygon, np.int32)
                    pts = pts.reshape((-1, 1, 2))
                    
                    # Couleur selon le type
                    colors = {
                        "regular": (200, 200, 200),
                        "disabled": (0, 100, 255),   # Bleu
                        "electric": (0, 255, 0),     # Vert
                        "family": (255, 200, 0),     # Orange
                        "reserved": (255, 0, 0)      # Rouge
                    }
                    
                    color = colors.get(spot_data["spot_type"], (200, 200, 200))
                    cv2.polylines(test_image, [pts], True, color, 1)
                    
                    # Numéro de place
                    center_x = int((polygon[0][0] + polygon[2][0]) / 2)
                    center_y = int((polygon[0][1] + polygon[2][1]) / 2)
                    
                    cv2.putText(
                        test_image,
                        spot_data["spot_number"],
                        (center_x - 15, center_y),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.4,
                        color,
                        1
                    )
        
        print("\n⏳ Simulation de scénario...")
        
        # Scénario 1: Véhicule entre
        print("  🚗 Scénario 1: Véhicule entre sur la place A01")
        
        # Simuler une détection
        detections = [
            {
                "bbox": [110, 110, 170, 230],  # Place A01
                "class": "car",
                "confidence": 0.9
            }
        ]
        
        result = supervisor.process_frame(
            test_image, 
            camera_id="cam_entrance_1",
            frame_id=1
        )
        
        if result["success"]:
            print(f"    ✅ Traitement réussi: {result['vehicles_detected']} véhicules détectés")
        
        # Attendre un peu
        time.sleep(2)
        
        # Vérifier l'état du parking
        print("\n📊 État du parking:")
        status = supervisor.get_parking_status()
        print(f"    Occupation: {status['current_occupancy']}/{status['total_capacity']}")
        print(f"    Taux: {status['occupancy_rate']:.0%}")
        
        # Places disponibles
        available = supervisor.get_available_spots()
        print(f"    Places disponibles: {len(available)}")
        
        # Statistiques zone A
        zone_status = supervisor.get_zone_status("zone_a")
        if zone_status:
            print(f"    Zone A: {zone_status['occupied']}/{zone_status['capacity']} "
                  f"({zone_status['occupancy_rate']:.0%})")
        
        # Scénario 2: Double stationnement
        print("\n  🚗🚗 Scénario 2: Double stationnement simulé")
        
        # Ajouter un second véhicule sur la même place
        detections.append({
            "bbox": [120, 120, 160, 220],
            "class": "car",
            "confidence": 0.8
        })
        
        result = supervisor.process_frame(
            test_image,
            camera_id="cam_zone_a",
            frame_id=2
        )
        
        # Vérifier les incidents
        incidents = supervisor.get_incidents(resolved=False)
        if incidents:
            print(f"    ⚠️  Incidents détectés: {len(incidents)}")
            for incident in incidents[:2]:  # Afficher les 2 premiers
                print(f"      - {incident['incident_type']}: {incident['description']}")
        
        # Visualisation
        print("\n🎨 Génération de visualisation...")
        viz_image = supervisor.draw_parking_visualization(
            test_image,
            show_occupancy=True,
            show_incidents=True,
            show_stats=True
        )
        
        output_path = "test_parking_supervisor.jpg"
        cv2.imwrite(output_path, viz_image)
        print(f"    Image sauvegardée: {output_path}")
        
        # Rapport
        print("\n📋 Génération de rapport...")
        success = supervisor.export_report(
            "test_parking_report.json",
            format="json",
            include_details=True
        )
        
        if success:
            print("    Rapport exporté avec succès")
        
        # Statistiques
        revenue_report = supervisor.get_revenue_report(24)
        print(f"\n💰 Revenus (24h): {revenue_report.get('total_revenue', 0):.2f}€")
        
        # Arrêter le superviseur
        supervisor.stop()
        
        print("\n✅ Test terminé avec succès")
        
    except Exception as e:
        print(f"❌ Erreur lors du test: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_parking_supervisor()