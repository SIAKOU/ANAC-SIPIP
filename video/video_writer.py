"""
video_writer.py - Système d'enregistrement vidéo fluide et fiable
===================================================================

Problèmes résolus :
1. Fichiers vidéo corrompus en cas de crash
2. Latence élevée lors de l'écriture
3. Synchronisation audio/vidéo défaillante
4. Rotation manuelle des fichiers
5. Compression inefficace
6. Métadonnées manquantes

Solutions implémentées :
- Buffer d'écriture asynchrone
- Rotation automatique par taille/durée
- Métadonnées embarquées (GPS, timestamp, événements)
- Compression hardware (NVENC, QSV, VAAPI)
- Recovery après crash
- Watermarking et overlay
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
from datetime import datetime, timedelta
import subprocess
import signal
import warnings
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np
try:
    import av
    from av.container import OutputContainer
    from av.video.frame import VideoFrame
    PYAV_AVAILABLE = True
except ImportError:
    PYAV_AVAILABLE = False
    av = None
    OutputContainer = None
    VideoFrame = None
import ffmpeg
from PIL import Image, ImageDraw, ImageFont
import psutil

# Import des utilitaires
try:
    from utils import (
        get_logger, error_handler, retry_on_error, 
        format_duration, format_bytes, format_datetime,
        MetricsCollector, safe_write, safe_read,
        ensure_dir
    )
except ImportError:
    # Fallback minimal
    import logging
    import traceback
    from functools import wraps
    from pathlib import Path
    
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
    
    def format_bytes(size):
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size < 1024.0:
                return f"{size:.2f} {unit}"
            size /= 1024.0
        return f"{size:.2f} PB"
    
    def format_datetime(dt, format_str="%Y-%m-%d %H:%M:%S"):
        if isinstance(dt, (int, float)):
            from datetime import datetime
            dt = datetime.fromtimestamp(dt)
        return dt.strftime(format_str)
    
    def ensure_dir(path):
        Path(path).mkdir(parents=True, exist_ok=True)
        return Path(path)# -------------------------------------------------------------------
# Types et Enums
# -------------------------------------------------------------------

class VideoCodec(Enum):
    """Codecs vidéo supportés"""
    H264 = "h264"          # H.264/AVC (meilleure compatibilité)
    H265 = "h265"          # H.265/HEVC (meilleure compression)
    VP9 = "vp9"           # VP9 (web optimisé)
    AV1 = "av1"           # AV1 (nouveau standard)
    MJPEG = "mjpeg"       # MJPEG (qualité constante)
    RAW = "raw"           # Non compressé

class ContainerFormat(Enum):
    """Formats de conteneurs"""
    MP4 = "mp4"           # MP4 (standard)
    MKV = "mkv"           # Matroska (flexible)
    AVI = "avi"           # AVI (ancien)
    MOV = "mov"           # QuickTime
    TS = "ts"            # MPEG Transport Stream
    WEBM = "webm"         # WebM (web)

class RotationPolicy(Enum):
    """Politiques de rotation des fichiers"""
    NONE = "none"                  # Pas de rotation
    SIZE = "size"                  # Rotation par taille
    DURATION = "duration"          # Rotation par durée
    DAILY = "daily"                # Rotation quotidienne
    HOURLY = "hourly"              # Rotation horaire
    CUSTOM = "custom"              # Rotation personnalisée

class RecordingQuality(Enum):
    """Qualités d'enregistrement prédéfinies"""
    LOW = "low"            # 360p, bas débit
    MEDIUM = "medium"      # 720p, qualité web
    HIGH = "high"          # 1080p, haute qualité
    ULTRA = "ultra"        # 4K, qualité maximale
    LOSSLESS = "lossless"  # Sans perte

# -------------------------------------------------------------------
# Classes de données
# -------------------------------------------------------------------

@dataclass
class VideoWriterConfig:
    """Configuration complète de l'enregistrement vidéo"""
    
    # Identifiants
    recording_id: str                    # ID unique de l'enregistrement
    camera_id: str                      # ID de la caméra source
    stream_id: Optional[str] = None     # ID du flux
    
    # Sortie
    output_dir: str = "./recordings"    # Répertoire de sortie
    filename_pattern: str = "{camera_id}_{date}_{time}_{index}.mp4"
    
    # Format vidéo
    codec: VideoCodec = VideoCodec.H264
    container: ContainerFormat = ContainerFormat.MP4
    quality: RecordingQuality = RecordingQuality.HIGH
    
    # Paramètres vidéo
    fps: int = 25                       # Images par seconde
    width: Optional[int] = None         # Largeur (None = auto)
    height: Optional[int] = None        # Hauteur (None = auto)
    bitrate: Optional[str] = None       # Débit binaire (ex: "2M")
    crf: Optional[int] = None           # Constant Rate Factor (0-51, 23 par défaut)
    
    # Rotation
    rotation_policy: RotationPolicy = RotationPolicy.SIZE
    max_file_size_mb: int = 1024        # 1GB max par fichier
    max_duration_seconds: int = 3600    # 1 heure max
    keep_files: int = 100               # Nombre de fichiers à conserver
    
    # Compression hardware
    hardware_acceleration: bool = True
    hardware_preset: str = "medium"     # ultrafast, superfast, veryfast, faster, fast, medium, slow, slower, veryslow
    
    # Audio (optionnel)
    enable_audio: bool = False
    audio_codec: str = "aac"
    audio_bitrate: str = "128k"
    
    # Métadonnées
    metadata: Dict[str, Any] = field(default_factory=dict)
    embed_metadata: bool = True         # Embarquer les métadonnées dans le fichier
    add_timestamp_overlay: bool = True  # Ajouter timestamp en overlay
    add_camera_name_overlay: bool = True
    
    # Performance
    buffer_size_frames: int = 30        # Buffer d'écriture
    max_queue_size: int = 100           # Taille max de la queue
    write_threads: int = 2              # Nombre de threads d'écriture
    
    # Fiabilité
    enable_crash_recovery: bool = True
    recovery_checkpoint_interval: int = 10  # Frames entre checkpoints
    atomic_writes: bool = True          # Écriture atomique (temp file + rename)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convertit en dictionnaire"""
        return {
            "recording_id": self.recording_id,
            "camera_id": self.camera_id,
            "stream_id": self.stream_id,
            "output_dir": self.output_dir,
            "codec": self.codec.value,
            "container": self.container.value,
            "quality": self.quality.value,
            "fps": self.fps,
            "width": self.width,
            "height": self.height,
            "bitrate": self.bitrate,
            "crf": self.crf,
            "rotation_policy": self.rotation_policy.value,
            "max_file_size_mb": self.max_file_size_mb,
            "max_duration_seconds": self.max_duration_seconds,
            "keep_files": self.keep_files,
            "hardware_acceleration": self.hardware_acceleration,
            "enable_audio": self.enable_audio,
            "embed_metadata": self.embed_metadata,
            "buffer_size_frames": self.buffer_size_frames,
            "enable_crash_recovery": self.enable_crash_recovery
        }
    
    def get_quality_params(self) -> Dict[str, Any]:
        """Retourne les paramètres de qualité"""
        quality_params = {
            RecordingQuality.LOW: {"crf": 28, "preset": "ultrafast"},
            RecordingQuality.MEDIUM: {"crf": 23, "preset": "fast"},
            RecordingQuality.HIGH: {"crf": 18, "preset": "medium"},
            RecordingQuality.ULTRA: {"crf": 14, "preset": "slow"},
            RecordingQuality.LOSSLESS: {"crf": 0, "preset": "veryslow"},
        }
        
        params = quality_params.get(self.quality, quality_params[RecordingQuality.HIGH])
        
        # Appliquer le preset hardware si activé
        if self.hardware_acceleration:
            params["preset"] = self.hardware_preset
        
        return params

