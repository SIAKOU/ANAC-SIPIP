"""
camera_manager.py - Gestionnaire dynamique de caméras multi-flux
===================================================================

Fonctionnalités principales :
- Gestion multi-caméras dynamique (ajout/retrait sans redémarrage)
- Support RTSP, HTTP, fichiers vidéo, webcams, ONVIF
- Reconnexion automatique et gestion des erreurs
- Load balancing et optimisation des performances
- Synchronisation optionnelle des flux
- API REST pour contrôle distant
- Monitoring de santé des flux
"""

import os
import sys
import time
import json
import logging
import threading
import queue
import asyncio
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple, Union, Callable
from dataclasses import dataclass, field, asdict
from enum import Enum
from concurrent.futures import ThreadPoolExecutor
import warnings
import traceback

import cv2
import numpy as np
from datetime import datetime, timedelta
import requests
from requests.auth import HTTPBasicAuth

# Import des utilitaires
try:
    from utils import (
        get_logger, error_handler, retry_on_error, 
        format_duration, Timer, SystemMonitor
    )
    # Import MetricsCollector from core/utils.py specifically
    from core.utils import MetricsCollector
except ImportError:
    # Fallback minimal
    import logging
    import traceback
    from functools import wraps
    # In fallback mode, we can't import from core.utils, so we'll create a minimal MetricsCollector
    class MetricsCollector:
        def __init__(self, retention_hours=24):
            self.metrics = {}
        def record_metric(self, name, value, tags=None, timestamp=None):
            pass
        def get_metric_stats(self, name, window_seconds=None):
            return {}
    get_logger = logging.getLogger
    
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

class CameraType(Enum):
    """Types de caméras supportées"""
    RTSP = "rtsp"          # Flux RTSP (H.264/H.265)
    HTTP = "http"          # Flux HTTP/MJPEG
    FILE = "file"          # Fichier vidéo
    WEBCAM = "webcam"      # Webcam USB
    ONVIF = "onvif"        # Caméra ONVIF
    RTMP = "rtmp"          # Flux RTMP (streaming)

class CameraStatus(Enum):
    """Statuts d'une caméra"""
    DISCONNECTED = "disconnected"    # Non connectée
    CONNECTING = "connecting"        # En cours de connexion
    CONNECTED = "connected"          # Connectée et streaming
    ERROR = "error"                  # Erreur de connexion
    PAUSED = "paused"                # En pause
    RECONNECTING = "reconnecting"    # Tentative de reconnexion

class StreamQuality(Enum):
    """Qualités de stream prédéfinies"""
    LOW = "low"          # 360p, faible bande passante
    MEDIUM = "medium"    # 720p, qualité standard
    HIGH = "high"        # 1080p, haute qualité
    ULTRA = "ultra"      # 4K, qualité maximale
    ORIGINAL = "original" # Qualité originale

# -------------------------------------------------------------------
# Classes de données
# -------------------------------------------------------------------

