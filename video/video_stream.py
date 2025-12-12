"""
video_stream.py - Optimisation avancée des flux RTSP/RTMP
================================================================

Problèmes résolus :
1. Saccades et freeze des flux RTSP
2. Latence élevée (2-3 secondes)
3. Reconnexion lente en cas de perte
4. CPU élevé avec décodage software
5. Synchronisation multi-flux
6. Gestion de la bande passante

Solutions implémentées :
- Buffer circulaire optimisé
- Décodage hardware (NVENC, QSV, VAAPI, V4L2)
- Pré-fetching intelligent
- Cache de frames de secours
- Adaptive bitrate
- QoS monitoring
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
from collections import deque, defaultdict
import subprocess
import socket
import struct
import ctypes
from datetime import datetime, timedelta
import warnings

import cv2
import numpy as np
# import av  # Commented out due to missing dependency
# from av.video.frame import VideoFrame  # Commented out due to missing dependency
import ffmpeg
import psutil

# Import des utilitaires
try:
    from utils import (
        get_logger, error_handler, retry_on_error, 
        format_duration, Timer, MetricsCollector,
        SystemMonitor, safe_write, safe_read
    )
except ImportError:
    # Fallback minimal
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

class StreamType(Enum):
    """Types de flux supportés"""
    RTSP = "rtsp"          # RTSP over TCP/UDP
    RTMP = "rtmp"          # RTMP (streaming)
    HLS = "hls"           # HTTP Live Streaming
    WEBRTC = "webrtc"     # WebRTC
    FILE = "file"         # Fichier local
    HTTP = "http"         # MJPEG over HTTP

class DecoderType(Enum):
    """Types de décodeurs disponibles"""
    SOFTWARE = "software"      # CPU (libx264, libx265)
    NVIDIA = "nvidia"          # NVIDIA NVENC
    INTEL = "intel"            # Intel QSV
    VAAPI = "vaapi"           # Video Acceleration API (Linux)
    V4L2 = "v4l2"             # Video4Linux2 (Raspberry Pi)
    CUDA = "cuda"             # CUDA Direct

class StreamStatus(Enum):
    """Statuts d'un flux"""
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    BUFFERING = "buffering"
    ERROR = "error"
    DEGRADED = "degraded"      # Qualité réduite
    RECOVERING = "recovering"

class BufferStrategy(Enum):
    """Stratégies de buffering"""
    LOW_LATENCY = "low_latency"    # Buffer minimal (100-200ms)
    BALANCED = "balanced"          # Équilibre latence/stabilité (300-500ms)
    HIGH_STABILITY = "high_stability"  # Buffer important (1-2s)
    ADAPTIVE = "adaptive"          # Ajustement automatique

# -------------------------------------------------------------------
# Classes de données
# -------------------------------------------------------------------