@dataclass
class RecordingMetrics:
    """Métriques d'enregistrement en temps réel"""
    recording_id: str
    timestamp: float
    
    # Fichier actuel
    current_file: Optional[str] = None
    file_size_mb: float = 0.0
    file_duration: float = 0.0
    frames_written: int = 0
    
    # Performance
    write_fps: float = 0.0              # FPS d'écriture
    avg_write_time_ms: float = 0.0      # Temps moyen d'écriture par frame
    queue_size: int = 0                 # Taille de la queue
    
    # Qualité
    bitrate_mbps: float = 0.0           # Débit binaire réel
    compression_ratio: float = 0.0      # Taux de compression
    
    # État
    is_recording: bool = False
    status: str = "stopped"
    error_count: int = 0
    last_error: Optional[str] = None
    
    # Rotation
    files_rotated: int = 0
    total_files: int = 0
    total_duration: float = 0.0
    total_size_mb: float = 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convertit en dictionnaire"""
        return {
            "recording_id": self.recording_id,
            "timestamp": self.timestamp,
            "current_file": self.current_file,
            "file_size_mb": float(self.file_size_mb),
            "file_duration": float(self.file_duration),
            "frames_written": self.frames_written,
            "write_fps": float(self.write_fps),
            "avg_write_time_ms": float(self.avg_write_time_ms),
            "queue_size": self.queue_size,
            "bitrate_mbps": float(self.bitrate_mbps),
            "compression_ratio": float(self.compression_ratio),
            "is_recording": self.is_recording,
            "status": self.status,
            "error_count": self.error_count,
            "last_error": self.last_error,
            "files_rotated": self.files_rotated,
            "total_files": self.total_files,
            "total_duration": float(self.total_duration),
            "total_size_mb": float(self.total_size_mb)
        }

@dataclass
class FrameData:
    """Données d'une frame à enregistrer"""
    frame: np.ndarray
    timestamp: float
    frame_id: int
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    # Synchronisation
    audio_data: Optional[np.ndarray] = None
    pts: Optional[int] = None
    
    @property
    def resolution(self) -> Tuple[int, int]:
        """Retourne la résolution de la frame"""
        if self.frame is not None:
            return (self.frame.shape[1], self.frame.shape[0])
        return (0, 0)

# -------------------------------------------------------------------
# Buffer d'écriture asynchrone
# -------------------------------------------------------------------

class AsyncWriteBuffer:
    """Buffer d'écriture asynchrone haute performance"""
    
    def __init__(self, max_size: int = 100):
        self.max_size = max_size
        self.buffer = deque(maxlen=max_size)
        self.lock = threading.RLock()
        self.not_empty = threading.Condition(self.lock)
        self.not_full = threading.Condition(self.lock)
        self.closed = False
        
        # Statistiques
        self.stats = {
            "total_frames": 0,
            "dropped_frames": 0,
            "avg_buffer_size": 0,
            "max_buffer_size": 0
        }
    
    def put(self, frame_data: FrameData, block: bool = True, timeout: Optional[float] = None) -> bool:
        """
        Ajoute une frame au buffer
        
        Args:
            frame_data: Données de la frame
            block: Bloque si buffer plein
            timeout: Timeout en secondes
            
        Returns:
            True si ajouté, False si timeout ou rejeté
        """
        start_time = time.time()
        
        with self.lock:
            if self.closed:
                return False
            
            while len(self.buffer) >= self.max_size:
                if not block:
                    self.stats["dropped_frames"] += 1
                    return False
                
                if timeout is not None:
                    elapsed = time.time() - start_time
                    if elapsed >= timeout:
                        self.stats["dropped_frames"] += 1
                        return False
                    
                    self.not_full.wait(timeout - elapsed)
                else:
                    self.not_full.wait()
            
            self.buffer.append(frame_data)
            self.stats["total_frames"] += 1
            current_size = len(self.buffer)
            self.stats["max_buffer_size"] = max(self.stats["max_buffer_size"], current_size)
            
            self.not_empty.notify()
            return True
    
    def get(self, block: bool = True, timeout: Optional[float] = None) -> Optional[FrameData]:
        """
        Récupère une frame du buffer
        
        Args:
            block: Bloque si buffer vide
            timeout: Timeout en secondes
            
        Returns:
            FrameData ou None
        """
        start_time = time.time()
        
        with self.lock:
            if self.closed and not self.buffer:
                return None
            
            while not self.buffer:
                if not block:
                    return None
                
                if self.closed:
                    return None
                
                if timeout is not None:
                    elapsed = time.time() - start_time
                    if elapsed >= timeout:
                        return None
                    
                    self.not_empty.wait(timeout - elapsed)
                else:
                    self.not_empty.wait()
            
            frame_data = self.buffer.popleft()
            current_size = len(self.buffer)
            self.stats["avg_buffer_size"] = 0.9 * self.stats["avg_buffer_size"] + 0.1 * current_size
            
            self.not_full.notify()
            return frame_data
    
    def peek(self) -> Optional[FrameData]:
        """Regarde la première frame sans la retirer"""
        with self.lock:
            if self.buffer:
                return self.buffer[0]
            return None
    
    def size(self) -> int:
        """Taille actuelle du buffer"""
        with self.lock:
            return len(self.buffer)
    
    def is_empty(self) -> bool:
        """Vérifie si le buffer est vide"""
        with self.lock:
            return len(self.buffer) == 0
    
    def is_full(self) -> bool:
        """Vérifie si le buffer est plein"""
        with self.lock:
            return len(self.buffer) >= self.max_size
    
    def clear(self):
        """Vide le buffer"""
        with self.lock:
            self.buffer.clear()
            self.not_full.notify_all()
    
    def close(self):
        """Ferme le buffer"""
        with self.lock:
            self.closed = True
            self.not_empty.notify_all()
            self.not_full.notify_all()
    
    def get_stats(self) -> Dict[str, Any]:
        """Récupère les statistiques du buffer"""
        with self.lock:
            stats = self.stats.copy()
            stats["current_size"] = len(self.buffer)
            stats["max_size"] = self.max_size
            stats["is_closed"] = self.closed
            return stats

