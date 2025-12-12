"""
config.py - Configuration centralisée du système de supervision vidéo
===============================================================
Unifie:
- cameras.json (configuration des caméras)
- config.yaml (paramètres généraux)
- detector_config.json (paramètres de détection)
"""

import os
import sys
import json
import yaml
from pathlib import Path
from typing import Dict, List, Any, Optional, Union
from dataclasses import dataclass, field, asdict
from enum import Enum
import logging

# -------------------------------------------------------------------
# Définitions des types
# -------------------------------------------------------------------

class CameraType(str, Enum):
    """Types de caméra supportés"""
    RTSP = "rtsp"
    HTTP = "http"
    FILE = "file"
    USB = "usb"
    ONVIF = "onvif"

class AlertLevel(str, Enum):
    """Niveaux d'alerte"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

class DetectionModel(str, Enum):
    """Modèles de détection disponibles"""
    YOLOv8 = "yolov8"
    YOLOv5 = "yolov5"
    MOG2 = "mog2"  # Background subtraction
    CUSTOM = "custom"

# -------------------------------------------------------------------
# Classes de configuration
# -------------------------------------------------------------------

@dataclass
class CameraConfig:
    """Configuration d'une caméra individuelle"""
    id: str
    name: str
    type: CameraType
    url: str
    location: str = ""
    enabled: bool = True
    priority: int = 99
    fps: float = 2.0
    width: int = 1920
    height: int = 1080
    username: Optional[str] = None
    password: Optional[str] = None
    zones: List[Dict[str, Any]] = field(default_factory=list)  # Zones d'intérêt
    roi: Optional[List[List[int]]] = None  # Region of Interest [[x1,y1,x2,y2], ...]
    tags: List[str] = field(default_factory=list)  # Tags pour classification
    
    def to_dict(self) -> Dict[str, Any]:
        """Convertit en dictionnaire"""
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'CameraConfig':
        """Crée une instance à partir d'un dictionnaire"""
        # Filter out unknown fields to prevent errors
        known_fields = set([f.name for f in cls.__dataclass_fields__.values()])
        filtered_data = {k: v for k, v in data.items() if k in known_fields}
        return cls(**filtered_data)

@dataclass
class DetectionConfig:
    """Configuration de la détection"""
    model_type: DetectionModel = DetectionModel.MOG2  # Changed from YOLOv8 to MOG2 for testing
    model_path: str = ""  # Not needed for MOG2
    confidence_threshold: float = 0.25
    iou_threshold: float = 0.45
    frame_skip: int = 2  # Traiter 1 frame sur N
    min_contour_area: int = 700
    resize_width: int = 640
    resize_height: int = 360
    use_gpu: bool = False
    gpu_id: int = 0
    
    # Classes à détecter (COCO classes: 0=person, 1=bicycle, 2=car, ...)
    target_classes: List[int] = field(default_factory=lambda: [0])  # Par défaut: personnes
    
    # Tracking
    enable_tracking: bool = False  # Add missing enable_tracking attribute
    
    # Vérification de sécurité
    safety_check_enabled: bool = True
    safety_vest_class: int = -1  # À définir si modèle custom
    safety_vest_color_hsv: List[tuple] = field(default_factory=lambda: [
        ((20, 100, 100), (30, 255, 255)),  # Orange
        ((0, 100, 100), (10, 255, 255))    # Rouge
    ])
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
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
        if self.model_type != DetectionModel.MOG2:
            # Vérifier l'existence du modèle pour les autres types
            model_path = Path(self.model_path)
            if not model_path.exists():
                errors.append(f"Modèle non trouvé: {self.model_path}")
        
        return errors