@dataclass
class CameraConfig:
    """Configuration complète d'une caméra"""
    camera_id: str                    # Identifiant unique
    name: str                        # Nom convivial
    type: CameraType                 # Type de caméra
    source: str                      # URL ou chemin
    
    # Authentification
    username: Optional[str] = None
    password: Optional[str] = None
    
    # Paramètres de connexion
    connection_timeout: int = 10     # Timeout connexion (secondes)
    read_timeout: int = 30           # Timeout lecture (secondes)
    buffer_size: int = 10            # Taille du buffer de frames
    reconnect_attempts: int = 5      # Nombre de tentatives de reconnexion
    reconnect_delay: float = 2.0     # Délai entre tentatives
    
    # Paramètres de stream
    fps: int = 15                    # FPS cible
    width: Optional[int] = None      # Largeur (None = auto)
    height: Optional[int] = None     # Hauteur (None = auto)
    quality: StreamQuality = StreamQuality.MEDIUM
    
    # Rotation et flip
    rotate: int = 0                  # Rotation (0, 90, 180, 270)
    flip_horizontal: bool = False    # Flip horizontal
    flip_vertical: bool = False      # Flip vertical
    
    # Zones d'intérêt
    roi: Optional[List[Tuple[int, int]]] = None  # Région d'intérêt (polygone)
    
    # Métadonnées
    location: Optional[str] = None   # Emplacement physique
    description: Optional[str] = None
    tags: List[str] = field(default_factory=list)
    
    # Performance
    enable_hardware_acceleration: bool = True
    use_multithreading: bool = True
    
    def to_dict(self) -> Dict[str, Any]:
        """Convertit en dictionnaire"""
        return {
            "camera_id": self.camera_id,
            "name": self.name,
            "type": self.type.value,
            "source": self.source,
            "username": self.username,
            "connection_timeout": self.connection_timeout,
            "read_timeout": self.read_timeout,
            "fps": self.fps,
            "width": self.width,
            "height": self.height,
            "quality": self.quality.value,
            "rotate": self.rotate,
            "flip_horizontal": self.flip_horizontal,
            "flip_vertical": self.flip_vertical,
            "location": self.location,
            "description": self.description,
            "tags": self.tags
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'CameraConfig':
        """Crée une configuration depuis un dictionnaire"""
        # Convertir les strings en Enums
        if 'type' in data and isinstance(data['type'], str):
            data['type'] = CameraType(data['type'])
        if 'quality' in data and isinstance(data['quality'], str):
            data['quality'] = StreamQuality(data['quality'])
        
        # Filter out unknown fields to prevent errors
        known_fields = set([f.name for f in cls.__dataclass_fields__.values()])
        filtered_data = {k: v for k, v in data.items() if k in known_fields}
        return cls(**filtered_data)
@dataclass
class CameraStatusInfo:
    """Informations de statut d'une caméra"""
    camera_id: str
    status: CameraStatus
    last_frame_time: Optional[float] = None
    frame_count: int = 0
    error_count: int = 0
    fps: float = 0.0
    resolution: Optional[Tuple[int, int]] = None
    uptime: float = 0.0  # Temps de connexion en secondes
    last_error: Optional[str] = None
    reconnect_attempts: int = 0
    
    # Métriques réseau
    bandwidth: float = 0.0  # KB/s estimé
    latency: float = 0.0    # Latence estimée en ms
    
    def to_dict(self) -> Dict[str, Any]:
        """Convertit en dictionnaire"""
        return {
            "camera_id": self.camera_id,
            "status": self.status.value,
            "last_frame_time": self.last_frame_time,
            "frame_count": self.frame_count,
            "error_count": self.error_count,
            "fps": float(self.fps),
            "resolution": self.resolution,
            "uptime": float(self.uptime),
            "last_error": self.last_error,
            "reconnect_attempts": self.reconnect_attempts,
            "bandwidth": float(self.bandwidth),
            "latency": float(self.latency),
            "is_healthy": self.status == CameraStatus.CONNECTED
        }

@dataclass 
class FrameData:
    """Données d'une frame avec métadonnées"""
    camera_id: str
    frame: np.ndarray
    timestamp: float
    frame_id: int
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convertit en dictionnaire (sans la frame)"""
        return {
            "camera_id": self.camera_id,
            "timestamp": self.timestamp,
            "frame_id": self.frame_id,
            "metadata": self.metadata,
            "frame_shape": self.frame.shape if self.frame is not None else None,
            "frame_dtype": str(self.frame.dtype) if self.frame is not None else None
        }

# -------------------------------------------------------------------
# Gestionnaire de flux vidéo individuel
# -------------------------------------------------------------------

class VideoStream:
    """Gestionnaire de flux vidéo pour une caméra individuelle"""
    
    def __init__(self, config: CameraConfig, callback: Optional[Callable] = None):
        """
        Initialise un flux vidéo
        
        Args:
            config: Configuration de la caméra
            callback: Fonction appelée à chaque nouvelle frame
        """
        self.config = config
        self.callback = callback
        self.logger = get_logger(f"video_stream.{config.camera_id}")
        
        # État du flux
        self.status = CameraStatus.DISCONNECTED
        self.cap = None
        self.last_frame = None
        self.last_frame_time = None
        self.frame_count = 0
        self.error_count = 0
        self.start_time = None
        
        # Threading
        self.is_running = False
        self.thread = None
        self.frame_queue = queue.Queue(maxsize=config.buffer_size)
        
        # Métriques
        self.fps_calculator = FPSCalculator(window_size=30)
        self.bandwidth_calculator = BandwidthCalculator()
        
        # Reconnexion
        self.reconnect_attempts = 0
        self.last_error = None
        
        self.logger.info(f"Initialisation flux: {config.name} ({config.type.value})")
    
    @error_handler()
    def connect(self) -> bool:
        """Établit la connexion avec la caméra"""
        try:
            self.logger.info(f"Connexion à {self.config.source}")
            self.status = CameraStatus.CONNECTING
            
            # Préparer la source selon le type
            source = self._prepare_source()
            
            # Ouvrir le flux vidéo
            self.cap = cv2.VideoCapture(source)
            
            if self.config.connection_timeout > 0:
                self.cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, self.config.connection_timeout * 1000)
            
            # Vérifier la connexion
            if not self.cap.isOpened():
                raise ConnectionError(f"Impossible d'ouvrir le flux: {self.config.source}")
            
            # Appliquer les paramètres de qualité
            self._apply_stream_settings()
            
            # Tester la lecture d'une frame
            ret, test_frame = self.cap.read()
            if not ret:
                raise ConnectionError("Aucune frame reçue lors du test")
            
            self.logger.info(f"Connexion réussie - Résolution: {test_frame.shape[1]}x{test_frame.shape[0]}")
            
            # Réinitialiser les compteurs
            self.reconnect_attempts = 0
            self.error_count = 0
            self.start_time = time.time()
            self.status = CameraStatus.CONNECTED
            
            # Démarrer le thread de lecture
            self.is_running = True
            self.thread = threading.Thread(target=self._read_frames, daemon=True)
            self.thread.start()
            
            return True
            
        except Exception as e:
            self.last_error = str(e)
            self.error_count += 1
            self.status = CameraStatus.ERROR
            self.logger.error(f"Échec connexion: {e}")
            
            # Fermer proprement
            self._cleanup()
            
            return False
    
    def _prepare_source(self) -> str:
        """Prépare la source selon le type de caméra"""
        source = self.config.source
        
        if self.config.type == CameraType.RTSP:
            # Ajouter les credentials à l'URL RTSP si fournis
            if self.config.username and self.config.password:
                # Format: rtsp://username:password@ip:port/path
                if "@" not in source:
                    # Extraire le protocole
                    protocol = "rtsp://"
                    if source.startswith("rtsp://"):
                        path = source[7:]
                    elif source.startswith("rtsps://"):
                        protocol = "rtsps://"
                        path = source[8:]
                    else:
                        path = source
                    
                    source = f"{protocol}{self.config.username}:{self.config.password}@{path}"
        
        elif self.config.type == CameraType.HTTP:
            # HTTP avec authentification basic
            if self.config.username and self.config.password:
                # Format: http://username:password@ip:port/path
                if "@" not in source:
                    protocol = "http://"
                    if source.startswith("http://"):
                        path = source[7:]
                    elif source.startswith("https://"):
                        protocol = "https://"
                        path = source[8:]
                    else:
                        path = source
                    
                    source = f"{protocol}{self.config.username}:{self.config.password}@{path}"
        
        elif self.config.type == CameraType.WEBCAM:
            # Convertir l'ID de webcam en entier
            try:
                source = int(source)
            except ValueError:
                pass  # Garder comme string
        
        return source
    
    def _apply_stream_settings(self):
        """Applique les paramètres de qualité au flux"""
        if self.config.fps > 0:
            self.cap.set(cv2.CAP_PROP_FPS, self.config.fps)
        
        if self.config.width and self.config.height:
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.config.width)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.config.height)
        
        # Activer l'accélération matérielle si disponible
        if self.config.enable_hardware_acceleration:
            # Tentative d'utiliser HW acceleration
            try:
                # Codes pour différents backends
                backend_props = {
                    cv2.CAP_FFMPEG: cv2.CAP_PROP_HW_ACCELERATION,
                    cv2.CAP_GSTREAMER: cv2.CAP_PROP_GSTREAMER_QUEUE_LENGTH
                }
                
                for prop in backend_props.values():
                    try:
                        self.cap.set(prop, 1)
                    except:
                        pass
            except:
                pass  # Ignorer si non supporté
    
    def _read_frames(self):
        """Thread de lecture des frames"""
        self.logger.info(f"Démarrage lecture frames pour {self.config.name}")
        
        consecutive_errors = 0
        max_consecutive_errors = 5
        
        while self.is_running:
            try:
                # Lire une frame
                ret, frame = self.cap.read()
                
                if not ret:
                    consecutive_errors += 1
                    
                    if consecutive_errors >= max_consecutive_errors:
                        self.logger.warning(f"{consecutive_errors} erreurs consécutives - Tentative de récupération")
                        
                        # Réinitialiser la connexion
                        self._recover_connection()
                        consecutive_errors = 0
                        time.sleep(0.1)
                        continue
                    
                    time.sleep(0.01)
                    continue
                
                # Réinitialiser le compteur d'erreurs
                consecutive_errors = 0
                
                # Appliquer les transformations
                frame = self._process_frame(frame)
                
                # Mettre à jour les métriques
                current_time = time.time()
                self.last_frame_time = current_time
                self.frame_count += 1
                
                # Calculer FPS
                self.fps_calculator.update(current_time)
                
                # Calculer bande passante
                frame_size = frame.nbytes if frame is not None else 0
                self.bandwidth_calculator.update(frame_size, current_time)
                
                # Stocker la dernière frame
                self.last_frame = frame
                
                # Appeler le callback si défini
                if self.callback:
                    try:
                        frame_data = FrameData(
                            camera_id=self.config.camera_id,
                            frame=frame.copy(),
                            timestamp=current_time,
                            frame_id=self.frame_count
                        )
                        self.callback(frame_data)
                    except Exception as e:
                        self.logger.error(f"Erreur callback: {e}")
                
                # Ajouter à la queue (non-bloquant)
                try:
                    self.frame_queue.put_nowait(frame)
                except queue.Full:
                    # Retirer la plus ancienne
                    try:
                        self.frame_queue.get_nowait()
                        self.frame_queue.put_nowait(frame)
                    except:
                        pass
                
                # Limiter le FPS si nécessaire
                target_fps = self.config.fps or 30
                if target_fps > 0:
                    sleep_time = 1.0 / target_fps
                    time.sleep(sleep_time)
                
            except Exception as e:
                self.last_error = str(e)
                self.error_count += 1
                self.logger.error(f"Erreur lecture frame: {e}")
                
                # Attendre avant de réessayer
                time.sleep(0.1)
        
        self.logger.info(f"Arrêt lecture frames pour {self.config.name}")
    
    def _process_frame(self, frame: np.ndarray) -> np.ndarray:
        """Applique les transformations à une frame"""
        if frame is None:
            return None
        
        # Rotation
        if self.config.rotate in [90, 180, 270]:
            if self.config.rotate == 90:
                frame = cv2.rotate(frame, cv2.ROTATE_90_CLOCKWISE)
            elif self.config.rotate == 180:
                frame = cv2.rotate(frame, cv2.ROTATE_180)
            elif self.config.rotate == 270:
                frame = cv2.rotate(frame, cv2.ROTATE_90_COUNTERCLOCKWISE)
        
        # Flip
        if self.config.flip_horizontal or self.config.flip_vertical:
            flip_code = -1 if self.config.flip_horizontal and self.config.flip_vertical else \
                        1 if self.config.flip_horizontal else \
                        0 if self.config.flip_vertical else None
            
            if flip_code is not None:
                frame = cv2.flip(frame, flip_code)
        
        # ROI (Region of Interest)
        if self.config.roi and len(self.config.roi) >= 3:
            try:
                # Créer un masque du polygone
                mask = np.zeros(frame.shape[:2], dtype=np.uint8)
                pts = np.array(self.config.roi, np.int32)
                cv2.fillPoly(mask, [pts], 255)
                
                # Appliquer le masque
                frame = cv2.bitwise_and(frame, frame, mask=mask)
            except Exception as e:
                self.logger.warning(f"Erreur application ROI: {e}")
        
        # Redimensionnement selon la qualité
        if self.config.quality != StreamQuality.ORIGINAL:
            target_size = self._get_target_size(frame.shape)
            if target_size:
                frame = cv2.resize(frame, target_size, interpolation=cv2.INTER_LINEAR)
        
        return frame
    
    def _get_target_size(self, original_shape: Tuple[int, int]) -> Optional[Tuple[int, int]]:
        """Calcule la taille cible selon la qualité"""
        h, w = original_shape[:2]
        
        quality_map = {
            StreamQuality.LOW: (int(w * 0.25), int(h * 0.25)),      # 25% de la taille
            StreamQuality.MEDIUM: (int(w * 0.5), int(h * 0.5)),    # 50% de la taille
            StreamQuality.HIGH: (int(w * 0.75), int(h * 0.75)),    # 75% de la taille
            StreamQuality.ULTRA: (w, h)                            # 100% de la taille
        }
        
        return quality_map.get(self.config.quality, None)
    
    def _recover_connection(self):
        """Tente de récupérer la connexion"""
        if self.reconnect_attempts >= self.config.reconnect_attempts:
            self.logger.error(f"Max reconnexions atteint pour {self.config.name}")
            self.status = CameraStatus.ERROR
            self.is_running = False
            return
        
        self.reconnect_attempts += 1
        self.status = CameraStatus.RECONNECTING
        self.logger.info(f"Tentative reconnexion {self.reconnect_attempts}/{self.config.reconnect_attempts}")
        
        # Fermer proprement
        self._cleanup()
        
        # Attendre avant de réessayer
        delay = self.config.reconnect_delay * (2 ** (self.reconnect_attempts - 1))
        time.sleep(min(delay, 30))  # Max 30 secondes
        
        # Réessayer la connexion
        if self.connect():
            self.logger.info(f"Reconnexion réussie pour {self.config.name}")
        else:
            self.logger.warning(f"Échec reconnexion pour {self.config.name}")
    
    def get_frame(self, timeout: float = 1.0) -> Optional[np.ndarray]:
        """Récupère la dernière frame (non-bloquant)"""
        try:
            return self.frame_queue.get(timeout=timeout)
        except queue.Empty:
            return self.last_frame  # Retourne la dernière frame disponible
    
    def get_status(self) -> CameraStatusInfo:
        """Récupère les informations de statut"""
        resolution = None
        if self.last_frame is not None:
            resolution = (self.last_frame.shape[1], self.last_frame.shape[0])
        
        uptime = 0.0
        if self.start_time:
            uptime = time.time() - self.start_time
        
        return CameraStatusInfo(
            camera_id=self.config.camera_id,
            status=self.status,
            last_frame_time=self.last_frame_time,
            frame_count=self.frame_count,
            error_count=self.error_count,
            fps=self.fps_calculator.get_fps(),
            resolution=resolution,
            uptime=uptime,
            last_error=self.last_error,
            reconnect_attempts=self.reconnect_attempts,
            bandwidth=self.bandwidth_calculator.get_bandwidth_kbps(),
            latency=0.0  # À implémenter avec ping
        )
    
    def pause(self):
        """Met en pause le flux"""
        if self.status == CameraStatus.CONNECTED:
            self.status = CameraStatus.PAUSED
            self.logger.info(f"Flux en pause: {self.config.name}")
    
    def resume(self):
        """Reprend le flux"""
        if self.status == CameraStatus.PAUSED:
            self.status = CameraStatus.CONNECTED
            self.logger.info(f"Flux repris: {self.config.name}")
    
    def disconnect(self):
        """Déconnecte proprement le flux"""
        self.logger.info(f"Déconnexion: {self.config.name}")
        self.is_running = False
        self.status = CameraStatus.DISCONNECTED
        
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=2.0)
        
        self._cleanup()
    
    def _cleanup(self):
        """Nettoyage des ressources"""
        if self.cap and self.cap.isOpened():
            self.cap.release()
        
        self.cap = None
        
        # Vider la queue
        while not self.frame_queue.empty():
            try:
                self.frame_queue.get_nowait()
            except:
                pass

# -------------------------------------------------------------------
# Gestionnaire principal de caméras
# -------------------------------------------------------------------

class CameraManager:
    """
    Gestionnaire principal de caméras multi-flux
    
    Features:
    - Gestion dynamique d'ajout/retrait de caméras
    - Load balancing entre threads
    - Monitoring de santé
    - API de contrôle
    - Synchronisation optionnelle
    """
    
    def __init__(self, config=None, alert_callback=None, max_workers: int = 4, enable_api: bool = False):
        """
        Initialise le gestionnaire de caméras
        
        Args:
            config: Configuration (for compatibility with core/main.py)
            alert_callback: Alert callback function (for compatibility with core/main.py)
            max_workers: Nombre max de workers pour le traitement
            enable_api: Activer l'API REST
        """
        self.config = config
        self.alert_callback = alert_callback
        self.max_workers = max_workers
        self.enable_api = enable_api
        self.logger = get_logger("camera_manager")
        
        # Stockage des caméras
        self.cameras: Dict[str, VideoStream] = {}
        self.camera_configs: Dict[str, CameraConfig] = {}
        
        # Thread pool pour le traitement
        self.executor = ThreadPoolExecutor(max_workers=max_workers)
        self.workers: Dict[str, threading.Thread] = {}
        
        # Callbacks
        self.frame_callbacks: List[Callable] = []
        self.status_callbacks: List[Callable] = []
        
        # Synchronisation
        self.sync_enabled = False
        self.sync_buffer: Dict[str, FrameData] = {}
        self.sync_lock = threading.Lock()
        
        # Monitoring
        self.monitor_thread = None
        self.is_monitoring = False
        self.monitor_interval = 5.0
        
        # Métriques
        self.metrics = MetricsCollector(retention_hours=24)
        self.system_monitor = SystemMonitor(update_interval=10.0)
        
        # API REST
        self.api_server = None
        if enable_api:
            self._init_api_server()
        
        self.logger.info(f"CameraManager initialisé (max_workers: {max_workers})")
        self.system_monitor.start()
    
    def _init_api_server(self):
        """Initialise le serveur API REST (simplifié)"""
        try:
            # Ici on pourrait intégrer Flask ou FastAPI
            # Pour l'instant, juste un placeholder
            self.logger.info("API REST activée (mode simplifié)")
        except Exception as e:
            self.logger.error(f"Erreur initialisation API: {e}")
            self.enable_api = False
    
    @error_handler()
    def add_camera(self, config: CameraConfig, auto_connect: bool = True) -> bool:
        """
        Ajoute une nouvelle caméra au gestionnaire
        
        Args:
            config: Configuration de la caméra
            auto_connect: Se connecter automatiquement
            
        Returns:
            True si succès
        """
        if config.camera_id in self.cameras:
            self.logger.warning(f"Caméra déjà existante: {config.camera_id}")
            return False
        
        self.logger.info(f"Ajout caméra: {config.name} ({config.type.value})")
        
        # Stocker la configuration
        self.camera_configs[config.camera_id] = config
        
        # Créer le callback pour les frames
        def frame_callback(frame_data: FrameData):
            self._handle_frame(frame_data)
        
        # Créer le flux vidéo
        stream = VideoStream(config, callback=frame_callback)
        self.cameras[config.camera_id] = stream
        
        # Se connecter si demandé
        if auto_connect:
            success = stream.connect()
            if success:
                self.logger.info(f"Caméra connectée: {config.name}")
                
                # Enregistrer la métrique
                self.metrics.record_metric(
                    "camera_connected",
                    1,
                    tags={"camera_id": config.camera_id, "type": config.type.value}
                )
            else:
                self.logger.error(f"Échec connexion caméra: {config.name}")
            
            return success
        
        return True
    
    def _handle_frame(self, frame_data: FrameData):
        """Gère les frames reçues des caméras"""
        # Appeler les callbacks enregistrés
        for callback in self.frame_callbacks:
            try:
                callback(frame_data)
            except Exception as e:
                self.logger.error(f"Erreur callback frame: {e}")
        
        # Synchronisation si activée
        if self.sync_enabled:
            with self.sync_lock:
                self.sync_buffer[frame_data.camera_id] = frame_data
    
    def remove_camera(self, camera_id: str, disconnect: bool = True) -> bool:
        """
        Retire une caméra du gestionnaire
        
        Args:
            camera_id: ID de la caméra
            disconnect: Se déconnecter proprement
            
        Returns:
            True si succès
        """
        if camera_id not in self.cameras:
            self.logger.warning(f"Caméra non trouvée: {camera_id}")
            return False
        
        self.logger.info(f"Retrait caméra: {camera_id}")
        
        # Déconnecter si demandé
        if disconnect:
            self.cameras[camera_id].disconnect()
        
        # Retirer des listes
        del self.cameras[camera_id]
        del self.camera_configs[camera_id]
        
        # Retirer du buffer de sync
        if camera_id in self.sync_buffer:
            del self.sync_buffer[camera_id]
        
        self.logger.info(f"Caméra retirée: {camera_id}")
        return True
    
    def connect_camera(self, camera_id: str) -> bool:
        """Connecte une caméra"""
        if camera_id not in self.cameras:
            self.logger.error(f"Caméra non trouvée: {camera_id}")
            return False
        
        return self.cameras[camera_id].connect()
    
    def disconnect_camera(self, camera_id: str):
        """Déconnecte une caméra"""
        if camera_id in self.cameras:
            self.cameras[camera_id].disconnect()
    
    def get_frame(self, camera_id: str, timeout: float = 1.0) -> Optional[np.ndarray]:
        """
        Récupère la dernière frame d'une caméra
        
        Args:
            camera_id: ID de la caméra
            timeout: Timeout en secondes
            
        Returns:
            Frame ou None
        """
        if camera_id not in self.cameras:
            return None
        
        return self.cameras[camera_id].get_frame(timeout)
    
    def get_synced_frames(self, timeout: float = 1.0) -> Dict[str, Optional[np.ndarray]]:
        """
        Récupère des frames synchronisées de toutes les caméras
        
        Args:
            timeout: Timeout pour attendre la synchronisation
            
        Returns:
            Dict {camera_id: frame}
        """
        if not self.sync_enabled:
            self.logger.warning("Synchronisation non activée")
            return {cid: self.get_frame(cid) for cid in self.cameras.keys()}
        
        frames = {}
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            with self.sync_lock:
                # Vérifier si on a une frame pour chaque caméra
                if len(self.sync_buffer) == len(self.cameras):
                    frames = {cid: fd.frame.copy() for cid, fd in self.sync_buffer.items()}
                    self.sync_buffer.clear()
                    return frames
            
            time.sleep(0.01)
        
        # Timeout - retourner ce qu'on a
        with self.sync_lock:
            frames = {cid: fd.frame.copy() for cid, fd in self.sync_buffer.items()}
            self.sync_buffer.clear()
        
        return frames
    
    def get_camera_status(self, camera_id: str) -> Optional[CameraStatusInfo]:
        """Récupère le statut d'une caméra"""
        if camera_id not in self.cameras:
            return None
        
        return self.cameras[camera_id].get_status()
    
    def get_all_status(self) -> Dict[str, CameraStatusInfo]:
        """Récupère le statut de toutes les caméras"""
        return {cid: cam.get_status() for cid, cam in self.cameras.items()}
    
    def add_frame_callback(self, callback: Callable):
        """Ajoute un callback pour les nouvelles frames"""
        if callback not in self.frame_callbacks:
            self.frame_callbacks.append(callback)
            self.logger.info(f"Callback frame ajouté: {callback.__name__}")
    
    def remove_frame_callback(self, callback: Callable):
        """Retire un callback"""
        if callback in self.frame_callbacks:
            self.frame_callbacks.remove(callback)
            self.logger.info(f"Callback frame retiré: {callback.__name__}")
    
    def add_status_callback(self, callback: Callable):
        """Ajoute un callback pour les changements de statut"""
        if callback not in self.status_callbacks:
            self.status_callbacks.append(callback)
            self.logger.info(f"Callback statut ajouté: {callback.__name__}")
    
    def start_monitoring(self, interval: float = 5.0):
        """Démarre le monitoring périodique"""
        if self.is_monitoring:
            return
        
        self.monitor_interval = interval
        self.is_monitoring = True
        self.monitor_thread = threading.Thread(target=self._monitor_loop)
        self.monitor_thread.start()
        
        self.logger.info(f"Monitoring démarré (interval: {interval}s)")
    
    def stop_monitoring(self):
        """Arrête le monitoring"""
        self.is_monitoring = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=2.0)
        
        self.logger.info("Monitoring arrêté")
    
    def _monitor_loop(self):
        """Boucle de monitoring"""
        while self.is_monitoring:
            try:
                # Vérifier l'état de chaque caméra
                for camera_id, stream in self.cameras.items():
                    status = stream.get_status()
                    
                    # Détecter les caméras en erreur
                    if status.status == CameraStatus.ERROR:
                        self.logger.warning(f"Caméra en erreur: {camera_id} - {status.last_error}")
                        
                        # Tentative de reconnexion automatique
                        if stream.reconnect_attempts < stream.config.reconnect_attempts:
                            self.logger.info(f"Tentative reconnexion automatique: {camera_id}")
                            stream.connect()
                    
                    # Enregistrer les métriques
                    self.metrics.record_metric(
                        "camera_fps",
                        status.fps,
                        tags={"camera_id": camera_id}
                    )
                    
                    self.metrics.record_metric(
                        "camera_bandwidth",
                        status.bandwidth,
                        tags={"camera_id": camera_id}
                    )
                
                # Appeler les callbacks de statut
                for callback in self.status_callbacks:
                    try:
                        callback(self.get_all_status())
                    except Exception as e:
                        self.logger.error(f"Erreur callback statut: {e}")
                
                time.sleep(self.monitor_interval)
                
            except Exception as e:
                self.logger.error(f"Erreur monitoring: {e}")
                time.sleep(1.0)
    
    def enable_synchronization(self, enabled: bool = True):
        """Active/désactive la synchronisation des frames"""
        self.sync_enabled = enabled
        self.logger.info(f"Synchronisation {'activée' if enabled else 'désactivée'}")
        
        if enabled:
            with self.sync_lock:
                self.sync_buffer.clear()
    
    def save_configuration(self, filepath: str):
        """Sauvegarde la configuration des caméras dans un fichier"""
        configs = [config.to_dict() for config in self.camera_configs.values()]
        
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(configs, f, indent=2, ensure_ascii=False)
            
            self.logger.info(f"Configuration sauvegardée: {filepath}")
            return True
            
        except Exception as e:
            self.logger.error(f"Erreur sauvegarde configuration: {e}")
            return False
    
    def load_configuration(self, filepath: str, auto_connect: bool = True) -> bool:
        """Charge la configuration depuis un fichier"""
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                configs_data = json.load(f)
            
            # Nettoyer les caméras existantes
            for camera_id in list(self.cameras.keys()):
                self.remove_camera(camera_id)
            
            # Ajouter les nouvelles caméras
            for config_data in configs_data:
                config = CameraConfig.from_dict(config_data)
                self.add_camera(config, auto_connect=auto_connect)
            
            self.logger.info(f"Configuration chargée: {filepath} ({len(configs_data)} caméras)")
            return True
            
        except Exception as e:
            self.logger.error(f"Erreur chargement configuration: {e}")
            return False
    
    def get_metrics_report(self) -> Dict[str, Any]:
        """Génère un rapport de métriques"""
        statuses = self.get_all_status()
        
        # Statistiques globales
        total_cameras = len(self.cameras)
        connected_cameras = sum(1 for s in statuses.values() if s.status == CameraStatus.CONNECTED)
        error_cameras = sum(1 for s in statuses.values() if s.status == CameraStatus.ERROR)
        
        # FPS moyen
        avg_fps = np.mean([s.fps for s in statuses.values() if s.fps > 0]) if statuses else 0
        
        # Bande passante totale
        total_bandwidth = sum(s.bandwidth for s in statuses.values())
        
        # Métriques système
        system_metrics = self.system_monitor.get_metrics()
        
        return {
            "timestamp": time.time(),
            "cameras": {
                "total": total_cameras,
                "connected": connected_cameras,
                "in_error": error_cameras,
                "connection_rate": connected_cameras / total_cameras if total_cameras > 0 else 0
            },
            "performance": {
                "average_fps": float(avg_fps),
                "total_bandwidth_kbps": float(total_bandwidth),
                "processing_threads": self.max_workers
            },
            "system": system_metrics,
            "detailed_status": {cid: s.to_dict() for cid, s in statuses.items()}
        }
    
    def start(self):
        """Start method for compatibility with main system"""
        self.logger.info("CameraManager started")
        # Start monitoring if not already started
        if not self.is_monitoring:
            self.start_monitoring()
            
        # Load cameras from config if available
        if self.config:
            self._load_cameras_from_config()

    def _load_cameras_from_config(self):
        """Load cameras from the configuration"""
        try:
            # Check if config has get_enabled_cameras method (ConfigManager from core)
            if hasattr(self.config, 'get_enabled_cameras'):
                enabled_cameras = self.config.get_enabled_cameras()
                self.logger.info(f"Chargement de {len(enabled_cameras)} caméras depuis la configuration")
                
                for camera_config in enabled_cameras:
                    # Convert core CameraConfig to video CameraConfig if needed
                    if hasattr(camera_config, 'id') and hasattr(camera_config, 'url'):
                        # This is a core CameraConfig, convert it
                        video_config = CameraConfig(
                            camera_id=camera_config.id,
                            name=camera_config.name,
                            type=CameraType(camera_config.type.value) if hasattr(camera_config.type, 'value') else CameraType(camera_config.type),
                            source=camera_config.url,
                            location=getattr(camera_config, 'location', ''),
                            username=getattr(camera_config, 'username', None),
                            password=getattr(camera_config, 'password', None),
                            fps=int(getattr(camera_config, 'fps', 15)),
                            width=getattr(camera_config, 'width', None),
                            height=getattr(camera_config, 'height', None),
                            tags=getattr(camera_config, 'tags', [])
                        )
                    else:
                        # This is already a video CameraConfig
                        video_config = camera_config
                    
                    success = self.add_camera(video_config, auto_connect=True)
                    if success:
                        self.logger.info(f"Caméra chargée: {video_config.name} ({video_config.camera_id})")
                    else:
                        self.logger.error(f"Échec du chargement de la caméra: {video_config.name} ({video_config.camera_id})")
            else:
                self.logger.warning("Configuration object does not have get_enabled_cameras method")
                    
        except Exception as e:
            self.logger.error(f"Erreur lors du chargement des caméras depuis la configuration: {e}")
            self.logger.error(traceback.format_exc())
    
    def stop(self):
        """Alias for shutdown method for compatibility"""
        self.shutdown()
        
    def shutdown(self):
        """Arrête proprement le gestionnaire"""
        self.logger.info("Arrêt du CameraManager...")
        
        # Arrêter le monitoring
        self.stop_monitoring()
        
        # Déconnecter toutes les caméras
        for camera_id in list(self.cameras.keys()):
            self.remove_camera(camera_id, disconnect=True)
        
        # Arrêter l'executor
        self.executor.shutdown(wait=True)
        
        # Arrêter le monitoring système
        self.system_monitor.stop()
        
        self.logger.info("CameraManager arrêté")