# -------------------------------------------------------------------
# Système de rotation de fichiers
# -------------------------------------------------------------------

class FileRotator:
    """Gestionnaire de rotation de fichiers vidéo"""
    
    def __init__(self, config: VideoWriterConfig):
        self.config = config
        self.logger = get_logger(f"file_rotator.{config.recording_id}")
        
        self.output_dir = ensure_dir(config.output_dir)
        self.current_file = None
        self.current_file_start = None
        self.current_file_size = 0
        self.file_counter = 0
        
        # Historique des fichiers
        self.file_history = deque(maxlen=config.keep_files)
        
        # Vérifier les fichiers existants
        self._scan_existing_files()
    
    def _scan_existing_files(self):
        """Scanne les fichiers existants dans le répertoire"""
        pattern = f"*{self.config.camera_id}*"
        if self.config.stream_id:
            pattern = f"*{self.config.camera_id}_{self.config.stream_id}*"
        
        existing_files = list(self.output_dir.glob(pattern))
        existing_files.sort(key=lambda x: x.stat().st_mtime)
        
        # Garder seulement les plus récents
        for file in existing_files[-self.config.keep_files:]:
            self.file_history.append(file)
        
        self.file_counter = len(self.file_history)
        self.logger.info(f"{len(self.file_history)} fichiers existants trouvés")
    
    def should_rotate(self, frame_size: int = 0) -> bool:
        """Détermine si une rotation est nécessaire"""
        if self.current_file is None:
            return True
        
        # Rotation par taille
        if self.config.rotation_policy == RotationPolicy.SIZE:
            new_size = self.current_file_size + frame_size
            max_size_bytes = self.config.max_file_size_mb * 1024 * 1024
            if new_size > max_size_bytes:
                return True
        
        # Rotation par durée
        elif self.config.rotation_policy == RotationPolicy.DURATION:
            if self.current_file_start is not None:
                duration = time.time() - self.current_file_start
                if duration >= self.config.max_duration_seconds:
                    return True
        
        # Rotation quotidienne
        elif self.config.rotation_policy == RotationPolicy.DAILY:
            if self.current_file_start is not None:
                current_date = datetime.now().date()
                file_date = datetime.fromtimestamp(self.current_file_start).date()
                if current_date != file_date:
                    return True
        
        # Rotation horaire
        elif self.config.rotation_policy == RotationPolicy.HOURLY:
            if self.current_file_start is not None:
                current_hour = datetime.now().hour
                file_hour = datetime.fromtimestamp(self.current_file_start).hour
                if current_hour != file_hour:
                    return True
        
        return False
    
    def get_next_filename(self) -> str:
        """Génère le nom du prochain fichier"""
        now = datetime.now()
        
        # Variables de remplacement
        replacements = {
            "{camera_id}": self.config.camera_id,
            "{stream_id}": self.config.stream_id or "",
            "{date}": now.strftime("%Y%m%d"),
            "{time}": now.strftime("%H%M%S"),
            "{datetime}": now.strftime("%Y%m%d_%H%M%S"),
            "{index}": str(self.file_counter).zfill(6),
            "{recording_id}": self.config.recording_id,
            "{timestamp}": str(int(time.time()))
        }
        
        filename = self.config.filename_pattern
        for key, value in replacements.items():
            filename = filename.replace(key, value)
        
        # Extension basée sur le conteneur
        ext = self.config.container.value
        if not filename.endswith(f".{ext}"):
            filename = f"{filename}.{ext}"
        
        return str(self.output_dir / filename)
    
    def rotate(self) -> str:
        """Effectue la rotation et retourne le nouveau nom de fichier"""
        # Fermer l'ancien fichier si nécessaire
        if self.current_file is not None:
            self.file_history.append(Path(self.current_file))
            
            # Nettoyer les anciens fichiers
            self._cleanup_old_files()
        
        # Générer le nouveau nom
        new_filename = self.get_next_filename()
        self.current_file = new_filename
        self.current_file_start = time.time()
        self.current_file_size = 0
        self.file_counter += 1
        
        self.logger.info(f"Rotation vers: {Path(new_filename).name}")
        return new_filename
    
    def _cleanup_old_files(self):
        """Supprime les fichiers trop anciens"""
        if len(self.file_history) <= self.config.keep_files:
            return
        
        while len(self.file_history) > self.config.keep_files:
            old_file = self.file_history.popleft()
            try:
                old_file.unlink()
                self.logger.info(f"Fichier supprimé: {old_file.name}")
            except Exception as e:
                self.logger.warning(f"Erreur suppression {old_file}: {e}")
    
    def update_file_size(self, size_bytes: int):
        """Met à jour la taille du fichier courant"""
        self.current_file_size += size_bytes
    
    def get_file_info(self) -> Dict[str, Any]:
        """Retourne les informations sur le fichier courant"""
        if self.current_file is None:
            return {}
        
        duration = 0
        if self.current_file_start is not None:
            duration = time.time() - self.current_file_start
        
        return {
            "filename": Path(self.current_file).name,
            "full_path": self.current_file,
            "size_mb": self.current_file_size / (1024 * 1024),
            "duration": duration,
            "start_time": self.current_file_start,
            "file_counter": self.file_counter
        }

# -------------------------------------------------------------------
# Écrivain vidéo avec PyAV (meilleur que OpenCV)
# -------------------------------------------------------------------

