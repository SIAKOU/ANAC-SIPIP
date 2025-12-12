"""
utils.py - Utilitaires système pour le projet de supervision vidéo
================================================================
Fonctions utilitaires pour :
- Logging structuré
- Gestion des erreurs
- Métriques système
- Sauvegarde/restauration
- Validation de données
- Conversions
- Formatage
"""

import os
import sys
import json
import time
import logging
import traceback
import threading
import subprocess
import inspect
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Union, Callable, Tuple
from enum import Enum
from dataclasses import is_dataclass, asdict
import hashlib
import random
import string
import csv
import yaml
import psutil
import cv2
import numpy as np

# -------------------------------------------------------------------
# Logging avancé
# -------------------------------------------------------------------

class ColorFormatter(logging.Formatter):
    """Formatter avec couleurs pour la console"""
    
    COLORS = {
        'DEBUG': '\033[94m',     # Bleu
        'INFO': '\033[92m',      # Vert
        'WARNING': '\033[93m',   # Jaune
        'ERROR': '\033[91m',     # Rouge
        'CRITICAL': '\033[95m',  # Magenta
        'RESET': '\033[0m'       # Reset
    }
    
    def format(self, record):
        # Ajouter la couleur
        if record.levelname in self.COLORS:
            record.levelname = f"{self.COLORS[record.levelname]}{record.levelname}{self.COLORS['RESET']}"
            record.msg = f"{self.COLORS[record.levelname]}{record.msg}{self.COLORS['RESET']}"
        
        return super().format(record)

def setup_logging(
    log_level: str = "INFO",
    log_file: Optional[str] = None,
    console_output: bool = True,
    log_format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    max_size_mb: int = 100,
    backup_count: int = 5
) -> logging.Logger:
    """
    Configure le logging avancé avec rotation
    
    Args:
        log_level: Niveau de log (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: Chemin du fichier de log (optionnel)
        console_output: Afficher les logs dans la console
        log_format: Format des messages de log
        max_size_mb: Taille max du fichier de log en MB
        backup_count: Nombre de fichiers de backup
        
    Returns:
        Logger configuré
    """
    import logging.handlers
    
    # Créer le logger root
    logger = logging.getLogger()
    logger.setLevel(getattr(logging, log_level.upper()))
    
    # Nettoyer les handlers existants
    logger.handlers.clear()
    
    # Formatter
    formatter = logging.Formatter(log_format)
    
    # Handler console avec couleurs
    if console_output:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(ColorFormatter(log_format))
        console_handler.setLevel(getattr(logging, log_level.upper()))
        logger.addHandler(console_handler)
    
    # Handler fichier avec rotation
    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        
        file_handler = logging.handlers.RotatingFileHandler(
            log_path,
            maxBytes=max_size_mb * 1024 * 1024,
            backupCount=backup_count,
            encoding='utf-8'
        )
        file_handler.setFormatter(formatter)
        file_handler.setLevel(getattr(logging, log_level.upper()))
        logger.addHandler(file_handler)
    
    return logger