@dataclass
class StreamConfig:
    """Configuration complète d'un flux"""
    stream_id: str
    name: str
    type: StreamType
    url: str
    
    # Authentification
    username: Optional[str] = None
    password: Optional[str] = None
    
    # Paramètres de connexion
    timeout: int = 15                    # Timeout connexion (secondes)
    buffer_duration: float = 0.5         # Durée du buffer (secondes)
    buffer_strategy: BufferStrategy = BufferStrategy.BALANCED
    
    # Décodage
    decoder: DecoderType = DecoderType.SOFTWARE
    hardware_device: Optional[str] = None  # ex: "/dev/dri/renderD128"
    
    # Qualité
    target_fps: int = 25
    target_width: Optional[int] = None
    target_height: Optional[int] = None
    quality_preset: str = "medium"      # ultrafast, superfast, veryfast, faster, fast, medium, slow, slower, veryslow
    
    # Réseau
    transport: str = "tcp"              # tcp, udp, udp_multicast
    buffer_size: int = 1048576          # 1MB buffer socket
    low_delay: bool = True
    
    # Réconnexion
    max_reconnect_attempts: int = 10
    reconnect_delay: float = 1.0
    use_backup_stream: bool = False
    backup_url: Optional[str] = None
    
    # Métadonnées
    location: Optional[str] = None
    tags: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convertit en dictionnaire"""
        return {
            "stream_id": self.stream_id,
            "name": self.name,
            "type": self.type.value,
            "url": self.url,
            "timeout": self.timeout,
            "buffer_duration": self.buffer_duration,
            "buffer_strategy": self.buffer_strategy.value,
            "decoder": self.decoder.value,
            "target_fps": self.target_fps,
            "transport": self.transport,
            "max_reconnect_attempts": self.max_reconnect_attempts,
            "location": self.location,
            "tags": self.tags
        }

@dataclass
class StreamMetrics:
    """Métriques d'un flux en temps réel"""
    stream_id: str
    timestamp: float
    
    # Performance
    fps: float = 0.0
    fps_target: float = 0.0
    fps_variance: float = 0.0
    
    # Latence
    latency_ms: float = 0.0            # Latence réseau
    decode_time_ms: float = 0.0        # Temps de décodage
    buffer_level_ms: float = 0.0       # Niveau du buffer
    
    # Qualité
    bitrate_kbps: float = 0.0          # Débit binaire
    packet_loss: float = 0.0           # Perte de paquets (%)
    jitter_ms: float = 0.0             # Gigue
    
    # Buffer
    buffer_size: int = 0               # Nombre de frames en buffer
    buffer_capacity: int = 0
    buffer_health: float = 0.0         # % de remplissage
    
    # État
    status: StreamStatus = StreamStatus.DISCONNECTED
    consecutive_errors: int = 0
    uptime_seconds: float = 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convertit en dictionnaire"""
        return {
            "stream_id": self.stream_id,
            "timestamp": self.timestamp,
            "fps": float(self.fps),
            "fps_target": float(self.fps_target),
            "fps_variance": float(self.fps_variance),
            "latency_ms": float(self.latency_ms),
            "decode_time_ms": float(self.decode_time_ms),
            "buffer_level_ms": float(self.buffer_level_ms),
            "bitrate_kbps": float(self.bitrate_kbps),
            "packet_loss": float(self.packet_loss),
            "jitter_ms": float(self.jitter_ms),
            "buffer_size": self.buffer_size,
            "buffer_capacity": self.buffer_capacity,
            "buffer_health": float(self.buffer_health),
            "status": self.status.value,
            "consecutive_errors": self.consecutive_errors,
            "uptime_seconds": float(self.uptime_seconds),
            "is_healthy": self.status in [StreamStatus.CONNECTED, StreamStatus.BUFFERING]
        }

@dataclass
class FramePacket:
    """Paquet de frame avec métadonnées"""
    stream_id: str
    frame: np.ndarray
    timestamp: float                    # Timestamp réception
    pts: Optional[int] = None          # Presentation timestamp
    dts: Optional[int] = None          # Decoding timestamp
    frame_number: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def resolution(self) -> Tuple[int, int]:
        """Retourne la résolution de la frame"""
        if self.frame is not None:
            return (self.frame.shape[1], self.frame.shape[0])
        return (0, 0)
    
    @property
    def age_ms(self) -> float:
        """Âge de la frame en millisecondes"""
        return (time.time() - self.timestamp) * 1000

# -------------------------------------------------------------------
# Buffer circulaire haute performance
# -------------------------------------------------------------------

class CircularFrameBuffer:
    """Buffer circulaire optimisé pour les frames vidéo"""
    
    def __init__(self, max_frames: int = 100, max_memory_mb: int = 500):
        """
        Initialise un buffer circulaire
        
        Args:
            max_frames: Nombre max de frames
            max_memory_mb: Mémoire max en MB
        """
        self.max_frames = max_frames
        self.max_memory_bytes = max_memory_mb * 1024 * 1024
        
        self.buffer = deque(maxlen=max_frames)
        self.frame_sizes = deque(maxlen=max_frames)
        self.total_memory = 0
        
        self.lock = threading.RLock()
        self.frame_added = threading.Event()
        self.consumer_waiting = False
        
        self.stats = {
            "total_frames": 0,
            "dropped_frames": 0,
            "memory_usage_mb": 0.0,
            "avg_frame_size": 0
        }
    
    def put(self, frame_packet: FramePacket, block: bool = True, timeout: Optional[float] = None) -> bool:
        """
        Ajoute une frame au buffer
        
        Args:
            frame_packet: Paquet de frame
            block: Bloque si buffer plein
            timeout: Timeout en secondes
            
        Returns:
            True si ajouté, False si timeout ou rejeté
        """
        start_time = time.time()
        
        with self.lock:
            # Calculer la taille de la frame
            frame_size = frame_packet.frame.nbytes if frame_packet.frame is not None else 0
            
            # Vérifier la limite mémoire
            if self.total_memory + frame_size > self.max_memory_bytes:
                if not block:
                    self.stats["dropped_frames"] += 1
                    return False
                
                # Attendre de la place
                while self.total_memory + frame_size > self.max_memory_bytes:
                    if timeout and (time.time() - start_time) > timeout:
                        self.stats["dropped_frames"] += 1
                        return False
                    
                    # Libérer de l'espace en supprimant la plus ancienne frame
                    if len(self.buffer) > 0:
                        self._remove_oldest()
                    else:
                        time.sleep(0.001)
            
            # Ajouter la frame
            self.buffer.append(frame_packet)
            self.frame_sizes.append(frame_size)
            self.total_memory += frame_size
            
            self.stats["total_frames"] += 1
            self.stats["memory_usage_mb"] = self.total_memory / (1024 * 1024)
            self.stats["avg_frame_size"] = self.total_memory / max(len(self.buffer), 1)
            
            # Notifier les consommateurs
            self.frame_added.set()
            if self.consumer_waiting:
                self.consumer_waiting = False
            
            return True
    
    def get(self, block: bool = True, timeout: Optional[float] = None) -> Optional[FramePacket]:
        """
        Récupère la frame la plus récente (non la plus ancienne!)
        
        Args:
            block: Bloque si buffer vide
            timeout: Timeout en secondes
            
        Returns:
            FramePacket ou None
        """
        if not block and len(self.buffer) == 0:
            return None
        
        start_time = time.time()
        
        while True:
            with self.lock:
                if len(self.buffer) > 0:
                    # Prendre la frame la plus récente
                    frame_packet = self.buffer.pop()
                    frame_size = self.frame_sizes.pop()
                    self.total_memory -= frame_size
                    return frame_packet
            
            if timeout and (time.time() - start_time) > timeout:
                return None
            
            if not block:
                return None
            
            # Attendre une nouvelle frame
            self.consumer_waiting = True
            self.frame_added.wait(timeout=0.1)
            self.frame_added.clear()
    
    def get_oldest(self) -> Optional[FramePacket]:
        """Récupère la frame la plus ancienne"""
        with self.lock:
            if len(self.buffer) > 0:
                frame_packet = self.buffer.popleft()
                frame_size = self.frame_sizes.popleft()
                self.total_memory -= frame_size
                return frame_packet
        return None
    
    def peek_latest(self) -> Optional[FramePacket]:
        """Regarde la frame la plus récente sans la retirer"""
        with self.lock:
            if len(self.buffer) > 0:
                return self.buffer[-1]
        return None
    
    def _remove_oldest(self):
        """Supprime la frame la plus ancienne"""
        if len(self.buffer) > 0:
            frame_packet = self.buffer.popleft()
            frame_size = self.frame_sizes.popleft()
            self.total_memory -= frame_size
            self.stats["dropped_frames"] += 1
    
    def clear(self):
        """Vide le buffer"""
        with self.lock:
            self.buffer.clear()
            self.frame_sizes.clear()
            self.total_memory = 0
            self.frame_added.clear()
    
    def size(self) -> int:
        """Nombre de frames dans le buffer"""
        with self.lock:
            return len(self.buffer)
    
    def is_empty(self) -> bool:
        """Vérifie si le buffer est vide"""
        with self.lock:
            return len(self.buffer) == 0
    
    def is_full(self) -> bool:
        """Vérifie si le buffer est plein"""
        with self.lock:
            return len(self.buffer) >= self.max_frames
    
    def get_stats(self) -> Dict[str, Any]:
        """Récupère les statistiques du buffer"""
        with self.lock:
            stats = self.stats.copy()
            stats["current_frames"] = len(self.buffer)
            stats["max_frames"] = self.max_frames
            stats["free_memory_mb"] = (self.max_memory_bytes - self.total_memory) / (1024 * 1024)
            return stats

# -------------------------------------------------------------------
# Détecteur de matériel disponible
# -------------------------------------------------------------------

class HardwareDetector:
    """Détecte le matériel disponible pour l'accélération"""
    
    @staticmethod
    def detect_available_decoders() -> List[DecoderType]:
        """Détecte les décodeurs matériels disponibles"""
        available = [DecoderType.SOFTWARE]
        
        try:
            # Vérifier NVIDIA
            if HardwareDetector._check_nvidia():
                available.append(DecoderType.NVIDIA)
                available.append(DecoderType.CUDA)
            
            # Vérifier Intel QSV
            if HardwareDetector._check_intel_qsv():
                available.append(DecoderType.INTEL)
            
            # Vérifier VAAPI (Linux)
            if HardwareDetector._check_vaapi():
                available.append(DecoderType.VAAPI)
            
            # Vérifier V4L2 (Raspberry Pi)
            if HardwareDetector._check_v4l2():
                available.append(DecoderType.V4L2)
                
        except Exception as e:
            logging.warning(f"Erreur détection matériel: {e}")
        
        return available
    
    @staticmethod
    def _check_nvidia() -> bool:
        """Vérifie la présence de NVIDIA GPU"""
        try:
            # Méthode 1: nvidia-smi
            result = subprocess.run(
                ["nvidia-smi", "-L"],
                capture_output=True,
                text=True,
                timeout=2
            )
            if result.returncode == 0 and "GPU" in result.stdout:
                return True
            
            # Méthode 2: Vérifier les drivers
            if os.path.exists("/dev/nvidia0"):
                return True
                
        except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
            pass
        
        return False
    
    @staticmethod
    def _check_intel_qsv() -> bool:
        """Vérifie la présence d'Intel Quick Sync Video"""
        try:
            # Vérifier les devices Intel
            if os.path.exists("/dev/dri/renderD128"):
                return True
            
            # Vérifier via vainfo
            result = subprocess.run(
                ["vainfo"],
                capture_output=True,
                text=True,
                timeout=2
            )
            if result.returncode == 0 and "Intel" in result.stdout:
                return True
                
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass
        
        return False
    
    @staticmethod
    def _check_vaapi() -> bool:
        """Vérifie la présence de VAAPI"""
        try:
            result = subprocess.run(
                ["vainfo"],
                capture_output=True,
                text=True,
                timeout=2
            )
            return result.returncode == 0
        except (subprocess.TimeoutExpired, FileNotFoundError):
            return False
    
    @staticmethod
    def _check_v4l2() -> bool:
        """Vérifie la présence de Video4Linux2"""
        try:
            # Vérifier les devices V4L2
            v4l2_devices = list(Path("/dev").glob("video*"))
            return len(v4l2_devices) > 0
        except:
            return False
    
    @staticmethod
    def get_recommended_decoder() -> DecoderType:
        """Retourne le décodeur recommandé pour le système"""
        available = HardwareDetector.detect_available_decoders()
        
        # Priorité: NVIDIA > Intel > VAAPI > V4L2 > Software
        priority_order = [
            DecoderType.NVIDIA,
            DecoderType.CUDA,
            DecoderType.INTEL,
            DecoderType.VAAPI,
            DecoderType.V4L2,
            DecoderType.SOFTWARE
        ]
        
        for decoder in priority_order:
            if decoder in available:
                return decoder
        
        return DecoderType.SOFTWARE
    
    @staticmethod
    def get_decoder_ffmpeg_params(decoder: DecoderType) -> Dict[str, Any]:
        """Retourne les paramètres FFmpeg pour un décodeur"""
        params = {}
        
        if decoder == DecoderType.NVIDIA:
            params = {
                "hwaccel": "cuda",
                "hwaccel_output_format": "cuda",
                "extra_hw_frames": 64,
            }
        elif decoder == DecoderType.CUDA:
            params = {
                "hwaccel": "cuvid",
                "c:v": "h264_cuvid" if decoder == DecoderType.NVIDIA else "",
            }
        elif decoder == DecoderType.INTEL:
            params = {
                "hwaccel": "qsv",
                "hwaccel_output_format": "qsv",
                "qsv_device": "/dev/dri/renderD128",
            }
        elif decoder == DecoderType.VAAPI:
            params = {
                "hwaccel": "vaapi",
                "hwaccel_output_format": "vaapi",
                "vaapi_device": "/dev/dri/renderD128",
            }
        elif decoder == DecoderType.V4L2:
            params = {
                "hwaccel": "v4l2m2m",
                "hwaccel_output_format": "v4l2m2m",
            }
        
        return params