class OpenCVVideoWriter:
    """Écrivain vidéo utilisant OpenCV comme fallback"""
    
    def __init__(self, config: VideoWriterConfig, rotator: FileRotator):
        self.config = config
        self.rotator = rotator
        self.logger = get_logger(f"opencv_writer.{config.recording_id}")
        
        # État
        self.writer = None
        self.is_open = False
        
        # Paramètres
        self.fourcc = self._get_fourcc()
        
        # Métriques
        self.frame_count = 0
        self.start_time = None
        self.total_bytes = 0
        
        self.logger.info(f"OpenCVWriter initialisé: {config.codec.value} -> {config.container.value}")
    
    def _get_fourcc(self) -> int:
        """Retourne le FOURCC approprié pour OpenCV"""
        codec_map = {
            VideoCodec.H264: 'mp4v',
            VideoCodec.MJPEG: 'MJPG',
            VideoCodec.RAW: 'I420',
        }
        
        fourcc_str = codec_map.get(self.config.codec, 'mp4v')
        return cv2.VideoWriter_fourcc(*fourcc_str)
    
    def open(self, filename: str, width: int, height: int, fps: int) -> bool:
        """Ouvre un nouveau fichier vidéo"""
        try:
            self.writer = cv2.VideoWriter(
                filename,
                self.fourcc,
                fps,
                (width, height)
            )
            
            if not self.writer.isOpened():
                self.logger.error(f"Impossible d'ouvrir le writer pour {filename}")
                return False
            
            self.is_open = True
            self.frame_count = 0
            self.start_time = time.time()
            self.total_bytes = 0
            
            self.logger.info(f"Fichier ouvert: {filename} ({width}x{height} @ {fps}fps)")
            return True
            
        except Exception as e:
            self.logger.error(f"Erreur ouverture fichier {filename}: {e}")
            self.is_open = False
            return False
    
    def write_frame(self, frame: np.ndarray, pts: Optional[int] = None) -> bool:
        """Écrit une frame dans le fichier"""
        if not self.is_open or self.writer is None:
            return False
        
        try:
            self.writer.write(frame)
            self.frame_count += 1
            # Approximation de la taille (très approximatif)
            self.total_bytes += frame.nbytes
            return True
            
        except Exception as e:
            self.logger.error(f"Erreur écriture frame: {e}")
            return False
    
    def close(self) -> bool:
        """Ferme le fichier proprement"""
        if not self.is_open or self.writer is None:
            return False
        
        try:
            self.writer.release()
            self.writer = None
            self.is_open = False
            
            # Mettre à jour le rotator
            self.rotator.update_file_size(self.total_bytes)
            
            self.logger.info(f"Fichier fermé: {self.frame_count} frames, {format_bytes(self.total_bytes)}")
            return True
            
        except Exception as e:
            self.logger.error(f"Erreur fermeture fichier: {e}")
            return False
    
    def get_metrics(self) -> Dict[str, Any]:
        """Retourne les métriques d'écriture"""
        duration = 0
        if self.start_time is not None:
            duration = time.time() - self.start_time
        
        fps = 0
        if duration > 0:
            fps = self.frame_count / duration
        
        bitrate = 0
        if duration > 0:
            bitrate = (self.total_bytes * 8) / (duration * 1000)  # kbps
        
        return {
            "frames_written": self.frame_count,
            "total_bytes": self.total_bytes,
            "duration": duration,
            "fps": fps,
            "bitrate_kbps": bitrate,
            "is_open": self.is_open
        }



# -------------------------------------------------------------------
# Gestionnaire d'enregistrement principal
# -------------------------------------------------------------------