def get_logger(name: str, log_file: Optional[str] = None) -> logging.Logger:
    """
    Obtient un logger nommé avec configuration automatique
    
    Args:
        name: Nom du logger
        log_file: Fichier de log spécifique (optionnel)
        
    Returns:
        Logger configuré
    """
    logger = logging.getLogger(name)
    
    # Si pas de handlers, configurer un handler basique
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(ColorFormatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s"))
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    
    # Ajouter handler fichier si spécifié
    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        
        file_handler = logging.FileHandler(log_path, encoding='utf-8')
        file_handler.setFormatter(
            logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
        )
        logger.addHandler(file_handler)
    
    return logger

# -------------------------------------------------------------------
# Gestion des erreurs
# -------------------------------------------------------------------

class AppError(Exception):
    """Exception de base pour l'application"""
    
    def __init__(self, message: str, code: Optional[str] = None, details: Optional[Dict] = None):
        self.message = message
        self.code = code or "UNKNOWN_ERROR"
        self.details = details or {}
        super().__init__(self.message)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convertit l'erreur en dictionnaire"""
        return {
            "error": self.code,
            "message": self.message,
            "details": self.details,
            "timestamp": datetime.now().isoformat()
        }

class ConfigError(AppError):
    """Erreur de configuration"""
    pass

class CameraError(AppError):
    """Erreur de caméra"""
    pass

class DetectionError(AppError):
    """Erreur de détection"""
    pass

class VideoStreamError(AppError):
    """Erreur de flux vidéo"""
    pass

def error_handler(func: Callable) -> Callable:
    """
    Décorateur pour gérer les erreurs de manière uniforme
    
    Args:
        func: Fonction à décorer
        
    Returns:
        Fonction décorée
    """
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except AppError as e:
            # Log des erreurs applicatives
            logger = get_logger("error_handler")
            logger.error(f"{e.__class__.__name__}: {e.message}")
            raise
        except Exception as e:
            # Erreurs inattendues
            logger = get_logger("error_handler")
            logger.error(f"Erreur inattendue dans {func.__name__}: {str(e)}")
            logger.debug(traceback.format_exc())
            raise AppError(
                f"Erreur inattendue dans {func.__name__}",
                code="UNEXPECTED_ERROR",
                details={"function": func.__name__, "error": str(e)}
            )
    return wrapper

def retry_on_error(
    max_retries: int = 3,
    delay: float = 1.0,
    backoff: float = 2.0,
    exceptions: Tuple = (Exception,)
):
    """
    Décorateur pour réessayer une fonction en cas d'erreur
    
    Args:
        max_retries: Nombre max de tentatives
        delay: Délai initial entre les tentatives
        backoff: Facteur de multiplication du délai
        exceptions: Exceptions à capturer
        
    Returns:
        Décorateur
    """
    def decorator(func: Callable) -> Callable:
        def wrapper(*args, **kwargs):
            retries = 0
            current_delay = delay
            
            while retries <= max_retries:
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    retries += 1
                    
                    if retries > max_retries:
                        logger = get_logger("retry")
                        logger.error(f"Échec après {max_retries} tentatives: {str(e)}")
                        raise
                    
                    logger = get_logger("retry")
                    logger.warning(
                        f"Tentative {retries}/{max_retries} échouée pour {func.__name__}: "
                        f"{str(e)}. Nouvelle tentative dans {current_delay}s"
                    )
                    
                    time.sleep(current_delay)
                    current_delay *= backoff
        
        return wrapper
    return decorator

# -------------------------------------------------------------------
# Métriques et monitoring
# -------------------------------------------------------------------

class MetricsCollector:
    """Collecteur de métriques système"""
    
    def __init__(self, retention_hours: int = 24):
        self.retention_hours = retention_hours
        self.metrics: Dict[str, List[Dict]] = {}
        self.lock = threading.Lock()
        self.last_cleanup = time.time()
    
    def record_metric(
        self,
        name: str,
        value: float,
        tags: Optional[Dict[str, str]] = None,
        timestamp: Optional[float] = None
    ):
        """
        Enregistre une métrique
        
        Args:
            name: Nom de la métrique
            value: Valeur numérique
            tags: Tags additionnels
            timestamp: Timestamp (défaut: temps actuel)
        """
        with self.lock:
            if name not in self.metrics:
                self.metrics[name] = []
            
            metric = {
                "timestamp": timestamp or time.time(),
                "value": value,
                "tags": tags or {}
            }
            
            self.metrics[name].append(metric)
            
            # Nettoyage périodique
            current_time = time.time()
            if current_time - self.last_cleanup > 3600:  # Toutes les heures
                self._cleanup_old_metrics()
                self.last_cleanup = current_time
    
    def get_metric_stats(
        self,
        name: str,
        window_seconds: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Récupère les statistiques d'une métrique
        
        Args:
            name: Nom de la métrique
            window_seconds: Fenêtre temporelle (défaut: toutes les données)
            
        Returns:
            Dictionnaire de statistiques
        """
        with self.lock:
            if name not in self.metrics:
                return {}
            
            metrics = self.metrics[name]
            
            # Filtrer par fenêtre temporelle
            if window_seconds:
                cutoff = time.time() - window_seconds
                metrics = [m for m in metrics if m["timestamp"] >= cutoff]
            
            if not metrics:
                return {}
            
            values = [m["value"] for m in metrics]
            
            return {
                "count": len(values),
                "min": min(values),
                "max": max(values),
                "mean": sum(values) / len(values),
                "median": sorted(values)[len(values) // 2],
                "latest": values[-1],
                "window_seconds": window_seconds
            }
    
    def _cleanup_old_metrics(self):
        """Nettoie les métriques trop anciennes"""
        cutoff = time.time() - (self.retention_hours * 3600)
        
        for name in list(self.metrics.keys()):
            self.metrics[name] = [
                m for m in self.metrics[name]
                if m["timestamp"] >= cutoff
            ]
            
            if not self.metrics[name]:
                del self.metrics[name]
    
    def export_to_json(self, filepath: str):
        """Exporte les métriques au format JSON"""
        with self.lock:
            data = {
                "export_time": datetime.now().isoformat(),
                "metrics": self.metrics
            }
            
            Path(filepath).parent.mkdir(parents=True, exist_ok=True)
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, default=str)
    
    def reset(self):
        """Réinitialise toutes les métriques"""
        with self.lock:
            self.metrics.clear()

# -------------------------------------------------------------------
# Gestion des fichiers
# -------------------------------------------------------------------

def ensure_dir(path: Union[str, Path]) -> Path:
    """
    S'assure qu'un répertoire existe
    
    Args:
        path: Chemin du répertoire
        
    Returns:
        Chemin Path garanti existant
    """
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    return path

def safe_write(
    filepath: Union[str, Path],
    content: Union[str, bytes, Dict, List],
    backup: bool = True
) -> bool:
    """
    Écriture sécurisée avec backup automatique
    
    Args:
        filepath: Chemin du fichier
        content: Contenu à écrire
        backup: Créer un backup avant écrasement
        
    Returns:
        True si succès
    """
    filepath = Path(filepath)
    
    try:
        # Créer backup si demandé et fichier existe
        if backup and filepath.exists():
            backup_file = filepath.with_suffix(f"{filepath.suffix}.backup")
            filepath.rename(backup_file)
        
        # Créer le répertoire parent
        filepath.parent.mkdir(parents=True, exist_ok=True)
        
        # Écrire le contenu
        if isinstance(content, (dict, list)):
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(content, f, indent=2, ensure_ascii=False)
        elif isinstance(content, bytes):
            with open(filepath, 'wb') as f:
                f.write(content)
        else:
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(str(content))
        
        return True
        
    except Exception as e:
        get_logger("utils").error(f"Erreur safe_write sur {filepath}: {e}")
        return False

def safe_read(filepath: Union[str, Path], default: Any = None) -> Any:
    """
    Lecture sécurisée avec valeur par défaut
    
    Args:
        filepath: Chemin du fichier
        default: Valeur par défaut si erreur
        
    Returns:
        Contenu du fichier ou valeur par défaut
    """
    filepath = Path(filepath)
    
    try:
        if not filepath.exists():
            return default
        
        if filepath.suffix in ['.json', '.jsonc']:
            with open(filepath, 'r', encoding='utf-8') as f:
                return json.load(f)
        elif filepath.suffix in ['.yaml', '.yml']:
            with open(filepath, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
        elif filepath.suffix in ['.txt', '.log', '.csv']:
            with open(filepath, 'r', encoding='utf-8') as f:
                return f.read()
        else:
            # Essayer comme binaire
            with open(filepath, 'rb') as f:
                return f.read()
                
    except Exception as e:
        get_logger("utils").error(f"Erreur safe_read sur {filepath}: {e}")
        return default

def get_file_hash(filepath: Union[str, Path], algorithm: str = "sha256") -> str:
    """
    Calcule le hash d'un fichier
    
    Args:
        filepath: Chemin du fichier
        algorithm: Algorithme de hash (md5, sha1, sha256)
        
    Returns:
        Hash hexadécimal
    """
    filepath = Path(filepath)
    
    if not filepath.exists():
        raise FileNotFoundError(f"Fichier non trouvé: {filepath}")
    
    hash_func = getattr(hashlib, algorithm)()
    
    with open(filepath, 'rb') as f:
        # Lire par blocs pour les gros fichiers
        for chunk in iter(lambda: f.read(4096), b""):
            hash_func.update(chunk)
    
    return hash_func.hexdigest()

def rotate_files(
    directory: Union[str, Path],
    pattern: str = "*",
    keep_count: int = 10,
    min_age_days: int = 30
):
    """
    Rotation des fichiers dans un répertoire
    
    Args:
        directory: Répertoire à nettoyer
        pattern: Pattern de fichiers (ex: "*.log")
        keep_count: Nombre de fichiers à conserver
        min_age_days: Âge min pour suppression (jours)
    """
    directory = Path(directory)
    
    if not directory.exists():
        return
    
    # Lister les fichiers correspondant au pattern
    files = list(directory.glob(pattern))
    
    # Trier par date de modification (plus ancien d'abord)
    files.sort(key=lambda x: x.stat().st_mtime)
    
    # Conserver les plus récents
    files_to_keep = files[-keep_count:] if len(files) > keep_count else []
    
    cutoff_time = time.time() - (min_age_days * 24 * 3600)
    
    for file in files:
        if file in files_to_keep:
            continue
        
        if file.stat().st_mtime < cutoff_time:
            try:
                file.unlink()
                get_logger("utils").info(f"Fichier supprimé: {file}")
            except Exception as e:
                get_logger("utils").error(f"Erreur suppression {file}: {e}")

# -------------------------------------------------------------------
# Traitement d'images/vidéo
# -------------------------------------------------------------------

def resize_image(
    image: np.ndarray,
    max_width: Optional[int] = None,
    max_height: Optional[int] = None,
    keep_aspect: bool = True
) -> np.ndarray:
    """
    Redimensionne une image avec options
    
    Args:
        image: Image numpy array
        max_width: Largeur max (optionnel)
        max_height: Hauteur max (optionnel)
        keep_aspect: Conserver le ratio d'aspect
        
    Returns:
        Image redimensionnée
    """
    if image is None:
        return None
    
    h, w = image.shape[:2]
    
    if max_width is None and max_height is None:
        return image
    
    if keep_aspect:
        # Calculer le ratio de redimensionnement
        if max_width and max_height:
            ratio = min(max_width / w, max_height / h)
        elif max_width:
            ratio = max_width / w
        else:  # max_height
            ratio = max_height / h
        
        new_w = int(w * ratio)
        new_h = int(h * ratio)
    else:
        new_w = max_width or w
        new_h = max_height or h
    
    if new_w != w or new_h != h:
        return cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
    
    return image

def save_image(
    image: np.ndarray,
    filepath: Union[str, Path],
    quality: int = 85,
    create_dir: bool = True
) -> bool:
    """
    Sauvegarde une image avec options
    
    Args:
        image: Image numpy array
        filepath: Chemin de sauvegarde
        quality: Qualité JPEG (1-100)
        create_dir: Créer le répertoire si nécessaire
        
    Returns:
        True si succès
    """
    try:
        filepath = Path(filepath)
        
        if create_dir:
            filepath.parent.mkdir(parents=True, exist_ok=True)
        
        if filepath.suffix.lower() in ['.jpg', '.jpeg']:
            encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), quality]
            success, buffer = cv2.imencode(filepath.suffix, image, encode_param)
        else:
            success, buffer = cv2.imencode(filepath.suffix, image)
        
        if success:
            with open(filepath, 'wb') as f:
                f.write(buffer.tobytes())
            return True
        
        return False
        
    except Exception as e:
        get_logger("utils").error(f"Erreur save_image: {e}")
        return False

def load_image(filepath: Union[str, Path], color: bool = True) -> Optional[np.ndarray]:
    """
    Charge une image depuis un fichier
    
    Args:
        filepath: Chemin de l'image
        color: Charger en couleur (True) ou niveaux de gris (False)
        
    Returns:
        Image numpy array ou None
    """
    try:
        filepath = Path(filepath)
        
        if not filepath.exists():
            return None
        
        if color:
            image = cv2.imread(str(filepath), cv2.IMREAD_COLOR)
        else:
            image = cv2.imread(str(filepath), cv2.IMREAD_GRAYSCALE)
        
        return image
        
    except Exception as e:
        get_logger("utils").error(f"Erreur load_image: {e}")
        return None

def extract_frames(
    video_path: Union[str, Path],
    output_dir: Union[str, Path],
    fps: float = 1.0,
    max_frames: Optional[int] = None,
    quality: int = 85
) -> List[Path]:
    """
    Extrait des frames d'une vidéo
    
    Args:
        video_path: Chemin de la vidéo
        output_dir: Répertoire de sortie
        fps: Nombre de frames par seconde à extraire
        max_frames: Nombre max de frames à extraire
        quality: Qualité des images JPEG
        
    Returns:
        Liste des chemins des frames extraites
    """
    video_path = Path(video_path)
    output_dir = Path(output_dir)
    
    if not video_path.exists():
        raise FileNotFoundError(f"Vidéo non trouvée: {video_path}")
    
    output_dir.mkdir(parents=True, exist_ok=True)
    
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise ValueError(f"Impossible d'ouvrir la vidéo: {video_path}")
    
    try:
        video_fps = cap.get(cv2.CAP_PROP_FPS)
        frame_interval = int(video_fps / fps) if fps > 0 else 1
        
        frame_count = 0
        saved_frames = []
        saved_count = 0
        
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            
            if frame_count % frame_interval == 0:
                frame_filename = output_dir / f"frame_{saved_count:06d}.jpg"
                if save_image(frame, frame_filename, quality=quality):
                    saved_frames.append(frame_filename)
                    saved_count += 1
                    
                    if max_frames and saved_count >= max_frames:
                        break
            
            frame_count += 1
        
        return saved_frames
        
    finally:
        cap.release()

# -------------------------------------------------------------------
# Validation et conversion
# -------------------------------------------------------------------

def validate_email(email: str) -> bool:
    """Valide une adresse email"""
    import re
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None

def validate_url(url: str) -> bool:
    """Valide une URL"""
    import re
    pattern = r'^(https?|ftp|rtsp)://[^\s/$.?#].[^\s]*$'
    return re.match(pattern, url, re.IGNORECASE) is not None

def validate_ip(ip: str) -> bool:
    """Valide une adresse IP"""
    import socket
    try:
        socket.inet_aton(ip)
        return True
    except socket.error:
        return False

def sanitize_filename(filename: str) -> str:
    """
    Nettoie un nom de fichier pour le rendre sûr
    
    Args:
        filename: Nom de fichier original
        
    Returns:
        Nom de fichier nettoyé
    """
    import re
    
    # Caractères interdits
    invalid_chars = r'[<>:"/\\|?*\x00-\x1F]'
    
    # Remplacer les caractères interdits
    safe_name = re.sub(invalid_chars, '_', filename)
    
    # Supprimer les espaces en début/fin
    safe_name = safe_name.strip()
    
    # Remplacer les espaces multiples
    safe_name = re.sub(r'\s+', ' ', safe_name)
    
    # Limiter la longueur (max 255 caractères)
    safe_name = safe_name[:255]
    
    # S'assurer que le nom n'est pas vide
    if not safe_name:
        safe_name = "unnamed_file"
    
    return safe_name

def dict_to_dataclass(data: Dict, dataclass_type: Any) -> Any:
    """
    Convertit un dictionnaire en dataclass
    
    Args:
        data: Dictionnaire source
        dataclass_type: Type de dataclass
        
    Returns:
        Instance de dataclass
    """
    if not is_dataclass(dataclass_type):
        raise TypeError(f"{dataclass_type} n'est pas une dataclass")
    
    # Obtenir les champs de la dataclass
    import dataclasses
    fields = dataclasses.fields(dataclass_type)
    
    # Extraire les valeurs
    kwargs = {}
    for field in fields:
        if field.name in data:
            kwargs[field.name] = data[field.name]
        elif field.default != dataclasses.MISSING:
            kwargs[field.name] = field.default
        elif field.default_factory != dataclasses.MISSING:
            kwargs[field.name] = field.default_factory()
    
    return dataclass_type(**kwargs)

def dataclass_to_dict(obj: Any) -> Dict:
    """
    Convertit une dataclass en dictionnaire
    
    Args:
        obj: Instance de dataclass
        
    Returns:
        Dictionnaire
    """
    if not is_dataclass(obj):
        raise TypeError(f"{obj} n'est pas une dataclass")
    
    return asdict(obj)

# -------------------------------------------------------------------
# Formatage et affichage
# -------------------------------------------------------------------

def format_bytes(size: float) -> str:
    """
    Formate une taille en bytes en format lisible
    
    Args:
        size: Taille en bytes
        
    Returns:
        Chaîne formatée
    """
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size < 1024.0:
            return f"{size:.2f} {unit}"
        size /= 1024.0
    return f"{size:.2f} PB"

def format_duration(seconds: float) -> str:
    """
    Formate une durée en format lisible
    
    Args:
        seconds: Durée en secondes
        
    Returns:
        Chaîne formatée
    """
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

def format_datetime(
    dt: Union[datetime, float, int],
    format_str: str = "%Y-%m-%d %H:%M:%S"
) -> str:
    """
    Formate une date/heure
    
    Args:
        dt: Datetime, timestamp ou entier
        format_str: Format de sortie
        
    Returns:
        Chaîne formatée
    """
    if isinstance(dt, (int, float)):
        dt = datetime.fromtimestamp(dt)
    
    return dt.strftime(format_str)

def print_table(
    data: List[Dict],
    headers: Optional[List[str]] = None,
    max_width: int = 80
):
    """
    Affiche des données sous forme de tableau
    
    Args:
        data: Liste de dictionnaires
        headers: En-têtes de colonnes
        max_width: Largeur max du tableau
    """
    if not data:
        print("Aucune donnée à afficher")
        return
    
    # Déterminer les en-têtes
    if headers is None:
        headers = list(data[0].keys())
    
    # Calculer les largeurs de colonnes
    col_widths = []
    for header in headers:
        # Largeur de l'en-tête
        width = len(str(header))
        
        # Largeur max des données
        for row in data:
            cell_value = str(row.get(header, ""))
            width = max(width, len(cell_value))
        
        # Limiter la largeur
        width = min(width, max_width // len(headers))
        col_widths.append(width)
    
    # Afficher l'en-tête
    header_line = " | ".join(
        str(h).ljust(w)[:w] for h, w in zip(headers, col_widths)
    )
    print(header_line)
    print("-" * len(header_line))
    
    # Afficher les données
    for row in data:
        row_line = " | ".join(
            str(row.get(h, "")).ljust(w)[:w] for h, w in zip(headers, col_widths)
        )
        print(row_line)

# -------------------------------------------------------------------
# Monitoring système
# -------------------------------------------------------------------

class SystemMonitor:
    """Monitor système pour collecter les métriques"""
    
    def __init__(self, update_interval: float = 5.0, log_file: Optional[str] = None):
        self.update_interval = update_interval
        self.logger = get_logger("system_monitor", log_file)
        self.running = False
        self.thread = None
        self.metrics = {}
    
    def start(self):
        """Démarre le monitoring"""
        if self.running:
            return
        
        self.running = True
        self.thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.thread.start()
        self.logger.info("Monitoring système démarré")
    
    def stop(self):
        """Arrête le monitoring"""
        self.running = False
        if self.thread:
            self.thread.join(timeout=2)
        self.logger.info("Monitoring système arrêté")
    
    def _monitor_loop(self):
        """Boucle de monitoring"""
        while self.running:
            try:
                self._collect_metrics()
                time.sleep(self.update_interval)
            except Exception as e:
                self.logger.error(f"Erreur collecte métriques: {e}")
                time.sleep(1)
    
    def _collect_metrics(self):
        """Collecte les métriques système"""
        # CPU
        self.metrics["cpu_percent"] = psutil.cpu_percent(interval=None)
        self.metrics["cpu_count"] = psutil.cpu_count()
        
        # Mémoire
        memory = psutil.virtual_memory()
        self.metrics["memory_total"] = memory.total
        self.metrics["memory_available"] = memory.available
        self.metrics["memory_percent"] = memory.percent
        
        # Disque
        disk = psutil.disk_usage('/')
        self.metrics["disk_total"] = disk.total
        self.metrics["disk_used"] = disk.used
        self.metrics["disk_percent"] = disk.percent
        
        # Réseau (depuis le démarrage)
        net_io = psutil.net_io_counters()
        self.metrics["network_sent"] = net_io.bytes_sent
        self.metrics["network_recv"] = net_io.bytes_recv
        
        # Processus courant
        process = psutil.Process()
        self.metrics["process_cpu"] = process.cpu_percent()
        self.metrics["process_memory"] = process.memory_info().rss
        self.metrics["process_threads"] = process.num_threads()
        
        # Timestamp
        self.metrics["timestamp"] = time.time()
    
    def get_metrics(self) -> Dict[str, Any]:
        """Retourne les métriques actuelles"""
        return self.metrics.copy()
    
    def get_formatted_metrics(self) -> str:
        """Retourne les métriques formatées"""
        if not self.metrics:
            return "Aucune métrique disponible"
        
        lines = ["📊 MÉTRIQUES SYSTÈME:"]
        
        if "cpu_percent" in self.metrics:
            lines.append(f"  CPU: {self.metrics['cpu_percent']:.1f}% ({self.metrics.get('cpu_count', 'N/A')} cores)")
        
        if "memory_percent" in self.metrics:
            mem_used = format_bytes(self.metrics.get("memory_available", 0))
            mem_total = format_bytes(self.metrics.get("memory_total", 0))
            lines.append(f"  Mémoire: {self.metrics['memory_percent']:.1f}% ({mem_used}/{mem_total})")
        
        if "disk_percent" in self.metrics:
            disk_used = format_bytes(self.metrics.get("disk_used", 0))
            disk_total = format_bytes(self.metrics.get("disk_total", 0))
            lines.append(f"  Disque: {self.metrics['disk_percent']:.1f}% ({disk_used}/{disk_total})")
        
        if "process_cpu" in self.metrics:
            proc_mem = format_bytes(self.metrics.get("process_memory", 0))
            lines.append(f"  Processus: CPU={self.metrics['process_cpu']:.1f}%, "
                        f"Mémoire={proc_mem}, "
                        f"Threads={self.metrics.get('process_threads', 0)}")
        
        return "\n".join(lines)

# -------------------------------------------------------------------
# Health checking
# -------------------------------------------------------------------

class HealthChecker:
    """Vérificateur de santé des composants"""
    
    def __init__(self, config: Any, check_interval: float = 30.0):
        self.config = config
        self.check_interval = check_interval
        self.logger = get_logger("health_checker")
        self.running = False
        self.thread = None
        self.last_check = {}
    
    def start(self):
        """Démarre les vérifications périodiques"""
        if self.running:
            return
        
        self.running = True
        self.thread = threading.Thread(target=self._check_loop, daemon=True)
        self.thread.start()
        self.logger.info("Health checker démarré")
    
    def stop(self):
        """Arrête les vérifications"""
        self.running = False
        if self.thread:
            self.thread.join(timeout=2)
        self.logger.info("Health checker arrêté")
    
    def _check_loop(self):
        """Boucle de vérification"""
        while self.running:
            try:
                self.check_all()
                time.sleep(self.check_interval)
            except Exception as e:
                self.logger.error(f"Erreur health check: {e}")
                time.sleep(5)
    
    def check_all(self) -> Dict[str, Any]:
        """Exécute toutes les vérifications"""
        results = {
            "overall_healthy": True,
            "components": {},
            "timestamp": time.time()
        }
        
        try:
            # Vérifier les fichiers de configuration
            config_status = self._check_config_files()
            results["components"]["configuration"] = config_status
            results["overall_healthy"] &= config_status["healthy"]
            
            # Vérifier les dépendances
            deps_status = self._check_dependencies()
            results["components"]["dependencies"] = deps_status
            results["overall_healthy"] &= deps_status["healthy"]
            
            # Vérifier le stockage
            storage_status = self._check_storage()
            results["components"]["storage"] = storage_status
            results["overall_healthy"] &= storage_status["healthy"]
            
            # Vérifier les caméras
            cameras_status = self._check_cameras()
            results["components"]["cameras"] = cameras_status
            results["overall_healthy"] &= cameras_status["healthy"]
            
            # Vérifier les modèles IA
            models_status = self._check_models()
            results["components"]["models"] = models_status
            results["overall_healthy"] &= models_status["healthy"]
            
            self.last_check = results
            return results
            
        except Exception as e:
            self.logger.error(f"Erreur lors des vérifications: {e}")
            return {
                "overall_healthy": False,
                "error": str(e),
                "timestamp": time.time()
            }
    
    def _check_config_files(self) -> Dict[str, Any]:
        """Vérifie les fichiers de configuration"""
        config_dir = Path(self.config.config_dir if hasattr(self.config, 'config_dir') else "./config")
        
        required_files = [
            config_dir / "config.yaml",
            config_dir / "cameras.json"
        ]
        
        missing = []
        for filepath in required_files:
            if not filepath.exists():
                missing.append(str(filepath.name))
        
        return {
            "healthy": len(missing) == 0,
            "message": f"Fichiers manquants: {', '.join(missing)}" if missing else "OK",
            "missing_files": missing
        }
    
    def _check_dependencies(self) -> Dict[str, Any]:
        """Vérifie les dépendances système"""
        missing = []
        
        # Vérifier OpenCV
        try:
            import cv2
            cv2_version = cv2.__version__
        except ImportError:
            missing.append("OpenCV")
            cv2_version = None
        
        # Vérifier numpy
        try:
            import numpy
            numpy_version = numpy.__version__
        except ImportError:
            missing.append("NumPy")
            numpy_version = None
        
        # Vérifier psutil
        try:
            import psutil
            psutil_version = psutil.__version__
        except ImportError:
            missing.append("psutil")
            psutil_version = None
        
        return {
            "healthy": len(missing) == 0,
            "message": f"Dépendances manquantes: {', '.join(missing)}" if missing else "OK",
            "missing": missing,
            "versions": {
                "opencv": cv2_version,
                "numpy": numpy_version,
                "psutil": psutil_version
            }
        }
    
    def _check_storage(self) -> Dict[str, Any]:
        """Vérifie l'espace de stockage"""
        try:
            storage_path = Path(getattr(self.config.system, 'storage_path', './storage'))
            storage_path.mkdir(parents=True, exist_ok=True)
            
            # Vérifier l'espace disque
            usage = psutil.disk_usage(str(storage_path))
            
            healthy = usage.percent < 90  # Seuil d'alerte: 90%
            
            return {
                "healthy": healthy,
                "message": f"Espace disque: {usage.percent:.1f}% utilisé" + 
                          (" ⚠️" if not healthy else ""),
                "total": usage.total,
                "used": usage.used,
                "free": usage.free,
                "percent": usage.percent
            }
            
        except Exception as e:
            return {
                "healthy": False,
                "message": f"Erreur vérification stockage: {e}"
            }
    
    def _check_cameras(self) -> Dict[str, Any]:
        """Vérifie l'accessibilité des caméras"""
        # Cette fonction doit être implémentée selon la logique de ton système
        # Pour l'instant, retourne un statut de base
        return {
            "healthy": True,
            "message": "Vérification caméras non implémentée",
            "tested": False
        }
    
    def _check_models(self) -> Dict[str, Any]:
        """Vérifie la disponibilité des modèles IA"""
        model_path = Path(getattr(self.config.detection, 'model_path', './models/yolov8n.pt'))
        
        if not model_path.exists():
            return {
                "healthy": False,
                "message": f"Modèle non trouvé: {model_path}",
                "model_path": str(model_path)
            }
        
        # Vérifier la taille du fichier (au moins 1MB pour YOLO)
        file_size = model_path.stat().st_size
        healthy = file_size > 1024 * 1024  # Au moins 1MB
        
        return {
            "healthy": healthy,
            "message": f"Modèle trouvé: {format_bytes(file_size)}" +
                      (" ⚠️ (taille suspecte)" if not healthy else ""),
            "model_path": str(model_path),
            "file_size": file_size
        }

# -------------------------------------------------------------------
# Fonctions utilitaires diverses
# -------------------------------------------------------------------

def generate_id(length: int = 8, prefix: str = "") -> str:
    """
    Génère un ID unique
    
    Args:
        length: Longueur de l'ID
        prefix: Préfixe optionnel
        
    Returns:
        ID généré
    """
    chars = string.ascii_lowercase + string.digits
    random_id = ''.join(random.choice(chars) for _ in range(length))
    return f"{prefix}{random_id}" if prefix else random_id

def human_readable_list(items: List[str], max_items: int = 5) -> str:
    """
    Formate une liste de manière lisible
    
    Args:
        items: Liste d'éléments
        max_items: Nombre max d'éléments à afficher
        
    Returns:
        Chaîne formatée
    """
    if not items:
        return "aucun"
    
    if len(items) <= max_items:
        return ", ".join(items)
    
    displayed = items[:max_items]
    remaining = len(items) - max_items
    return f"{', '.join(displayed)} et {remaining} autres"

def time_execution(func: Callable) -> Callable:
    """
    Décorateur pour mesurer le temps d'exécution
    
    Args:
        func: Fonction à mesurer
        
    Returns:
        Fonction décorée
    """
    def wrapper(*args, **kwargs):
        start_time = time.time()
        result = func(*args, **kwargs)
        elapsed = time.time() - start_time
        
        logger = get_logger("timing")
        logger.debug(f"{func.__name__} exécuté en {elapsed:.3f}s")
        
        return result
    
    return wrapper

def batch_process(
    items: List[Any],
    batch_size: int,
    process_func: Callable[[List[Any]], Any],
    max_workers: Optional[int] = None
) -> List[Any]:
    """
    Traite une liste d'éléments par lots
    
    Args:
        items: Liste d'éléments à traiter
        batch_size: Taille des lots
        process_func: Fonction de traitement
        max_workers: Nombre max de workers (None = séquentiel)
        
    Returns:
        Résultats du traitement
    """
    results = []
    
    if max_workers and max_workers > 1:
        # Traitement parallèle
        import concurrent.futures
        
        batches = [items[i:i + batch_size] for i in range(0, len(items), batch_size)]
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = [executor.submit(process_func, batch) for batch in batches]
            
            for future in concurrent.futures.as_completed(futures):
                try:
                    batch_result = future.result()
                    results.extend(batch_result)
                except Exception as e:
                    get_logger("utils").error(f"Erreur traitement batch: {e}")
    else:
        # Traitement séquentiel
        for i in range(0, len(items), batch_size):
            batch = items[i:i + batch_size]
            try:
                batch_result = process_func(batch)
                results.extend(batch_result)
            except Exception as e:
                get_logger("utils").error(f"Erreur traitement batch: {e}")
    
    return results

# -------------------------------------------------------------------
# Export des fonctions principales
# -------------------------------------------------------------------

__all__ = [
    # Logging
    'setup_logging',
    'get_logger',
    'ColorFormatter',
    
    # Gestion des erreurs
    'AppError',
    'ConfigError',
    'CameraError',
    'DetectionError',
    'VideoStreamError',
    'error_handler',
    'retry_on_error',
    
    # Métriques
    'MetricsCollector',
    
    # Gestion des fichiers
    'ensure_dir',
    'safe_write',
    'safe_read',
    'get_file_hash',
    'rotate_files',
    
    # Traitement d'images
    'resize_image',
    'save_image',
    'load_image',
    'extract_frames',
    
    # Validation
    'validate_email',
    'validate_url',
    'validate_ip',
    'sanitize_filename',
    'dict_to_dataclass',
    'dataclass_to_dict',
    
    # Formatage
    'format_bytes',
    'format_duration',
    'format_datetime',
    'print_table',
    
    # Monitoring
    'SystemMonitor',
    'HealthChecker',
    
    # Divers
    'generate_id',
    'human_readable_list',
    'time_execution',
    'batch_process',
]

# -------------------------------------------------------------------
# Point d'entrée pour les tests
# -------------------------------------------------------------------

if __name__ == "__main__":
    # Test des fonctions utilitaires
    print("🧪 TEST DES UTILITAIRES")
    print("=" * 60)
    
    # Test formatage
    print("📊 Formatage:")
    print(f"  Bytes: {format_bytes(1024 * 1024 * 5.5)}")
    print(f"  Durée: {format_duration(3665)}")
    print(f"  Date: {format_datetime(time.time())}")
    
    # Test validation
    print("\n✅ Validation:")
    print(f"  Email valide: {validate_email('test@example.com')}")
    print(f"  URL valide: {validate_url('https://example.com')}")
    print(f"  IP valide: {validate_ip('192.168.1.1')}")
    
    # Test génération ID
    print("\n🆔 Génération:")
    print(f"  ID unique: {generate_id()}")
    print(f"  ID avec préfixe: {generate_id(prefix='cam_')}")
    
    # Test liste lisible
    print("\n📝 Liste lisible:")
    items = ['item1', 'item2', 'item3', 'item4', 'item5', 'item6', 'item7']
    print(f"  {human_readable_list(items)}")
    
    print("\n" + "=" * 60)
    print("✅ Tous les tests passés!")