@dataclass
class ParkingConfig:
    """Configuration spécifique au parking"""
    # Général
    parking_id: str = "parking_001"
    parking_name: str = "Parking Centre-Ville"
    parking_type: str = "surface"
    address: str = ""
    total_capacity: int = 100
    levels: int = 1
    
    # Détection
    detection_config: Dict[str, Any] = field(default_factory=lambda: {
        "model_type": "mog2",
        "model_path": "",
        "target_classes": [2, 5, 7],  # voitures, bus, camions
        "confidence_threshold": 0.3,
        "resize_width": 1280,
        "resize_height": 720,
        "enable_tracking": True
    })    
    # Suivi d'occupation
    occupancy_config: Dict[str, Any] = field(default_factory=lambda: {
        "tracking_method": "centroid",
        "enable_motion_detection": True,
        "alert_on_full": True,
        "alert_threshold": 0.9
    })
    
    # Sécurité
    safety_config: Dict[str, Any] = field(default_factory=lambda: {
        "vest_enabled": True,
        "helmet_enabled": True,
        "vest_required": True,
        "helmet_required": True
    })
    
    # Zones et places
    zones: List[Dict[str, Any]] = field(default_factory=list)
    
    # Entrées/sorties
    entrances: List[Dict[str, Any]] = field(default_factory=list)
    exits: List[Dict[str, Any]] = field(default_factory=list)
    
    # Tarification
    pricing_strategy: str = "hourly"  # hourly, daily, fixed
    base_hourly_rate: float = 2.5
    daily_max: float = 20.0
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
    
    # Legacy attributes for backward compatibility
    max_capacity: int = 100
    alert_threshold: float = 0.8  # 80% d'occupation
    tracking_enabled: bool = True
    max_track_age: int = 30  # secondes
    min_track_hits: int = 3
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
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
        
        if self.base_hourly_rate <= 0:
            errors.append("base_hourly_rate doit être positif")
        
        if self.daily_max <= 0:
            errors.append("daily_max doit être positif")
        
        if not 0 <= self.alert_threshold <= 1:
            errors.append("alert_threshold doit être entre 0 et 1")
        
        if self.max_track_age <= 0:
            errors.append("max_track_age doit être positif")
        
        if self.min_track_hits <= 0:
            errors.append("min_track_hits doit être positif")
        
        return errors

@dataclass
class VideoProcessingConfig:
    """Configuration du traitement vidéo"""
    codec: str = "mp4v"
    output_fps: float = 20.0
    buffer_size: int = 512
    max_retries: int = 3
    reconnect_delay: int = 5
    timeout: int = 30
    quality: int = 85  # Qualité JPEG
    recording_enabled: bool = True
    recording_duration: int = 600  # secondes
    snapshot_on_alert: bool = True
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

@dataclass
class AlertConfig:
    """Configuration des alertes"""
    email_enabled: bool = False
    smtp_server: str = "smtp.gmail.com"
    smtp_port: int = 587
    sender_email: str = ""
    sender_password: str = ""
    recipients: List[str] = field(default_factory=list)
    
    webhook_enabled: bool = False
    webhook_url: str = ""
    
    log_enabled: bool = True
    log_file: str = "./logs/alerts.log"
    
    cooldown_period: int = 30  # secondes entre alertes similaires
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

@dataclass
class AIConfig:
    """Configuration IA avancée (Gemini, etc.)"""
    gemini_enabled: bool = False
    gemini_api_key: str = ""
    gemini_model: str = "gemini-pro-vision"
    gemini_temperature: float = 0.4
    gemini_max_tokens: int = 4096
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

@dataclass
class SystemConfig:
    """Configuration système"""
    environment: str = "development"  # development, staging, production
    log_level: str = "INFO"
    log_file: str = "./logs/system.log"
    max_log_size_mb: int = 100
    log_backup_count: int = 5
    
    storage_path: str = "./storage"
    database_path: str = "./storage/database/supervision.db"
    backup_interval: int = 3600  # secondes
    
    api_enabled: bool = True
    api_host: str = "0.0.0.0"
    api_port: int = 5000
    cors_origins: List[str] = field(default_factory=lambda: [
        "http://localhost:3000",
        "http://localhost:5000"
    ])
    
    max_workers: int = 4
    thread_pool_size: int = 8
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

# -------------------------------------------------------------------
# Configuration principale
# -------------------------------------------------------------------