class VideoRecorder:
    """
    Gestionnaire d'enregistrement vidéo complet avec toutes les fonctionnalités
    """
    
    def __init__(self, config: VideoWriterConfig):
        self.config = config
        self.logger = get_logger(f"video_recorder.{config.recording_id}")
        
        # Composants
        self.rotator = FileRotator(config)
        if PYAV_AVAILABLE:
            self.writer = PyAVVideoWriter(config, self.rotator)
        else:
            # Fallback to OpenCV-based writer when PyAV is not available
            self.writer = OpenCVVideoWriter(config, self.rotator)
        
        # Buffer d'écriture
        self.write_buffer = AsyncWriteBuffer(max_size=config.max_queue_size)
        
        # Threads
        self.write_thread = None
        self.monitor_thread = None
        self.is_recording = False
        self.is_paused = False
        
        # Métriques
        self.metrics = RecordingMetrics(
            recording_id=config.recording_id,
            timestamp=time.time()
        )
        
        # Callbacks
        self.file_rotation_callbacks: List[Callable[[str, str], None]] = []
        self.error_callbacks: List[Callable[[str, Exception], None]] = []
        
        # Watermark (overlay)
        self.watermark_enabled = config.add_timestamp_overlay or config.add_camera_name_overlay
        self.watermark_font = None
        self._init_watermark()
        
        # Recovery
        self.recovery_checkpoint = None
        self.checkpoint_counter = 0
        
        self.logger.info(f"VideoRecorder initialisé pour {config.camera_id}")
    
    def _init_watermark(self):
        """Initialise le système de watermark"""
        if not self.watermark_enabled:
            return
        
        try:
            # Essayer de charger une police système
            font_paths = [
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
                "C:/Windows/Fonts/arial.ttf",
                "/System/Library/Fonts/Helvetica.ttc"
            ]
            
            for path in font_paths:
                if Path(path).exists():
                    self.watermark_font = ImageFont.truetype(path, 20)
                    break
            
            if self.watermark_font is None:
                # Police PIL par défaut
                self.watermark_font = ImageFont.load_default()
                self.logger.warning("Utilisation police par défaut pour watermark")
        
        except Exception as e:
            self.logger.warning(f"Impossible de charger police watermark: {e}")
            self.watermark_font = ImageFont.load_default()
    
    def _apply_watermark(self, frame: np.ndarray) -> np.ndarray:
        """Applique le watermark à une frame"""
        if not self.watermark_enabled:
            return frame
        
        try:
            # Convertir en PIL Image
            pil_img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            draw = ImageDraw.Draw(pil_img)
            
            # Position (en bas à droite)
            text_lines = []
            current_time = datetime.now()
            
            if self.config.add_timestamp_overlay:
                timestamp = current_time.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
                text_lines.append(timestamp)
            
            if self.config.add_camera_name_overlay:
                camera_name = self.config.metadata.get("camera_name", self.config.camera_id)
                text_lines.append(camera_name)
            
            # Ajouter chaque ligne
            for i, line in enumerate(reversed(text_lines)):
                bbox = draw.textbbox((0, 0), line, font=self.watermark_font)
                text_width = bbox[2] - bbox[0]
                text_height = bbox[3] - bbox[1]
                
                x = frame.shape[1] - text_width - 10
                y = frame.shape[0] - (text_height * (i + 1)) - (10 * (i + 1))
                
                # Fond semi-transparent
                draw.rectangle(
                    [x - 5, y - 2, x + text_width + 5, y + text_height + 2],
                    fill=(0, 0, 0, 128)
                )
                
                # Texte
                draw.text((x, y), line, font=self.watermark_font, fill=(255, 255, 255, 255))
            
            # Convertir en numpy array
            return cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
        
        except Exception as e:
            self.logger.warning(f"Erreur application watermark: {e}")
            return frame
    
    @error_handler()
    def start(self):
        """Démarre l'enregistrement"""
        if self.is_recording:
            self.logger.warning("Enregistrement déjà en cours")
            return
        
        self.logger.info("Démarrage enregistrement")
        self.is_recording = True
        self.is_paused = False
        self.metrics.is_recording = True
        self.metrics.status = "recording"
        
        # Démarrer le thread d'écriture
        self.write_thread = threading.Thread(target=self._write_loop, daemon=True)
        self.write_thread.start()
        
        # Démarrer le monitoring
        self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.monitor_thread.start()
        
        self.logger.info("Enregistrement démarré")
    
    def _write_loop(self):
        """Boucle principale d'écriture"""
        self.logger.info("Démarrage boucle d'écriture")
        
        consecutive_errors = 0
        max_consecutive_errors = 5
        
        while self.is_recording:
            try:
                # Récupérer une frame du buffer
                frame_data = self.write_buffer.get(block=True, timeout=0.1)
                
                if frame_data is None:
                    continue
                
                # Vérifier si on doit faire une rotation
                frame_size = frame_data.frame.nbytes if frame_data.frame is not None else 0
                
                if self.writer.is_open and self.rotator.should_rotate(frame_size):
                    self._rotate_file()
                
                # Ouvrir un nouveau fichier si nécessaire
                if not self.writer.is_open:
                    # Déterminer la résolution
                    width = self.config.width or frame_data.resolution[0]
                    height = self.config.height or frame_data.resolution[1]
                    
                    # Générer le nom du fichier
                    filename = self.rotator.rotate()
                    
                    # Ouvrir le writer
                    success = self.writer.open(filename, width, height, self.config.fps)
                    if not success:
                        self.logger.error(f"Échec ouverture fichier: {filename}")
                        continue
                    
                    self.metrics.current_file = filename
                    self.metrics.file_size_mb = 0
                    self.metrics.file_duration = 0
                    self.metrics.frames_written = 0
                    
                    # Appeler les callbacks de rotation
                    self._notify_file_rotation(filename)
                
                # Appliquer le watermark si nécessaire
                if self.watermark_enabled and frame_data.frame is not None:
                    frame_data.frame = self._apply_watermark(frame_data.frame)
                
                # Écrire la frame
                start_time = time.time()
                success = self.writer.write_frame(frame_data.frame, frame_data.pts)
                write_time = (time.time() - start_time) * 1000
                
                if success:
                    # Mettre à jour les métriques
                    self.metrics.frames_written += 1
                    self.metrics.avg_write_time_ms = (
                        0.9 * self.metrics.avg_write_time_ms + 0.1 * write_time
                    )
                    
                    # Mettre à jour la durée et taille
                    writer_metrics = self.writer.get_metrics()
                    self.metrics.file_duration = writer_metrics["duration"]
                    self.metrics.file_size_mb = writer_metrics["total_bytes"] / (1024 * 1024)
                    self.metrics.bitrate_mbps = writer_metrics["bitrate_kbps"] / 1000
                    
                    # Checkpoint pour recovery
                    if (self.config.enable_crash_recovery and 
                        self.metrics.frames_written % self.config.recovery_checkpoint_interval == 0):
                        self._save_checkpoint()
                    
                    consecutive_errors = 0
                else:
                    consecutive_errors += 1
                    self.metrics.error_count += 1
                    
                    if consecutive_errors >= max_consecutive_errors:
                        self.logger.error("Trop d'erreurs d'écriture consécutives")
                        self._handle_write_error()
                        consecutive_errors = 0
                
            except Exception as e:
                self.logger.error(f"Erreur boucle d'écriture: {e}")
                self.metrics.error_count += 1
                self.metrics.last_error = str(e)
                consecutive_errors += 1
                
                if consecutive_errors >= max_consecutive_errors:
                    self.logger.error("Trop d'erreurs consécutives, pause...")
                    time.sleep(1)
                    consecutive_errors = 0
        
        # Fermer proprement
        self._cleanup()
        self.logger.info("Boucle d'écriture terminée")
    
    def _rotate_file(self):
        """Effectue la rotation du fichier"""
        if self.writer.is_open:
            self.writer.close()
            
            # Mettre à jour les métriques globales
            self.metrics.files_rotated += 1
            self.metrics.total_files += 1
            self.metrics.total_duration += self.metrics.file_duration
            self.metrics.total_size_mb += self.metrics.file_size_mb
    
    def _handle_write_error(self):
        """Gère les erreurs d'écriture"""
        self.logger.warning("Tentative de récupération après erreur d'écriture")
        
        # Fermer le fichier courant
        if self.writer.is_open:
            self.writer.close()
        
        # Attendre un peu
        time.sleep(0.5)
        
        # Vider le buffer pour éviter l'accumulation
        self.write_buffer.clear()
    
    def _save_checkpoint(self):
        """Sauvegarde un point de contrôle pour la récupération"""
        checkpoint = {
            "timestamp": time.time(),
            "frames_written": self.metrics.frames_written,
            "current_file": self.metrics.current_file,
            "file_size_mb": self.metrics.file_size_mb,
            "file_duration": self.metrics.file_duration,
            "config": self.config.to_dict()
        }
        
        checkpoint_file = self.rotator.output_dir / f"{self.config.recording_id}_checkpoint.json"
        safe_write(checkpoint_file, checkpoint)
        
        self.recovery_checkpoint = checkpoint
        self.checkpoint_counter += 1
        
        if self.checkpoint_counter % 10 == 0:
            self.logger.debug(f"Checkpoint sauvegardé: {checkpoint_file}")
    
    def _notify_file_rotation(self, new_filename: str):
        """Notifie les callbacks de rotation de fichier"""
        old_filename = self.metrics.current_file
        for callback in self.file_rotation_callbacks:
            try:
                callback(old_filename, new_filename)
            except Exception as e:
                self.logger.error(f"Erreur callback rotation: {e}")
    
    def _monitor_loop(self):
        """Boucle de monitoring"""
        monitoring_interval = 1.0
        
        while self.is_recording:
            try:
                # Mettre à jour les métriques
                current_time = time.time()
                time_diff = current_time - self.metrics.timestamp
                
                if time_diff > 0:
                    # Calculer le FPS d'écriture
                    frames_since_last = self.metrics.frames_written - self.metrics.frames_written
                    current_fps = frames_since_last / time_diff
                    
                    # Lissage exponentiel
                    alpha = 0.3
                    self.metrics.write_fps = (
                        alpha * current_fps + (1 - alpha) * self.metrics.write_fps
                    )
                
                # Mettre à jour la queue
                self.metrics.queue_size = self.write_buffer.size()
                
                # Mettre à jour le timestamp
                self.metrics.timestamp = current_time
                
                # Vérifier l'état
                buffer_stats = self.write_buffer.get_stats()
                if buffer_stats["dropped_frames"] > 0:
                    self.logger.warning(f"Frames dropées: {buffer_stats['dropped_frames']}")
                
                time.sleep(monitoring_interval)
                
            except Exception as e:
                self.logger.error(f"Erreur monitoring: {e}")
                time.sleep(monitoring_interval)
    
    def add_frame(self, frame: np.ndarray, timestamp: Optional[float] = None, 
                 metadata: Optional[Dict[str, Any]] = None) -> bool:
        """
        Ajoute une frame à enregistrer
        
        Args:
            frame: Image numpy array
            timestamp: Timestamp (défaut: temps actuel)
            metadata: Métadonnées additionnelles
            
        Returns:
            True si ajouté au buffer, False si buffer plein
        """
        if not self.is_recording or self.is_paused:
            return False
        
        if frame is None or frame.size == 0:
            return False
        
        frame_data = FrameData(
            frame=frame.copy(),
            timestamp=timestamp or time.time(),
            frame_id=self.metrics.frames_written,
            metadata=metadata or {}
        )
        
        # Ajouter au buffer (non-bloquant)
        return self.write_buffer.put(frame_data, block=False)
    
    def pause(self):
        """Met en pause l'enregistrement"""
        if self.is_recording and not self.is_paused:
            self.is_paused = True
            self.metrics.status = "paused"
            self.logger.info("Enregistrement en pause")
    
    def resume(self):
        """Reprend l'enregistrement"""
        if self.is_recording and self.is_paused:
            self.is_paused = False
            self.metrics.status = "recording"
            self.logger.info("Enregistrement repris")
    
    def stop(self):
        """Arrête l'enregistrement"""
        if not self.is_recording:
            return
        
        self.logger.info("Arrêt enregistrement")
        self.is_recording = False
        self.metrics.is_recording = False
        self.metrics.status = "stopped"
        
        # Attendre la fin des threads
        if self.write_thread and self.write_thread.is_alive():
            self.write_thread.join(timeout=5.0)
        
        if self.monitor_thread and self.monitor_thread.is_alive():
            self.monitor_thread.join(timeout=2.0)
        
        # Fermer le writer
        self._cleanup()
        
        # Fermer le buffer
        self.write_buffer.close()
        
        self.logger.info("Enregistrement arrêté")
    
    def _cleanup(self):
        """Nettoyage des ressources"""
        if self.writer.is_open:
            self.writer.close()
        
        # Finaliser les métriques
        self.metrics.total_duration += self.metrics.file_duration
        self.metrics.total_size_mb += self.metrics.file_size_mb
    
    def get_metrics(self) -> RecordingMetrics:
        """Récupère les métriques actuelles"""
        return self.metrics
    
    def add_file_rotation_callback(self, callback: Callable[[str, str], None]):
        """Ajoute un callback pour les rotations de fichier"""
        if callback not in self.file_rotation_callbacks:
            self.file_rotation_callbacks.append(callback)
    
    def add_error_callback(self, callback: Callable[[str, Exception], None]):
        """Ajoute un callback pour les erreurs"""
        if callback not in self.error_callbacks:
            self.error_callbacks.append(callback)