# -------------------------------------------------------------------
# Classes utilitaires
# -------------------------------------------------------------------

class FPSCalculator:
    """Calcule le FPS en temps réel"""
    
    def __init__(self, window_size: int = 30):
        self.window_size = window_size
        self.timestamps = deque(maxlen=window_size)
    
    def update(self, timestamp: float):
        """Met à jour avec un nouveau timestamp"""
        self.timestamps.append(timestamp)
    
    def get_fps(self) -> float:
        """Calcule le FPS actuel"""
        if len(self.timestamps) < 2:
            return 0.0
        
        time_diff = self.timestamps[-1] - self.timestamps[0]
        if time_diff <= 0:
            return 0.0
        
        return (len(self.timestamps) - 1) / time_diff

class BandwidthCalculator:
    """Calcule la bande passante en temps réel"""
    
    def __init__(self, window_size: int = 10):
        self.window_size = window_size
        self.data_points = deque(maxlen=window_size)  # (bytes, timestamp)
    
    def update(self, bytes_count: int, timestamp: float):
        """Met à jour avec de nouvelles données"""
        self.data_points.append((bytes_count, timestamp))
    
    def get_bandwidth_kbps(self) -> float:
        """Calcule la bande passante en kbps"""
        if len(self.data_points) < 2:
            return 0.0
        
        total_bytes = sum(b for b, _ in self.data_points)
        time_diff = self.data_points[-1][1] - self.data_points[0][1]
        
        if time_diff <= 0:
            return 0.0
        
        # Bytes par seconde -> kilobits par seconde
        bps = total_bytes / time_diff
        kbps = bps * 8 / 1024
        
        return kbps