class ConfigManager:
    """
    Gestionnaire de configuration centralisé
    Supporte YAML, JSON, variables d'environnement
    """
    
    def __init__(self, config_dir: str = "./config"):
        self.config_dir = Path(config_dir)
        self.config_dir.mkdir(parents=True, exist_ok=True)
        
        # Chemins des fichiers de config
        self.main_config_file = self.config_dir / "config.yaml"
        self.cameras_config_file = self.config_dir / "cameras.json"
        self.backup_config_file = self.config_dir / "config.backup.yaml"
        
        # Configuration par défaut
        self.system = SystemConfig()
        self.detection = DetectionConfig()
        self.parking = ParkingConfig()
        self.video = VideoProcessingConfig()
        self.alerts = AlertConfig()
        self.ai = AIConfig()
        self.cameras: Dict[str, CameraConfig] = {}
        
        # Configuration du logging
        self.setup_logging()
        
        # Chargement initial
        self.load()
    
    def setup_logging(self):
        """Configure le système de logging"""
        log_dir = Path(self.system.log_file).parent
        log_dir.mkdir(parents=True, exist_ok=True)
        
        logging.basicConfig(
            level=getattr(logging, self.system.log_level),
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(self.system.log_file),
                logging.StreamHandler(sys.stdout)
            ]
        )
        self.logger = logging.getLogger("config")
    
    def load(self):
        """Charge la configuration depuis les fichiers"""
        try:
            # 1. Charger la config principale (YAML)
            if self.main_config_file.exists():
                with open(self.main_config_file, 'r', encoding='utf-8') as f:
                    yaml_config = yaml.safe_load(f) or {}
                self._load_from_dict(yaml_config)
            
            # 2. Charger les caméras (JSON)
            if self.cameras_config_file.exists():
                with open(self.cameras_config_file, 'r', encoding='utf-8') as f:
                    cameras_data = json.load(f)
                self._load_cameras(cameras_data)
            
            # 3. Surcharger avec les variables d'environnement
            self._load_from_env()
            
            self.logger.info("Configuration chargée avec succès")
            
        except Exception as e:
            self.logger.error(f"Erreur lors du chargement de la configuration: {e}")
            self.create_default_config()
    
    def _load_from_dict(self, config_dict: Dict[str, Any]):
        """Charge la configuration depuis un dictionnaire"""
        # Système
        if 'system' in config_dict:
            system_data = config_dict['system']
            self.system = SystemConfig(**system_data)
        
        # Détection
        if 'detection' in config_dict:
            detection_data = config_dict['detection']
            # Convertir model_type de string à enum si nécessaire
            if 'model_type' in detection_data and isinstance(detection_data['model_type'], str):
                try:
                    detection_data['model_type'] = DetectionModel(detection_data['model_type'])
                except ValueError:
                    # Si la conversion échoue, utiliser la valeur par défaut
                    detection_data['model_type'] = DetectionModel.MOG2  # Use MOG2 for testing
            self.detection = DetectionConfig(**detection_data)
        
        # Parking
        if 'parking' in config_dict:
            parking_data = config_dict['parking']
            self.parking = ParkingConfig(**parking_data)
        
        # Vidéo
        if 'video' in config_dict:
            video_data = config_dict['video']
            self.video = VideoProcessingConfig(**video_data)
        
        # Alertes
        if 'alerts' in config_dict:
            alerts_data = config_dict['alerts']
            self.alerts = AlertConfig(**alerts_data)
        
        # IA
        if 'ai' in config_dict:
            ai_data = config_dict['ai']
            self.ai = AIConfig(**ai_data)

    def _load_cameras(self, cameras_data: Dict[str, Any]):
        """Charge la configuration des caméras"""
        self.cameras.clear()
        if 'cameras' in cameras_data:
            for cam_data in cameras_data['cameras']:
                try:
                    cam = CameraConfig.from_dict(cam_data)
                    self.cameras[cam.id] = cam
                except Exception as e:
                    self.logger.warning(f"Erreur lors du chargement de la caméra {cam_data.get('id', 'unknown')}: {e}")
    
    def _load_from_env(self):
        """Surcharge la configuration avec les variables d'environnement"""
        # Variables système
        if os.getenv('ENVIRONMENT'):
            self.system.environment = os.getenv('ENVIRONMENT')
        if os.getenv('LOG_LEVEL'):
            self.system.log_level = os.getenv('LOG_LEVEL')
        
        # Variables API
        if os.getenv('API_HOST'):
            self.system.api_host = os.getenv('API_HOST')
        if os.getenv('API_PORT'):
            self.system.api_port = int(os.getenv('API_PORT'))
        
        # Variables de détection
        if os.getenv('USE_GPU'):
            self.detection.use_gpu = os.getenv('USE_GPU').lower() == 'true'
        if os.getenv('CONFIDENCE_THRESHOLD'):
            self.detection.confidence_threshold = float(os.getenv('CONFIDENCE_THRESHOLD'))
        
        # Variables IA
        if os.getenv('GEMINI_API_KEY'):
            self.ai.gemini_api_key = os.getenv('GEMINI_API_KEY')
            self.ai.gemini_enabled = True
    
    def save(self):
        """Sauvegarde la configuration dans les fichiers"""
        try:
            # Sauvegarder d'abord une copie
            if self.main_config_file.exists():
                self.main_config_file.rename(self.backup_config_file)
            
            # Préparer la config principale
            config_dict = {
                'version': '2.0.0',
                'system': self.system.to_dict(),
                'detection': self.detection.to_dict(),
                'parking': self.parking.to_dict(),
                'video': self.video.to_dict(),
                'alerts': self.alerts.to_dict(),
                'ai': self.ai.to_dict()
            }
            
            # Sauvegarder YAML
            with open(self.main_config_file, 'w', encoding='utf-8') as f:
                yaml.dump(config_dict, f, default_flow_style=False, allow_unicode=True, sort_keys=False)
            
            # Sauvegarder les caméras
            cameras_dict = {
                'cameras': [cam.to_dict() for cam in self.cameras.values()]
            }
            with open(self.cameras_config_file, 'w', encoding='utf-8') as f:
                json.dump(cameras_dict, f, indent=2, ensure_ascii=False)
            
            self.logger.info("Configuration sauvegardée avec succès")
            return True
            
        except Exception as e:
            self.logger.error(f"Erreur lors de la sauvegarde: {e}")
            # Restaurer la backup si possible
            if self.backup_config_file.exists():
                self.backup_config_file.rename(self.main_config_file)
            return False
    
    def create_default_config(self):
        """Crée une configuration par défaut"""
        self.logger.info("Création de la configuration par défaut")
        
        # Caméra exemple
        example_camera = CameraConfig(
            id="parking-entrance",
            name="Entrée Parking",
            type=CameraType.RTSP,
            url="rtsp://admin:password@192.168.1.100:554/stream1",
            location="Entrée principale",
            enabled=True,
            priority=1
        )
        self.cameras[example_camera.id] = example_camera
        
        # Zone de parking exemple
        self.parking.zones = [
            {
                "id": "zone-a",
                "name": "Zone VIP",
                "polygon": [[100, 100], [300, 100], [300, 300], [100, 300]],
                "capacity": 20,
                "type": "cars"
            }
        ]
        
        self.save()
    
    def add_camera(self, camera: CameraConfig) -> bool:
        """Ajoute une nouvelle caméra"""
        if camera.id in self.cameras:
            self.logger.warning(f"Caméra avec ID {camera.id} existe déjà")
            return False
        
        self.cameras[camera.id] = camera
        self.save()
        self.logger.info(f"Caméra {camera.name} ajoutée avec succès")
        return True
    
    def remove_camera(self, camera_id: str) -> bool:
        """Supprime une caméra"""
        if camera_id not in self.cameras:
            self.logger.warning(f"Caméra avec ID {camera_id} non trouvée")
            return False
        
        del self.cameras[camera_id]
        self.save()
        self.logger.info(f"Caméra {camera_id} supprimée")
        return True
    
    def update_camera(self, camera_id: str, **kwargs) -> bool:
        """Met à jour une caméra existante"""
        if camera_id not in self.cameras:
            self.logger.warning(f"Caméra avec ID {camera_id} non trouvée")
            return False
        
        camera = self.cameras[camera_id]
        for key, value in kwargs.items():
            if hasattr(camera, key):
                setattr(camera, key, value)
        
        self.save()
        self.logger.info(f"Caméra {camera_id} mise à jour")
        return True
    
    def get_camera(self, camera_id: str) -> Optional[CameraConfig]:
        """Récupère une caméra par son ID"""
        return self.cameras.get(camera_id)
    
    def get_enabled_cameras(self) -> List[CameraConfig]:
        """Récupère la liste des caméras activées"""
        return [cam for cam in self.cameras.values() if cam.enabled]
    
    def get_cameras_by_location(self, location: str) -> List[CameraConfig]:
        """Récupère les caméras par emplacement"""
        return [cam for cam in self.cameras.values() 
                if cam.location.lower() == location.lower() and cam.enabled]
    
    def validate(self) -> List[str]:
        """Valide la configuration et retourne les erreurs"""
        errors = []
        
        # Vérifier les caméras
        for cam_id, camera in self.cameras.items():
            if not camera.id:
                errors.append(f"Caméra sans ID: {cam_id}")
            if not camera.url:
                errors.append(f"Caméra {cam_id} sans URL")
            if camera.fps <= 0:
                errors.append(f"Caméra {cam_id} avec FPS invalide: {camera.fps}")
        
        # Vérifier les chemins
        if not Path(self.system.storage_path).parent.exists():
            errors.append(f"Chemin de stockage invalide: {self.system.storage_path}")
        
        # Vérifier les seuils
        if not 0 <= self.detection.confidence_threshold <= 1:
            errors.append(f"Seuil de confiance invalide: {self.detection.confidence_threshold}")
        
        if self.video.buffer_size <= 0:
            errors.append(f"Taille du buffer invalide: {self.video.buffer_size}")
        
        return errors
    
    def get_summary(self) -> Dict[str, Any]:
        """Retourne un résumé de la configuration"""
        return {
            "system": {
                "environment": self.system.environment,
                "cameras_count": len(self.cameras),
                "enabled_cameras": len(self.get_enabled_cameras())
            },
            "detection": {
                "model": self.detection.model_type.value,
                "target_classes": self.detection.target_classes,
                "safety_check": self.detection.safety_check_enabled
            },
            "parking": {
                "zones_count": len(self.parking.zones),
                "max_capacity": self.parking.max_capacity
            }
        }