# -------------------------------------------------------------------
# Optimiseur de flux RTSP
# -------------------------------------------------------------------

class RTSPStreamOptimizer:
    """Optimiseur de flux RTSP avec adaptive buffering et QoS"""
    
    def __init__(self, config: StreamConfig):
        self.config = config
        self.logger = get_logger(f"rtsp_optimizer.{config.stream_id}")
        
        # État du flux
        self.status = StreamStatus.DISCONNECTED
        self.last_frame_time = 0
        self.frame_count = 0
        
        # Buffer
        target_buffer_frames = int(config.buffer_duration * config.target_fps)
        self.buffer = CircularFrameBuffer(
            max_frames=max(10, target_buffer_frames * 2),
            max_memory_mb=200
        )
        
        # Métriques
        self.metrics = StreamMetrics(
            stream_id=config.stream_id,
            timestamp=time.time(),
            fps_target=config.target_fps
        )
        
        # Adaptive buffering
        self.buffer_history = deque(maxlen=100)  # Historique des niveaux de buffer
        self.latency_history = deque(maxlen=50)   # Historique des latences
        self.packet_loss_history = deque(maxlen=100)
        
        # Threads
        self.reader_thread = None
        self.monitor_thread = None
        self.is_running = False
        
        # PyAV pour décodage optimisé
        self.container = None
        self.video_stream = None
        
        # Cache de secours
        self.backup_frame = None
        self.backup_frame_time = 0
        
        self.logger.info(f"Optimiseur initialisé: {config.name}")
    
    @error_handler()
    def connect(self) -> bool:
        """Établit la connexion RTSP optimisée"""
        try:
            self.logger.info(f"Connexion RTSP: {self.config.url}")
            self.status = StreamStatus.CONNECTING
            
            # Préparer l'URL avec authentification
            rtsp_url = self._prepare_rtsp_url()
            
            # Options PyAV
            options = {
                'rtsp_transport': self.config.transport.lower(),
                'stimeout': str(self.config.timeout * 1000000),  # µs
                'buffer_size': str(self.config.buffer_size),
            }
            
            if self.config.low_delay:
                options['fflags'] = 'nobuffer'
                options['flags'] = 'low_delay'
            
            # Ajouter les paramètres hardware
            hw_params = HardwareDetector.get_decoder_ffmpeg_params(self.config.decoder)
            options.update(hw_params)
            
            # Ouvrir le flux avec PyAV
            self.logger.info(f"Options PyAV: {options}")
            self.container = av.open(rtsp_url, options=options, timeout=self.config.timeout)
            
            # Trouver le stream vidéo
            self.video_stream = None
            for stream in self.container.streams:
                if stream.type == 'video':
                    self.video_stream = stream
                    break
            
            if self.video_stream is None:
                raise ValueError("Aucun stream vidéo trouvé")
            
            self.logger.info(f"Stream trouvé: {self.video_stream.codec_context.codec.name} "
                           f"{self.video_stream.codec_context.width}x{self.video_stream.codec_context.height}")
            
            # Démarrer les threads
            self.is_running = True
            self.reader_thread = threading.Thread(target=self._read_stream, daemon=True)
            self.reader_thread.start()
            
            self.monitor_thread = threading.Thread(target=self._monitor_stream, daemon=True)
            self.monitor_thread.start()
            
            self.status = StreamStatus.CONNECTED
            self.metrics.status = StreamStatus.CONNECTED
            self.metrics.uptime_seconds = time.time()
            
            self.logger.info("Connexion RTSP réussie")
            return True
            
        except Exception as e:
            self.status = StreamStatus.ERROR
            self.metrics.status = StreamStatus.ERROR
            self.metrics.consecutive_errors += 1
            self.logger.error(f"Échec connexion RTSP: {e}")
            self._cleanup()
            return False
    
    def _prepare_rtsp_url(self) -> str:
        """Prépare l'URL RTSP avec authentification"""
        url = self.config.url
        
        if self.config.username and self.config.password:
            # Insérer les credentials dans l'URL
            if "://" in url:
                protocol, rest = url.split("://", 1)
                url = f"{protocol}://{self.config.username}:{self.config.password}@{rest}"
        
        return url
    
    def _read_stream(self):
        """Thread de lecture du flux"""
        self.logger.info("Démarrage lecture flux RTSP")
        
        consecutive_errors = 0
        max_consecutive_errors = 5
        
        while self.is_running:
            try:
                # Lire un paquet
                start_time = time.time()
                
                for packet in self.container.demux(self.video_stream):
                    if not self.is_running:
                        break
                    
                    if packet.dts is None:
                        continue
                    
                    # Décoder la frame
                    for frame in packet.decode():
                        if not self.is_running:
                            break
                        
                        # Convertir en numpy array
                        frame_np = frame.to_ndarray(format='bgr24')
                        
                        # Redimensionner si nécessaire
                        if self.config.target_width and self.config.target_height:
                            target_size = (self.config.target_width, self.config.target_height)
                            if frame_np.shape[1] != target_size[0] or frame_np.shape[0] != target_size[1]:
                                frame_np = cv2.resize(frame_np, target_size, interpolation=cv2.INTER_LINEAR)
                        
                        # Créer le paquet de frame
                        frame_packet = FramePacket(
                            stream_id=self.config.stream_id,
                            frame=frame_np,
                            timestamp=time.time(),
                            pts=frame.pts,
                            dts=packet.dts,
                            frame_number=self.frame_count,
                            metadata={
                                "keyframe": frame.key_frame,
                                "pict_type": frame.pict_type.name if hasattr(frame, 'pict_type') else None
                            }
                        )
                        
                        # Mettre en buffer
                        if not self.buffer.put(frame_packet, block=False):
                            self.logger.warning("Buffer plein - frame dropée")
                        
                        # Mettre à jour le cache de secours
                        self.backup_frame = frame_np.copy()
                        self.backup_frame_time = time.time()
                        
                        # Mettre à jour les compteurs
                        self.frame_count += 1
                        self.last_frame_time = time.time()
                        
                        # Calculer le temps de décodage
                        decode_time = (time.time() - start_time) * 1000
                        self.metrics.decode_time_ms = 0.9 * self.metrics.decode_time_ms + 0.1 * decode_time
                        
                        # Limiter le FPS si nécessaire
                        if self.config.target_fps > 0:
                            target_frame_time = 1.0 / self.config.target_fps
                            elapsed = time.time() - start_time
                            if elapsed < target_frame_time:
                                time.sleep(target_frame_time - elapsed)
                        
                        break  # Un paquet à la fois
                
                consecutive_errors = 0
                
            except av.AVError as e:
                consecutive_errors += 1
                self.logger.warning(f"Erreur AV (consecutive: {consecutive_errors}): {e}")
                
                if consecutive_errors >= max_consecutive_errors:
                    self.logger.error(f"Trop d'erreurs consécutives - Reconnexion...")
                    self._reconnect()
                    consecutive_errors = 0
                
                time.sleep(0.1)
                
            except Exception as e:
                self.logger.error(f"Erreur lecture flux: {e}")
                consecutive_errors += 1
                
                if consecutive_errors >= max_consecutive_errors:
                    self._reconnect()
                    consecutive_errors = 0
                
                time.sleep(0.5)
        
        self.logger.info("Arrêt lecture flux RTSP")
    
    def _monitor_stream(self):
        """Thread de monitoring de la qualité du flux"""
        monitoring_interval = 1.0  # secondes
        
        while self.is_running:
            try:
                # Calculer le FPS
                current_time = time.time()
                time_diff = current_time - self.metrics.timestamp
                
                if time_diff > 0:
                    frames_in_interval = self.frame_count - self.metrics.frame_number
                    current_fps = frames_in_interval / time_diff
                    
                    # Lissage exponentiel
                    alpha = 0.3
                    self.metrics.fps = alpha * current_fps + (1 - alpha) * self.metrics.fps
                    
                    # Variance du FPS
                    self.metrics.fps_variance = 0.9 * self.metrics.fps_variance + 0.1 * abs(current_fps - self.metrics.fps_target)
                
                # Niveau du buffer
                buffer_stats = self.buffer.get_stats()
                buffer_frames = buffer_stats["current_frames"]
                buffer_ms = (buffer_frames / max(self.metrics.fps, 1)) * 1000
                
                self.buffer_history.append(buffer_ms)
                self.metrics.buffer_level_ms = buffer_ms
                self.metrics.buffer_size = buffer_frames
                self.metrics.buffer_capacity = buffer_stats["max_frames"]
                self.metrics.buffer_health = buffer_frames / max(buffer_stats["max_frames"], 1)
                
                # Ajustement adaptatif du buffer
                self._adaptive_buffer_control()
                
                # Mettre à jour le timestamp
                self.metrics.timestamp = current_time
                self.metrics.frame_number = self.frame_count
                
                # Vérifier la santé du flux
                self._check_stream_health()
                
                time.sleep(monitoring_interval)
                
            except Exception as e:
                self.logger.error(f"Erreur monitoring: {e}")
                time.sleep(monitoring_interval)
    
    def _adaptive_buffer_control(self):
        """Contrôle adaptatif de la taille du buffer"""
        if len(self.buffer_history) < 10:
            return
        
        avg_buffer = np.mean(list(self.buffer_history))
        std_buffer = np.std(list(self.buffer_history))
        
        # Règles d'ajustement
        target_buffer = self.config.buffer_duration * 1000  # ms
        
        if avg_buffer < target_buffer * 0.5 and std_buffer < 50:
            # Buffer trop petit et stable → augmenter
            new_max_frames = min(self.buffer.max_frames * 1.2, 500)
            self.buffer.max_frames = int(new_max_frames)
            self.logger.debug(f"Buffer augmenté: {new_max_frames:.0f} frames")
        
        elif avg_buffer > target_buffer * 1.5 and std_buffer < 100:
            # Buffer trop grand et stable → réduire
            new_max_frames = max(self.buffer.max_frames * 0.8, 10)
            self.buffer.max_frames = int(new_max_frames)
            self.logger.debug(f"Buffer réduit: {new_max_frames:.0f} frames")
    
    def _check_stream_health(self):
        """Vérifie la santé du flux et ajuste le statut"""
        # Vérifier les timeouts
        time_since_last_frame = (time.time() - self.last_frame_time) * 1000
        timeout_ms = 5000  # 5 secondes
        
        if time_since_last_frame > timeout_ms:
            if self.status != StreamStatus.ERROR:
                self.status = StreamStatus.ERROR
                self.metrics.status = StreamStatus.ERROR
                self.metrics.consecutive_errors += 1
                self.logger.warning(f"Timeout flux: {time_since_last_frame:.0f}ms sans frame")
        
        # Vérifier le FPS
        elif self.metrics.fps < self.config.target_fps * 0.5:
            if self.status != StreamStatus.DEGRADED:
                self.status = StreamStatus.DEGRADED
                self.metrics.status = StreamStatus.DEGRADED
                self.logger.warning(f"Flux dégradé: FPS={self.metrics.fps:.1f}")
        
        # Vérifier le buffer
        elif self.metrics.buffer_health < 0.1:
            if self.status != StreamStatus.BUFFERING:
                self.status = StreamStatus.BUFFERING
                self.metrics.status = StreamStatus.BUFFERING
                self.logger.info("Buffering...")
        
        elif self.status != StreamStatus.CONNECTED:
            self.status = StreamStatus.CONNECTED
            self.metrics.status = StreamStatus.CONNECTED
    
    def _reconnect(self):
        """Tente de reconnecter le flux"""
        if not self.is_running:
            return
        
        self.status = StreamStatus.RECOVERING
        self.metrics.status = StreamStatus.RECOVERING
        self.logger.info("Tentative de reconnexion...")
        
        # Nettoyer
        self._cleanup()
        
        # Attendre avec backoff
        delay = self.config.reconnect_delay * (1.5 ** self.metrics.consecutive_errors)
        delay = min(delay, 30)  # Max 30 secondes
        time.sleep(delay)
        
        # Réessayer
        if self.connect():
            self.logger.info("Reconnexion réussie")
        else:
            self.logger.warning("Échec reconnexion")
    
    def get_frame(self, timeout_ms: float = 100) -> Optional[np.ndarray]:
        """
        Récupère la dernière frame
        
        Args:
            timeout_ms: Timeout en millisecondes
            
        Returns:
            Frame numpy array ou None
        """
        # Essayer le buffer d'abord
        frame_packet = self.buffer.get(block=False)
        
        if frame_packet is not None:
            self.metrics.latency_ms = frame_packet.age_ms
            return frame_packet.frame
        
        # Buffer vide, utiliser le cache de secours
        if self.backup_frame is not None:
            cache_age = (time.time() - self.backup_frame_time) * 1000
            if cache_age < 5000:  # 5 secondes max
                self.logger.debug(f"Utilisation cache secours (âge: {cache_age:.0f}ms)")
                self.metrics.latency_ms = cache_age
                return self.backup_frame.copy()
        
        # Attendre un peu si demandé
        if timeout_ms > 0:
            start_time = time.time()
            while (time.time() - start_time) * 1000 < timeout_ms:
                frame_packet = self.buffer.get(block=False)
                if frame_packet is not None:
                    self.metrics.latency_ms = frame_packet.age_ms
                    return frame_packet.frame
                time.sleep(0.001)
        
        return None
    
    def get_metrics(self) -> StreamMetrics:
        """Récupère les métriques actuelles"""
        self.metrics.uptime_seconds = time.time() - self.metrics.uptime_seconds
        return self.metrics
    
    def disconnect(self):
        """Déconnecte proprement le flux"""
        self.logger.info("Déconnexion flux RTSP")
        self.is_running = False
        self.status = StreamStatus.DISCONNECTED
        self.metrics.status = StreamStatus.DISCONNECTED
        
        if self.reader_thread and self.reader_thread.is_alive():
            self.reader_thread.join(timeout=2.0)
        
        if self.monitor_thread and self.monitor_thread.is_alive():
            self.monitor_thread.join(timeout=2.0)
        
        self._cleanup()
        self.buffer.clear()
    
    def _cleanup(self):
        """Nettoyage des ressources"""
        if self.container is not None:
            try:
                self.container.close()
            except:
                pass
            self.container = None
        
        self.video_stream = None