# -------------------------------------------------------------------
# Exemples d'utilisation et tests
# -------------------------------------------------------------------

def create_test_cameras() -> List[CameraConfig]:
    """Crée des configurations de test"""
    return [
        CameraConfig(
            camera_id="cam1",
            name="Caméra Entrée Parking",
            type=CameraType.RTSP,
            source="rtsp://admin:password@192.168.1.100:554/stream1",
            fps=15,
            quality=StreamQuality.HIGH,
            location="Entrée principale",
            tags=["parking", "entrance", "security"]
        ),
        CameraConfig(
            camera_id="cam2",
            name="Caméra Zone A",
            type=CameraType.RTSP,
            source="rtsp://192.168.1.101:554/stream",
            username="admin",
            password="password123",
            fps=10,
            quality=StreamQuality.MEDIUM,
            location="Zone A - Places handicapées",
            tags=["parking", "zone_a", "disabled"]
        ),
        CameraConfig(
            camera_id="cam3",
            name="Webcam Surveillance",
            type=CameraType.WEBCAM,
            source="0",  # Première webcam
            fps=20,
            quality=StreamQuality.LOW,
            location="Bureau sécurité",
            tags=["indoor", "security", "office"]
        ),
        CameraConfig(
            camera_id="cam4",
            name="Vidéo Test",
            type=CameraType.FILE,
            source="test_video.mp4",
            fps=25,
            quality=StreamQuality.ORIGINAL,
            tags=["test", "demo"]
        )
    ]