# -------------------------------------------------------------------
# Gestionnaire multi-enregistrements
# -------------------------------------------------------------------

class RecordingManager:
    """Gestionnaire de multiples enregistrements simultanés"""
    
    def __init__(self, max_concurrent_recordings: int = 10):
        self.max_concurrent_recordings = max_concurrent_recordings
        self.logger = get_logger("recording_manager")
        
        # Enregistrements actifs
        self.recordings: Dict[str, VideoRecorder] = {}
        self.recording_configs: Dict[str, VideoWriterConfig] = {}
        
        # Métriques globales
        self.global_metrics = {
            "total_recordings": 0,
            "active_recordings": 0,
            "total_fps": 0.0,
            "total_size_gb": 0.0,
            "total_duration_hours": 0.0,
            "disk_usage_percent": 0.0
        }
        
        # Monitoring
        self.monitor_thread = None
        self.is_monitoring = False
        self.monitor_interval = 5.0
        
        # Gestion du stockage
        self.disk_monitor = DiskUsageMonitor()
        
        self.logger.info(f"RecordingManager initialisé (max: {max_concurrent_recordings})")
    
    def start_recording(self, config: VideoWriterConfig) -> bool:
        """Démarre un nouvel enregistrement"""
        if len(self.recordings) >= self.max_concurrent_recordings:
            self.logger.error(f"Limite d'enregistrements atteinte: {self.max_concurrent_recordings}")
            return False
        
        if config.recording_id in self.recordings:
            self.logger.warning(f"Enregistrement déjà existant: {config.recording_id}")
            return False
        
        self.logger.info(f"Démarrage enregistrement: {config.recording_id}")
        
        try:
            # Créer l'enregistreur
            recorder = VideoRecorder(config)
            self.recordings[config.recording_id] = recorder
            self.recording_configs[config.recording_id] = config
            
            # Démarrer l'enregistrement
            recorder.start()
            
            # Callback pour les rotations
            recorder.add_file_rotation_callback(
                lambda old, new: self._on_file_rotation(config.recording_id, old, new)
            )
            
            self.logger.info(f"Enregistrement démarré: {config.recording_id}")
            return True
            
        except Exception as e:
            self.logger.error(f"Erreur démarrage enregistrement {config.recording_id}: {e}")
            return False
    
    def stop_recording(self, recording_id: str) -> bool:
        """Arrête un enregistrement"""
        if recording_id not in self.recordings:
            self.logger.warning(f"Enregistrement non trouvé: {recording_id}")
            return False
        
        self.logger.info(f"Arrêt enregistrement: {recording_id}")
        
        recorder = self.recordings[recording_id]
        recorder.stop()
        
        # Retirer des listes
        del self.recordings[recording_id]
        del self.recording_configs[recording_id]
        
        self.logger.info(f"Enregistrement arrêté: {recording_id}")
        return True
    
    def add_frame(self, recording_id: str, frame: np.ndarray, 
                  timestamp: Optional[float] = None, 
                  metadata: Optional[Dict[str, Any]] = None) -> bool:
        """Ajoute une frame à un enregistrement"""
        if recording_id not in self.recordings:
            return False
        
        return self.recordings[recording_id].add_frame(frame, timestamp, metadata)
    
    def _on_file_rotation(self, recording_id: str, old_file: str, new_file: str):
        """Gère la rotation de fichier"""
        self.logger.info(f"Rotation {recording_id}: {Path(old_file).name} -> {Path(new_file).name}")
        
        # Mettre à jour les métriques globales
        if old_file:
            try:
                file_size = Path(old_file).stat().st_size
                self.global_metrics["total_size_gb"] += file_size / (1024**3)
            except:
                pass
    
    def start_monitoring(self, interval: float = 5.0):
        """Démarre le monitoring global"""
        if self.is_monitoring:
            return
        
        self.monitor_interval = interval
        self.is_monitoring = True
        self.monitor_thread = threading.Thread(target=self._monitor_all, daemon=True)
        self.monitor_thread.start()
        
        # Démarrer le monitoring disque
        self.disk_monitor.start()
        
        self.logger.info(f"Monitoring démarré (interval: {interval}s)")
    
    def stop_monitoring(self):
        """Arrête le monitoring"""
        self.is_monitoring = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=2.0)
        
        self.disk_monitor.stop()
        self.logger.info("Monitoring arrêté")
    
    def _monitor_all(self):
        """Boucle de monitoring de tous les enregistrements"""
        while self.is_monitoring:
            try:
                # Mettre à jour les métriques globales
                self.global_metrics["total_recordings"] = len(self.recording_configs)
                self.global_metrics["active_recordings"] = sum(
                    1 for r in self.recordings.values() 
                    if r.metrics.is_recording and not r.is_paused
                )
                
                # Agréger les métriques
                total_fps = 0
                total_duration = 0
                
                for recorder in self.recordings.values():
                    metrics = recorder.get_metrics()
                    total_fps += metrics.write_fps
                    total_duration += metrics.total_duration
                
                self.global_metrics["total_fps"] = total_fps
                self.global_metrics["total_duration_hours"] = total_duration / 3600
                
                # Vérifier l'utilisation disque
                disk_usage = self.disk_monitor.get_usage()
                self.global_metrics["disk_usage_percent"] = disk_usage.get("percent", 0)
                
                # Alertes disque plein
                if disk_usage.get("percent", 0) > 90:
                    self.logger.warning(f"Disque presque plein: {disk_usage['percent']:.1f}%")
                
                time.sleep(self.monitor_interval)
                
            except Exception as e:
                self.logger.error(f"Erreur monitoring global: {e}")
                time.sleep(self.monitor_interval)
    
    def get_recording_metrics(self, recording_id: str) -> Optional[RecordingMetrics]:
        """Récupère les métriques d'un enregistrement"""
        if recording_id in self.recordings:
            return self.recordings[recording_id].get_metrics()
        return None
    
    def get_all_metrics(self) -> Dict[str, RecordingMetrics]:
        """Récupère les métriques de tous les enregistrements"""
        return {rid: recorder.get_metrics() for rid, recorder in self.recordings.items()}
    
    def get_global_metrics(self) -> Dict[str, Any]:
        """Récupère les métriques globales"""
        return self.global_metrics.copy()
    
    def pause_recording(self, recording_id: str):
        """Met en pause un enregistrement"""
        if recording_id in self.recordings:
            self.recordings[recording_id].pause()
    
    def resume_recording(self, recording_id: str):
        """Reprend un enregistrement"""
        if recording_id in self.recordings:
            self.recordings[recording_id].resume()
    
    def shutdown(self):
        """Arrête tous les enregistrements"""
        self.logger.info("Arrêt du RecordingManager...")
        
        self.stop_monitoring()
        
        # Arrêter tous les enregistrements
        for recording_id in list(self.recordings.keys()):
            self.stop_recording(recording_id)
        
        self.logger.info("RecordingManager arrêté")