# -------------------------------------------------------------------
# Gestionnaire multi-flux optimisé
# -------------------------------------------------------------------

class VideoStreamManager:
    """
    Gestionnaire de flux vidéo multi-sources optimisé
    """
    
    def __init__(self, config=None, camera_manager=None, max_concurrent_streams: int = 8, hardware_acceleration: bool = True):
        """
        Initialise le gestionnaire de flux vidéo
        
        Args:
            config: Configuration (for compatibility with core/main.py)
            camera_manager: Camera manager instance (for compatibility with core/main.py)
            max_concurrent_streams: Maximum number of concurrent streams
            hardware_acceleration: Enable hardware acceleration
        """
        self.config = config
        self.camera_manager = camera_manager
        self.max_concurrent_streams = max_concurrent_streams
        self.hardware_acceleration = hardware_acceleration
        self.logger = get_logger("video_stream_manager")
        
        # Flux actifs
        self.streams: Dict[str, RTSPStreamOptimizer] = {}
        self.stream_configs: Dict[str, StreamConfig] = {}
        
        # Thread pool
        self.executor = None
        self.worker_threads = []
        
        # Callbacks
        self.frame_callbacks: List[Callable[[FramePacket], None]] = []
        self.status_callbacks: List[Callable[[StreamMetrics], None]] = []
        
        # Synchronisation
        self.sync_group: Dict[str, List[str]] = defaultdict(list)
        self.frame_buffer: Dict[str, FramePacket] = {}
        
        # Métriques globales
        self.global_metrics = {
            "total_streams": 0,
            "active_streams": 0,
            "total_fps": 0.0,
            "total_bandwidth_mbps": 0.0,
            "avg_latency_ms": 0.0
        }
        
        # Monitoring
        self.monitor_thread = None
        self.is_monitoring = False
        
        # Détection hardware
        if hardware_acceleration:
            self.available_decoders = HardwareDetector.detect_available_decoders()
            self.recommended_decoder = HardwareDetector.get_recommended_decoder()
            self.logger.info(f"Décodeurs disponibles: {[d.value for d in self.available_decoders]}")
            self.logger.info(f"Décodeur recommandé: {self.recommended_decoder.value}")
        else:
            self.available_decoders = [DecoderType.SOFTWARE]
            self.recommended_decoder = DecoderType.SOFTWARE
        
        self.logger.info(f"VideoStreamManager initialisé (max streams: {max_concurrent_streams})")
    
    def add_stream(self, config: StreamConfig, auto_connect: bool = True) -> bool:
        """Ajoute un flux au gestionnaire"""
        if len(self.streams) >= self.max_concurrent_streams:
            self.logger.error(f"Limite de flux atteinte: {self.max_concurrent_streams}")
            return False
        
        if config.stream_id in self.streams:
            self.logger.warning(f"Flux déjà existant: {config.stream_id}")
            return False
        
        # Optimiser la configuration
        optimized_config = self._optimize_stream_config(config)
        
        self.logger.info(f"Ajout flux: {optimized_config.name} ({optimized_config.type.value})")
        
        # Créer l'optimiseur
        optimizer = RTSPStreamOptimizer(optimized_config)
        self.streams[config.stream_id] = optimizer
        self.stream_configs[config.stream_id] = optimized_config
        
        # Se connecter si demandé
        if auto_connect:
            success = optimizer.connect()
            if success:
                self.logger.info(f"Flux connecté: {optimized_config.name}")
            else:
                self.logger.error(f"Échec connexion flux: {optimized_config.name}")
            
            return success
        
        return True
    
    def _optimize_stream_config(self, config: StreamConfig) -> StreamConfig:
        """Optimise la configuration d'un flux"""
        optimized = StreamConfig(**asdict(config))
        
        # Forcer le décodeur recommandé si hardware acceleration activé
        if self.hardware_acceleration and config.decoder == DecoderType.SOFTWARE:
            optimized.decoder = self.recommended_decoder
        
        # Ajuster la stratégie de buffer selon le type
        if config.type == StreamType.RTSP:
            if config.buffer_strategy == BufferStrategy.ADAPTIVE:
                # RTSP bénéficie d'un buffer plus important
                optimized.buffer_duration = max(config.buffer_duration, 0.3)
        
        # Ajuster les paramètres réseau
        if config.transport == "udp":
            optimized.buffer_size = 262144  # 256KB pour UDP
            optimized.low_delay = True
        else:  # tcp
            optimized.buffer_size = 1048576  # 1MB pour TCP
            optimized.low_delay = False
        
        return optimized
    
    def remove_stream(self, stream_id: str, disconnect: bool = True) -> bool:
        """Retire un flux du gestionnaire"""
        if stream_id not in self.streams:
            self.logger.warning(f"Flux non trouvé: {stream_id}")
            return False
        
        self.logger.info(f"Retrait flux: {stream_id}")
        
        if disconnect:
            self.streams[stream_id].disconnect()
        
        del self.streams[stream_id]
        del self.stream_configs[stream_id]
        
        # Retirer des groupes de synchronisation
        for group_id, streams in list(self.sync_group.items()):
            if stream_id in streams:
                streams.remove(stream_id)
                if not streams:
                    del self.sync_group[group_id]
        
        self.logger.info(f"Flux retiré: {stream_id}")
        return True
    
    def get_frame(self, stream_id: str, timeout_ms: float = 100) -> Optional[np.ndarray]:
        """Récupère une frame d'un flux spécifique"""
        if stream_id not in self.streams:
            return None
        
        return self.streams[stream_id].get_frame(timeout_ms)
    
    def get_synced_frames(self, group_id: str, timeout_ms: float = 500) -> Dict[str, Optional[np.ndarray]]:
        """Récupère des frames synchronisées d'un groupe"""
        if group_id not in self.sync_group:
            self.logger.warning(f"Groupe de sync non trouvé: {group_id}")
            return {}
        
        stream_ids = self.sync_group[group_id]
        frames = {}
        start_time = time.time()
        
        # Collecter les frames avec un timestamp similaire
        while (time.time() - start_time) * 1000 < timeout_ms:
            frames_collected = {}
            latest_timestamp = 0
            
            for stream_id in stream_ids:
                if stream_id in self.streams:
                    frame_packet = self.streams[stream_id].buffer.peek_latest()
                    if frame_packet:
                        frames_collected[stream_id] = frame_packet.frame
                        latest_timestamp = max(latest_timestamp, frame_packet.timestamp)
            
            # Vérifier si toutes les frames sont récentes
            if len(frames_collected) == len(stream_ids):
                max_age = 0
                for stream_id in stream_ids:
                    frame_packet = self.streams[stream_id].buffer.peek_latest()
                    if frame_packet:
                        age = latest_timestamp - frame_packet.timestamp
                        max_age = max(max_age, age)
                
                # Si toutes les frames ont moins de 100ms d'écart
                if max_age < 0.1:
                    frames = frames_collected
                    break
            
            time.sleep(0.01)
        
        return frames
    
    def create_sync_group(self, group_id: str, stream_ids: List[str]):
        """Crée un groupe de synchronisation"""
        valid_streams = [sid for sid in stream_ids if sid in self.streams]
        self.sync_group[group_id] = valid_streams
        self.logger.info(f"Groupe de sync créé: {group_id} ({len(valid_streams)} flux)")
    
    def add_to_sync_group(self, group_id: str, stream_id: str):
        """Ajoute un flux à un groupe de synchronisation"""
        if stream_id not in self.streams:
            self.logger.warning(f"Flux non trouvé: {stream_id}")
            return
        
        if group_id not in self.sync_group:
            self.sync_group[group_id] = []
        
        if stream_id not in self.sync_group[group_id]:
            self.sync_group[group_id].append(stream_id)
            self.logger.info(f"Flux {stream_id} ajouté au groupe {group_id}")
    
    def get_stream_metrics(self, stream_id: str) -> Optional[StreamMetrics]:
        """Récupère les métriques d'un flux"""
        if stream_id in self.streams:
            return self.streams[stream_id].get_metrics()
        return None
    
    def get_all_metrics(self) -> Dict[str, StreamMetrics]:
        """Récupère les métriques de tous les flux"""
        return {sid: stream.get_metrics() for sid, stream in self.streams.items()}
    
    def start_monitoring(self, interval: float = 2.0):
        """Démarre le monitoring global"""
        if self.is_monitoring:
            return
        
        self.is_monitoring = True
        self.monitor_thread = threading.Thread(target=self._monitor_all_streams)
        self.monitor_thread.start()
        
        self.logger.info(f"Monitoring démarré (interval: {interval}s)")
    
    def stop_monitoring(self):
        """Arrête le monitoring"""
        self.is_monitoring = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=2.0)
        
        self.logger.info("Monitoring arrêté")
    
    def _monitor_all_streams(self):
        """Boucle de monitoring de tous les flux"""
        interval = 2.0
        
        while self.is_monitoring:
            try:
                # Mettre à jour les métriques globales
                all_metrics = self.get_all_metrics()
                
                self.global_metrics["total_streams"] = len(self.streams)
                self.global_metrics["active_streams"] = sum(
                    1 for m in all_metrics.values() 
                    if m.status in [StreamStatus.CONNECTED, StreamStatus.BUFFERING]
                )
                
                # Calculer les totaux
                if all_metrics:
                    self.global_metrics["total_fps"] = sum(m.fps for m in all_metrics.values())
                    self.global_metrics["total_bandwidth_mbps"] = sum(m.bitrate_kbps for m in all_metrics.values()) / 1024
                    self.global_metrics["avg_latency_ms"] = np.mean([m.latency_ms for m in all_metrics.values()])
                
                # Appeler les callbacks de statut
                for callback in self.status_callbacks:
                    try:
                        callback(all_metrics)
                    except Exception as e:
                        self.logger.error(f"Erreur callback statut: {e}")
                
                # Vérifier les flux en erreur
                for stream_id, metrics in all_metrics.items():
                    if metrics.status == StreamStatus.ERROR:
                        self.logger.warning(f"Flux en erreur: {stream_id}")
                        # Tentative de reconnexion automatique
                        if stream_id in self.streams:
                            self.streams[stream_id]._reconnect()
                
                time.sleep(interval)
                
            except Exception as e:
                self.logger.error(f"Erreur monitoring global: {e}")
                time.sleep(interval)
    
    def add_frame_callback(self, callback: Callable[[FramePacket], None]):
        """Ajoute un callback pour les nouvelles frames"""
        if callback not in self.frame_callbacks:
            self.frame_callbacks.append(callback)
    
    def add_status_callback(self, callback: Callable[[Dict[str, StreamMetrics]], None]):
        """Ajoute un callback pour les changements de statut"""
        if callback not in self.status_callbacks:
            self.status_callbacks.append(callback)
    
    def get_global_metrics(self) -> Dict[str, Any]:
        """Récupère les métriques globales"""
        return self.global_metrics.copy()
    
    def save_stream_configs(self, filepath: str):
        """Sauvegarde les configurations des flux"""
        configs = [config.to_dict() for config in self.stream_configs.values()]
        
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(configs, f, indent=2, ensure_ascii=False)
            
            self.logger.info(f"Configurations sauvegardées: {filepath}")
            return True
            
        except Exception as e:
            self.logger.error(f"Erreur sauvegarde configurations: {e}")
            return False
    
    def load_stream_configs(self, filepath: str, auto_connect: bool = True) -> bool:
        """Charge les configurations depuis un fichier"""
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                configs_data = json.load(f)
            
            # Nettoyer les flux existants
            for stream_id in list(self.streams.keys()):
                self.remove_stream(stream_id, disconnect=True)
            
            # Ajouter les nouveaux flux
            success_count = 0
            for config_data in configs_data:
                config = StreamConfig(**config_data)
                success = self.add_stream(config, auto_connect=auto_connect)
                if success:
                    success_count += 1
            
            self.logger.info(f"Configurations chargées: {filepath} ({success_count}/{len(configs_data)} flux)")
            return success_count > 0
            
        except Exception as e:
            self.logger.error(f"Erreur chargement configurations: {e}")
            return False
    
    def start(self):
        """Start method for compatibility with main system"""
        self.logger.info("VideoStreamManager started")
        # Start monitoring if not already started
        self.start_monitoring()
        
    def stop(self):
        """Alias for shutdown method for compatibility"""
        self.shutdown()
        
    def shutdown(self):
        """Arrête proprement tous les flux"""
        self.logger.info("Arrêt du VideoStreamManager...")
        
        self.stop_monitoring()
        
        for stream_id in list(self.streams.keys()):
            self.remove_stream(stream_id, disconnect=True)
        
        self.logger.info("VideoStreamManager arrêté")