def test_camera_manager():
    """Test du gestionnaire de caméras"""
    print("📹 TEST DU CAMERA MANAGER")
    print("=" * 60)
    
    try:
        # Créer le gestionnaire
        manager = CameraManager(max_workers=2, enable_api=False)
        
        # Ajouter des caméras de test
        test_cameras = create_test_cameras()
        
        print(f"\n➕ Ajout de {len(test_cameras)} caméras...")
        for config in test_cameras:
            success = manager.add_camera(config, auto_connect=False)
            status = "✅" if success else "❌"
            print(f"  {status} {config.name} ({config.type.value})")
        
        # Démarrer le monitoring
        manager.start_monitoring(interval=2.0)
        
        # Attendre un peu
        print("\n⏳ Attente connexions...")
        time.sleep(3)
        
        # Vérifier les statuts
        print("\n📊 Statuts des caméras:")
        statuses = manager.get_all_status()
        for cam_id, status in statuses.items():
            icon = "🟢" if status.status == CameraStatus.CONNECTED else \
                   "🔴" if status.status == CameraStatus.ERROR else \
                   "🟡"
            
            print(f"  {icon} {cam_id}: {status.status.value} "
                  f"(FPS: {status.fps:.1f}, Erreurs: {status.error_count})")
        
        # Tester la récupération d'une frame
        print("\n🎬 Test récupération frame...")
        if test_cameras:
            test_cam_id = test_cameras[0].camera_id
            frame = manager.get_frame(test_cam_id, timeout=2.0)
            
            if frame is not None:
                print(f"  ✅ Frame récupérée: {frame.shape[1]}x{frame.shape[0]}")
                
                # Sauvegarder pour vérification
                cv2.imwrite("test_camera_frame.jpg", frame)
                print("  💾 Frame sauvegardée: test_camera_frame.jpg")
            else:
                print(f"  ❌ Aucune frame disponible")
        
        # Générer un rapport
        print("\n📈 Rapport de métriques:")
        report = manager.get_metrics_report()
        print(f"  Caméras: {report['cameras']['connected']}/{report['cameras']['total']} connectées")
        print(f"  FPS moyen: {report['performance']['average_fps']:.1f}")
        print(f"  Bande passante: {report['performance']['total_bandwidth_kbps']:.1f} kbps")
        
        # Tester la sauvegarde/chargement
        print("\n💾 Test sauvegarde configuration...")
        manager.save_configuration("test_cameras.json")
        print("  ✅ Configuration sauvegardée: test_cameras.json")
        
        # Ajouter un callback de test
        def test_callback(frame_data: FrameData):
            print(f"  📡 Callback: Frame {frame_data.frame_id} de {frame_data.camera_id}")
        
        manager.add_frame_callback(test_callback)
        
        # Attendre un peu pour voir les callbacks
        print("\n🔄 Attente callbacks (5s)...")
        time.sleep(5)
        
        # Arrêt propre
        print("\n🛑 Arrêt du gestionnaire...")
        manager.shutdown()
        
        print("\n✅ Test terminé avec succès")
        
    except Exception as e:
        print(f"❌ Erreur lors du test: {e}")
        import traceback
        traceback.print_exc()