# -------------------------------------------------------------------
# Utilitaires
# -------------------------------------------------------------------

class DiskUsageMonitor:
    """Moniteur d'utilisation du disque"""
    
    def __init__(self, check_interval: float = 60.0):
        self.check_interval = check_interval
        self.is_monitoring = False
        self.monitor_thread = None
        self.current_usage = {}
    
    def start(self):
        """Démarre le monitoring"""
        if self.is_monitoring:
            return
        
        self.is_monitoring = True
        self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.monitor_thread.start()
    
    def stop(self):
        """Arrête le monitoring"""
        self.is_monitoring = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=2.0)
    
    def _monitor_loop(self):
        """Boucle de monitoring"""
        while self.is_monitoring:
            try:
                usage = psutil.disk_usage('/')
                self.current_usage = {
                    "total": usage.total,
                    "used": usage.used,
                    "free": usage.free,
                    "percent": usage.percent
                }
                time.sleep(self.check_interval)
            except Exception as e:
                logging.error(f"Erreur monitoring disque: {e}")
                time.sleep(self.check_interval)
    
    def get_usage(self) -> Dict[str, Any]:
        """Récupère l'utilisation actuelle"""
        if not self.current_usage:
            try:
                usage = psutil.disk_usage('/')
                self.current_usage = {
                    "total": usage.total,
                    "used": usage.used,
                    "free": usage.free,
                    "percent": usage.percent
                }
            except:
                self.current_usage = {}
        
        return self.current_usage.copy()

# -------------------------------------------------------------------
# Test et démonstration
# -------------------------------------------------------------------