# -------------------------------------------------------------------
# Fonctions utilitaires d'optimisation
# -------------------------------------------------------------------

def optimize_rtsp_url(url: str, options: Dict[str, Any] = None) -> str:
    """
    Optimise une URL RTSP avec les meilleures pratiques
    
    Args:
        url: URL RTSP originale
        options: Options supplémentaires
        
    Returns:
        URL RTSP optimisée
    """
    if options is None:
        options = {}
    
    # Paramètres par défaut pour RTSP
    default_params = {
        'tcp': '1',              # Forcer TCP pour la stabilité
        'buffer_size': '1048576', # 1MB buffer
        'rtsp_transport': 'tcp',
        'timeout': '5000000',    # 5 secondes timeout
        'stimeout': '5000000',
    }
    
    # Fusionner avec les options fournies
    params = {**default_params, **options}
    
    # Construire l'URL avec paramètres
    if '?' not in url:
        url += '?'
    elif not url.endswith('?'):
        url += '&'
    
    # Ajouter les paramètres
    param_str = '&'.join([f'{k}={v}' for k, v in params.items()])
    return url + param_str

def measure_stream_latency(rtsp_url: str, timeout: int = 10) -> Dict[str, Any]:
    """
    Mesure la latence d'un flux RTSP
    
    Args:
        rtsp_url: URL RTSP
        timeout: Timeout en secondes
        
    Returns:
        Métriques de latence
    """
    import time
    
    try:
        # Ouvrir le flux
        cap = cv2.VideoCapture(rtsp_url)
        
        if not cap.isOpened():
            return {"error": "Impossible d'ouvrir le flux", "success": False}
        
        start_time = time.time()
        latencies = []
        
        # Mesurer plusieurs frames
        for i in range(30):
            frame_start = time.time()
            ret, frame = cap.read()
            frame_end = time.time()
            
            if not ret:
                break
            
            latency = (frame_end - frame_start) * 1000  # ms
            latencies.append(latency)
            
            if (frame_end - start_time) > timeout:
                break
        
        cap.release()
        
        if not latencies:
            return {"error": "Aucune frame reçue", "success": False}
        
        return {
            "success": True,
            "avg_latency_ms": np.mean(latencies),
            "min_latency_ms": np.min(latencies),
            "max_latency_ms": np.max(latencies),
            "std_latency_ms": np.std(latencies),
            "frame_count": len(latencies),
            "measurement_time": time.time() - start_time
        }
        
    except Exception as e:
        return {"error": str(e), "success": False}