# -------------------------------------------------------------------
# Instance globale
# -------------------------------------------------------------------

# Instance singleton de configuration
_config_instance: Optional[ConfigManager] = None

def get_config(config_dir: str = "./config") -> ConfigManager:
    """
    Retourne l'instance singleton de configuration
    Utilisation: config = get_config()
    """
    global _config_instance
    if _config_instance is None:
        _config_instance = ConfigManager(config_dir)
    return _config_instance

def reload_config(config_dir: str = "./config") -> ConfigManager:
    """
    Recharge la configuration depuis les fichiers
    """
    global _config_instance
    _config_instance = ConfigManager(config_dir)
    return _config_instance

# -------------------------------------------------------------------
# Utilisation exemple
# -------------------------------------------------------------------

if __name__ == "__main__":
    # Test de la configuration
    config = get_config()
    
    print("=" * 60)
    print("CONFIGURATION DU SYSTÈME DE SUPERVISION VIDÉO")
    print("=" * 60)
    
    # Afficher le résumé
    summary = config.get_summary()
    print(f"Environnement: {summary['system']['environment']}")
    print(f"Nombre de caméras: {summary['system']['cameras_count']}")
    print(f"Caméras activées: {summary['system']['enabled_cameras']}")
    print(f"Modèle de détection: {summary['detection']['model']}")
    print(f"Vérification sécurité: {summary['detection']['safety_check']}")
    print(f"Zones de parking: {summary['parking']['zones_count']}")
    
    # Valider
    errors = config.validate()
    if errors:
        print("\n⚠️  ERREURS DE CONFIGURATION:")
        for error in errors:
            print(f"  - {error}")
    else:
        print("\n✅ Configuration valide")
    
    print("\nCaméras configurées:")
    for camera in config.get_enabled_cameras():
        print(f"  - {camera.name} ({camera.id}): {camera.url}")
    
    print("\nPour modifier la configuration:")
    print("  1. Éditez config/config.yaml")
    print("  2. Éditez config/cameras.json")
    print("  3. Utilisez: config.add_camera(), config.update_camera()")
    print("=" * 60)