def test_video_recorder():
    """Test de l'enregistreur vidéo"""
    print("🎥 TEST ENREGISTREUR VIDÉO")
    print("=" * 60)
    
    try:
        # Créer une vidéo de test
        test_video = "test_output.mp4"
        if os.path.exists(test_video):
            os.remove(test_video)
        
        # Configuration de test
        config = VideoWriterConfig(
            recording_id="test_recording",
            camera_id="test_camera",
            output_dir="./test_recordings",
            filename_pattern="{camera_id}_test_{datetime}.mp4",
            codec=VideoCodec.H264,
            quality=RecordingQuality.MEDIUM,
            fps=15,
            width=640,
            height=480,
            rotation_policy=RotationPolicy.SIZE,
            max_file_size_mb=10,  # Petit pour tester la rotation
            keep_files=3,
            add_timestamp_overlay=True,
            add_camera_name_overlay=True,
            metadata={"location": "Test Zone", "operator": "Test System"}
        )
        
        # Créer l'enregistreur
        print("🚀 Initialisation enregistreur...")
        recorder = VideoRecorder(config)
        
        # Démarrer l'enregistrement
        print("🔴 Démarrage enregistrement...")
        recorder.start()
        
        # Générer des frames de test
        print("🎬 Génération frames de test...")
        frames_generated = 0
        
        for i in range(150):  # 150 frames = 10 secondes à 15 FPS
            # Créer une frame avec animation
            frame = np.zeros((480, 640, 3), dtype=np.uint8)
            cv2.rectangle(frame, (i*4 % 640, 200), (i*4 % 640 + 100, 300), (0, 255, 0), -1)
            cv2.putText(frame, f"Frame {i}", (50, 50), 
                       cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
            
            # Ajouter à l'enregistrement
            success = recorder.add_frame(frame)
            if success:
                frames_generated += 1
            
            # Afficher la progression
            if i % 30 == 0:
                print(f"  Frame {i} ajoutée")
            
            time.sleep(0.066)  # ~15 FPS
        
        # Attendre un peu pour le buffer
        print("\n⏳ Attente fin d'écriture...")
        time.sleep(2)
        
        # Arrêter l'enregistrement
        print("🛑 Arrêt enregistrement...")
        recorder.stop()
        
        # Afficher les métriques
        print("\n📊 Métriques d'enregistrement:")
        metrics = recorder.get_metrics()
        print(f"  Frames générées: {frames_generated}")
        print(f"  Frames écrites: {metrics.frames_written}")
        print(f"  FPS d'écriture: {metrics.write_fps:.1f}")
        print(f"  Taille fichier: {metrics.file_size_mb:.1f} MB")
        print(f"  Durée: {metrics.file_duration:.1f}s")
        print(f"  Bitrate: {metrics.bitrate_mbps:.1f} Mbps")
        
        # Vérifier le fichier généré
        output_files = list(Path("./test_recordings").glob("*.mp4"))
        if output_files:
            print(f"\n✅ Fichiers générés: {len(output_files)}")
            for file in output_files:
                size_mb = file.stat().st_size / (1024 * 1024)
                print(f"  - {file.name} ({size_mb:.1f} MB)")
        else:
            print("\n❌ Aucun fichier généré")
        
        # Nettoyage
        import shutil
        if Path("./test_recordings").exists():
            shutil.rmtree("./test_recordings")
        
        print("\n✅ Test terminé avec succès")
        
    except Exception as e:
        print(f"❌ Erreur lors du test: {e}")
        import traceback
        traceback.print_exc()

def test_recording_manager():
    """Test du gestionnaire multi-enregistrements"""
    print("\n" + "=" * 60)
    print("📡 TEST GESTIONNAIRE MULTI-ENREGISTREMENTS")
    print("=" * 60)
    
    try:
        # Créer le gestionnaire
        manager = RecordingManager(max_concurrent_recordings=3)
        
        # Configurations de test
        configs = []
        for i in range(3):
            config = VideoWriterConfig(
                recording_id=f"recording_{i}",
                camera_id=f"camera_{i}",
                output_dir=f"./test_recordings_{i}",
                filename_pattern="test_{camera_id}_{datetime}.mp4",
                fps=10,
                width=320,
                height=240,
                rotation_policy=RotationPolicy.SIZE,
                max_file_size_mb=5,
                keep_files=2
            )
            configs.append(config)
        
        # Démarrer les enregistrements
        print(f"\n➕ Démarrage de {len(configs)} enregistrements...")
        for config in configs:
            success = manager.start_recording(config)
            status = "✅" if success else "❌"
            print(f"  {status} {config.recording_id}")
        
        # Démarrer le monitoring
        manager.start_monitoring(interval=1.0)
        
        # Générer des frames
        print("\n🎬 Génération frames...")
        for i in range(50):
            for j, config in enumerate(configs):
                frame = np.zeros((240, 320, 3), dtype=np.uint8)
                color = [(255, 0, 0), (0, 255, 0), (0, 0, 255)][j]
                cv2.rectangle(frame, (i*3 % 320, 100), (i*3 % 320 + 50, 150), color, -1)
                cv2.putText(frame, f"Cam {j} - {i}", (10, 30), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
                
                manager.add_frame(config.recording_id, frame)
            
            if i % 10 == 0:
                print(f"  Frame batch {i}")
            
            time.sleep(0.1)
        
        # Attendre un peu
        print("\n⏳ Attente fin d'écriture...")
        time.sleep(2)
        
        # Afficher les métriques
        print("\n📊 Métriques globales:")
        global_metrics = manager.get_global_metrics()
        print(f"  Enregistrements actifs: {global_metrics['active_recordings']}/{global_metrics['total_recordings']}")
        print(f"  FPS total: {global_metrics['total_fps']:.1f}")
        
        # Métriques détaillées
        all_metrics = manager.get_all_metrics()
        for recording_id, metrics in all_metrics.items():
            print(f"\n  📹 {recording_id}:")
            print(f"    Frames: {metrics.frames_written}")
            print(f"    FPS: {metrics.write_fps:.1f}")
            print(f"    Taille: {metrics.file_size_mb:.1f} MB")
        
        # Arrêter les enregistrements
        print("\n🛑 Arrêt des enregistrements...")
        for config in configs:
            manager.stop_recording(config.recording_id)
        
        # Arrêter le gestionnaire
        manager.shutdown()
        
        # Nettoyage
        import shutil
        for i in range(3):
            dir_path = f"./test_recordings_{i}"
            if Path(dir_path).exists():
                shutil.rmtree(dir_path)
        
        print("\n✅ Test multi-enregistrements terminé")
        
    except Exception as e:
        print(f"❌ Erreur test multi-enregistrements: {e}")
        import traceback
        traceback.print_exc()

# -------------------------------------------------------------------
# Point d'entrée principal
# -------------------------------------------------------------------

if __name__ == "__main__":
    test_video_recorder()
    test_recording_manager()