# -------------------------------------------------------------------
# API REST simplifiée
# -------------------------------------------------------------------

class CameraAPI:
    """API REST simplifiée pour le contrôle des caméras"""
    
    def __init__(self, camera_manager: CameraManager, host: str = "0.0.0.0", port: int = 8080):
        self.manager = camera_manager
        self.host = host
        self.port = port
        self.logger = get_logger("camera_api")
        
        # Routes disponibles
        self.routes = {
            "GET /api/cameras": self.get_cameras,
            "GET /api/cameras/{id}": self.get_camera,
            "GET /api/cameras/{id}/frame": self.get_camera_frame,
            "GET /api/status": self.get_status,
            "POST /api/cameras": self.add_camera,
            "DELETE /api/cameras/{id}": self.delete_camera,
            "POST /api/cameras/{id}/connect": self.connect_camera,
            "POST /api/cameras/{id}/disconnect": self.disconnect_camera
        }
    
    def start(self):
        """Démarre le serveur API (simplifié - à implémenter avec Flask/FastAPI)"""
        self.logger.info(f"API démarrée sur http://{self.host}:{self.port}")
        # Ici on intégrerait un vrai serveur web
        # Pour l'instant, juste un placeholder
    
    def get_cameras(self) -> Dict[str, Any]:
        """Retourne la liste des caméras"""
        statuses = self.manager.get_all_status()
        return {
            "cameras": [s.to_dict() for s in statuses.values()],
            "count": len(statuses),
            "timestamp": time.time()
        }
    
    def get_camera(self, camera_id: str) -> Optional[Dict[str, Any]]:
        """Retourne les infos d'une caméra spécifique"""
        status = self.manager.get_camera_status(camera_id)
        if status:
            return status.to_dict()
        return None
    
    def get_camera_frame(self, camera_id: str) -> Optional[Dict[str, Any]]:
        """Récupère une frame d'une caméra (base64 encodée)"""
        frame = self.manager.get_frame(camera_id)
        if frame is not None:
            # Encoder en base64 pour l'API
            _, buffer = cv2.imencode('.jpg', frame)
            frame_base64 = base64.b64encode(buffer).decode('utf-8')
            
            return {
                "camera_id": camera_id,
                "frame": frame_base64,
                "timestamp": time.time(),
                "format": "jpg",
                "resolution": f"{frame.shape[1]}x{frame.shape[0]}"
            }
        return None
    
    def get_status(self) -> Dict[str, Any]:
        """Retourne le statut global"""
        return self.manager.get_metrics_report()
    
    def add_camera(self, config_data: Dict[str, Any]) -> Dict[str, Any]:
        """Ajoute une nouvelle caméra"""
        try:
            config = CameraConfig.from_dict(config_data)
            success = self.manager.add_camera(config)
            
            return {
                "success": success,
                "camera_id": config.camera_id,
                "message": "Caméra ajoutée" if success else "Échec ajout caméra"
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }
    
    def delete_camera(self, camera_id: str) -> Dict[str, Any]:
        """Supprime une caméra"""
        success = self.manager.remove_camera(camera_id)
        return {
            "success": success,
            "message": "Caméra supprimée" if success else "Caméra non trouvée"
        }
    
    def connect_camera(self, camera_id: str) -> Dict[str, Any]:
        """Connecte une caméra"""
        success = self.manager.connect_camera(camera_id)
        return {
            "success": success,
            "message": "Caméra connectée" if success else "Échec connexion"
        }
    
    def disconnect_camera(self, camera_id: str) -> Dict[str, Any]:
        """Déconnecte une caméra"""
        self.manager.disconnect_camera(camera_id)
        return {
            "success": True,
            "message": "Caméra déconnectée"
        }

# -------------------------------------------------------------------
# Point d'entrée principal
# -------------------------------------------------------------------

if __name__ == "__main__":
    test_camera_manager()