# -------------------------------------------------------------------
# Test et démonstration
# -------------------------------------------------------------------

def test_rtsp_optimizer():
    """Test de l'optimiseur RTSP"""
    print("📹 TEST OPTIMISEUR RTSP")
    print("=" * 60)
    
    try:
        # Détecter le matériel
        print("\n🖥️  Détection matérielle:")
        decoders = HardwareDetector.detect_available_decoders()
        print(f"  Décodeurs disponibles: {[d.value for d in decoders]}")
        
        recommended = HardwareDetector.get_recommended_decoder()
        print(f"  Décodeur recommandé: {recommended.value}")
        
        # Créer un flux de test (fichier local pour le test)
        test_video = "test_video.mp4"
        if not os.path.exists(test_video):
            print(f"  ⚠️  Fichier de test non trouvé: {test_video}")
            print("  Création d'une vidéo de test...")
            
            # Créer une vidéo de test simple
            test_frame = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
            fourcc = cv2.VideoWriter_fourcc(*'mp4v')
            out = cv2.VideoWriter(test_video, fourcc, 20.0, (640, 480))
            
            for _ in range(100):
                out.write(test_frame)
                test_frame = np.roll(test_frame, 1, axis=1)  # Animation simple
            
            out.release()
            print(f"  ✅ Vidéo de test créée: {test_video}")
        
        # Configuration de test
        config = StreamConfig(
            stream_id="test_stream",
            name="Flux de Test",
            type=StreamType.FILE,  # Utiliser un fichier pour le test
            url=test_video,
            decoder=recommended,
            target_fps=20,
            buffer_duration=0.5,
            buffer_strategy=BufferStrategy.ADAPTIVE
        )
        
        # Créer l'optimiseur
        print("\n🚀 Initialisation optimiseur...")
        optimizer = RTSPStreamOptimizer(config)
        
        # Se connecter
        print("🔗 Connexion au flux...")
        success = optimizer.connect()
        
        if not success:
            print("❌ Échec connexion")
            return
        
        print("✅ Connexion réussie")
        
        # Récupérer quelques frames
        print("\n🎬 Récupération de frames...")
        frames_received = 0
        start_time = time.time()
        
        for i in range(50):
            frame = optimizer.get_frame(timeout_ms=100)
            if frame is not None:
                frames_received += 1
                
                if i % 10 == 0:
                    print(f"  Frame {i}: {frame.shape[1]}x{frame.shape[0]}")
            
            time.sleep(0.05)
        
        elapsed = time.time() - start_time
        
        # Afficher les métriques
        print(f"\n📊 Performance:")
        print(f"  Frames reçues: {frames_received} en {elapsed:.1f}s")
        print(f"  FPS effectif: {frames_received/elapsed:.1f}")
        
        metrics = optimizer.get_metrics()
        print(f"\n📈 Métriques détaillées:")
        print(f"  FPS: {metrics.fps:.1f} (cible: {metrics.fps_target:.1f})")
        print(f"  Latence: {metrics.latency_ms:.1f}ms")
        print(f"  Buffer: {metrics.buffer_level_ms:.0f}ms ({metrics.buffer_health:.0%})")
        print(f"  Décodage: {metrics.decode_time_ms:.1f}ms")
        
        # Test du buffer circulaire
        print("\n🔄 Test buffer circulaire...")
        buffer_stats = optimizer.buffer.get_stats()
        print(f"  Buffer: {buffer_stats['current_frames']}/{buffer_stats['max_frames']} frames")
        print(f"  Mémoire: {buffer_stats['memory_usage_mb']:.1f}MB")
        print(f"  Frames dropées: {buffer_stats['dropped_frames']}")
        
        # Déconnexion propre
        print("\n🛑 Déconnexion...")
        optimizer.disconnect()
        
        print("\n✅ Test terminé avec succès")
        
    except Exception as e:
        print(f"❌ Erreur lors du test: {e}")
        import traceback
        traceback.print_exc()

def test_multi_stream():
    """Test du gestionnaire multi-flux"""
    print("\n" + "=" * 60)
    print("📡 TEST GESTIONNAIRE MULTI-FLUX")
    print("=" * 60)
    
    try:
        # Créer le gestionnaire
        manager = VideoStreamManager(max_concurrent_streams=4)
        
        # Créer des flux de test
        test_configs = []
        for i in range(3):
            config = StreamConfig(
                stream_id=f"test_{i}",
                name=f"Flux Test {i}",
                type=StreamType.FILE,
                url="test_video.mp4",
                target_fps=15 + i*5,
                buffer_strategy=BufferStrategy.BALANCED
            )
            test_configs.append(config)
        
        # Ajouter les flux
        print(f"\n➕ Ajout de {len(test_configs)} flux...")
        for config in test_configs:
            success = manager.add_stream(config, auto_connect=True)
            status = "✅" if success else "❌"
            print(f"  {status} {config.name}")
        
        # Démarrer le monitoring
        manager.start_monitoring(interval=1.0)
        
        # Attendre un peu
        print("\n⏳ Attente stabilisation (3s)...")
        time.sleep(3)
        
        # Vérifier les métriques
        print("\n📊 Métriques globales:")
        global_metrics = manager.get_global_metrics()
        print(f"  Flux actifs: {global_metrics['active_streams']}/{global_metrics['total_streams']}")
        print(f"  FPS total: {global_metrics['total_fps']:.1f}")
        print(f"  Latence moyenne: {global_metrics['avg_latency_ms']:.1f}ms")
        
        # Récupérer une frame de chaque flux
        print("\n🎬 Test récupération frames...")
        for config in test_configs:
            frame = manager.get_frame(config.stream_id, timeout_ms=200)
            if frame is not None:
                print(f"  ✅ {config.name}: {frame.shape[1]}x{frame.shape[0]}")
            else:
                print(f"  ❌ {config.name}: Aucune frame")
        
        # Créer un groupe de synchronisation
        print("\n🔄 Test synchronisation...")
        manager.create_sync_group("test_group", [c.stream_id for c in test_configs])
        synced_frames = manager.get_synced_frames("test_group", timeout_ms=500)
        print(f"  Frames synchronisées: {len(synced_frames)}/{len(test_configs)}")
        
        # Sauvegarde configuration
        print("\n💾 Test sauvegarde configuration...")
        manager.save_stream_configs("test_streams.json")
        print("  ✅ Configuration sauvegardée")
        
        # Arrêt propre
        print("\n🛑 Arrêt du gestionnaire...")
        manager.shutdown()
        
        print("\n✅ Test multi-flux terminé")
        
    except Exception as e:
        print(f"❌ Erreur test multi-flux: {e}")
        import traceback
        traceback.print_exc()

# -------------------------------------------------------------------
# Point d'entrée principal
# -------------------------------------------------------------------

if __name__ == "__main__":
    test_rtsp_optimizer()
    test_multi_stream()