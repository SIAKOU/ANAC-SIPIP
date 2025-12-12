"""
alert_manager.py - Gestionnaire d'alertes intelligent
==================================================

Gestion complète des alertes :
- Réception et classification des alertes
- Gestion des seuils et cooldowns
- Multiples canaux de notification
- Historique et statistiques
- Escalade automatique
- Intégration avec systèmes externes
"""

import os
import sys
import time
import json
import logging
import threading
import smtplib
import requests
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any, Union, Callable
from dataclasses import dataclass, field, asdict
from enum import Enum
import queue
import hashlib
import sqlite3
from sqlite3 import OperationalError
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.image import MIMEImage

# Import des utilitaires
from utils import get_logger, format_datetime, safe_write, safe_read

# -------------------------------------------------------------------
# Types et Enums
# -------------------------------------------------------------------

class AlertLevel(Enum):
    """Niveaux d'alerte"""
    INFO = "info"           # Information
    LOW = "low"            # Basse priorité
    MEDIUM = "medium"      # Priorité moyenne
    HIGH = "high"          # Haute priorité
    CRITICAL = "critical"  # Priorité critique

class AlertType(Enum):
    """Types d'alerte"""
    MOTION = "motion"              # Détection de mouvement
    PERSON = "person"              # Personne détectée
    NO_VEST = "no_vest"           # Personne sans gilet
    VEHICLE = "vehicle"           # Véhicule détecté
    PARKING_FULL = "parking_full" # Parking plein
    ZONE_INTRUSION = "zone_intrusion" # Intrusion dans une zone
    SYSTEM = "system"             # Alerte système
    CAMERA = "camera"             # Problème caméra
    STORAGE = "storage"           # Problème stockage
    NETWORK = "network"           # Problème réseau
    CUSTOM = "custom"             # Alerte personnalisée

class AlertStatus(Enum):
    """Statuts d'alerte"""
    ACTIVE = "active"      # Alerte active
    ACKNOWLEDGED = "acknowledged"  # Alerte acquittée
    RESOLVED = "resolved"  # Alerte résolue
    EXPIRED = "expired"    # Alerte expirée

class NotificationChannel(Enum):
    """Canaux de notification"""
    LOG = "log"           # Logs système
    EMAIL = "email"       # Email
    WEBHOOK = "webhook"   # Webhook HTTP
    SMS = "sms"           # SMS (à implémenter)
    SLACK = "slack"       # Slack (à implémenter)
    TELEGRAM = "telegram" # Telegram (à implémenter)
    API = "api"           # API interne

# -------------------------------------------------------------------
# Classes de données
# -------------------------------------------------------------------

@dataclass
class Alert:
    """
    Classe représentant une alerte
    """
    id: str
    camera_id: str
    type: AlertType
    level: AlertLevel
    message: str
    timestamp: float
    
    # Données additionnelles
    data: Dict[str, Any] = field(default_factory=dict)
    status: AlertStatus = AlertStatus.ACTIVE
    acknowledged_by: Optional[str] = None
    acknowledged_at: Optional[float] = None
    resolved_at: Optional[float] = None
    
    # Coordonnées
    coordinates: Optional[List[float]] = None  # [x, y, w, h] ou polygon
    zone_id: Optional[str] = None
    
    # Métriques
    confidence: float = 0.0
    duration: float = 0.0  # Durée en secondes
    
    # Media
    snapshot_path: Optional[str] = None
    video_clip_path: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convertit en dictionnaire"""
        data = asdict(self)
        data['type'] = self.type.value
        data['level'] = self.level.value
        data['status'] = self.status.value
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Alert':
        """Crée une instance à partir d'un dictionnaire"""
        # Convertir les strings en Enums
        if isinstance(data.get('type'), str):
            data['type'] = AlertType(data['type'])
        if isinstance(data.get('level'), str):
            data['level'] = AlertLevel(data['level'])
        if isinstance(data.get('status'), str):
            data['status'] = AlertStatus(data['status'])
        
        return cls(**data)
    
    def get_age(self) -> float:
        """Retourne l'âge de l'alerte en secondes"""
        return time.time() - self.timestamp
    
    def is_expired(self, ttl: int = 3600) -> bool:
        """Vérifie si l'alerte a expiré"""
        return self.get_age() > ttl
    
    def acknowledge(self, user: str = "system"):
        """Acquitte l'alerte"""
        self.status = AlertStatus.ACKNOWLEDGED
        self.acknowledged_by = user
        self.acknowledged_at = time.time()
    
    def resolve(self):
        """Marque l'alerte comme résolue"""
        self.status = AlertStatus.RESOLVED
        self.resolved_at = time.time()

@dataclass
class AlertRule:
    """
    Règle de gestion des alertes
    """
    name: str
    alert_type: AlertType
    conditions: Dict[str, Any]
    actions: List[Dict[str, Any]]
    cooldown: int = 300  # Secondes entre alertes similaires
    enabled: bool = True
    priority: int = 1
    
    def matches(self, alert: Alert) -> bool:
        """Vérifie si l'alerte correspond à la règle"""
        # Vérifier le type
        if alert.type != self.alert_type:
            return False
        
        # Vérifier les conditions
        for key, expected in self.conditions.items():
            actual = alert.data.get(key)
            
            if actual is None:
                return False
            
            # Comparaison selon le type
            if isinstance(expected, list):
                if actual not in expected:
                    return False
            elif isinstance(expected, dict):
                # Opérateurs de comparaison
                op = expected.get('operator', 'eq')
                value = expected.get('value')
                
                if op == 'eq' and actual != value:
                    return False
                elif op == 'ne' and actual == value:
                    return False
                elif op == 'gt' and actual <= value:
                    return False
                elif op == 'lt' and actual >= value:
                    return False
                elif op == 'gte' and actual < value:
                    return False
                elif op == 'lte' and actual > value:
                    return False
                elif op == 'in' and actual not in value:
                    return False
                elif op == 'not_in' and actual in value:
                    return False
            elif actual != expected:
                return False
        
        return True

@dataclass
class NotificationConfig:
    """
    Configuration des notifications
    """
    # Email
    email_enabled: bool = False
    smtp_server: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    sender_email: str = ""
    recipients: List[str] = field(default_factory=list)
    
    # Webhook
    webhook_enabled: bool = False
    webhook_url: str = ""
    webhook_headers: Dict[str, str] = field(default_factory=dict)
    webhook_timeout: int = 5
    
    # Logging
    log_enabled: bool = True
    log_file: str = "./logs/alerts.log"
    
    # Filtres
    min_level: AlertLevel = AlertLevel.LOW
    alert_types: List[AlertType] = field(default_factory=list)  # Vide = tous
    
    # Templates
    email_template: Optional[str] = None
    webhook_template: Optional[str] = None

# -------------------------------------------------------------------
# Gestionnaire d'alertes principal
# -------------------------------------------------------------------

class AlertManager:
    """
    Gestionnaire d'alertes intelligent avec :
    - Classification automatique
    - Gestion des cooldowns
    - Multiples canaux de notification
    - Historique SQLite
    - Escalade automatique
    """
    
    def __init__(self, config: NotificationConfig, system_config: Any = None):
        """
        Initialise le gestionnaire d'alertes
        
        Args:
            config: Configuration des notifications
            system_config: Configuration système (optionnel)
        """
        self.config = config
        self.system_config = system_config
        self.logger = get_logger("alert_manager")
        
        # File d'alertes
        self.alert_queue = queue.Queue(maxsize=1000)
        self.active_alerts: Dict[str, Alert] = {}
        self.alert_history: List[Alert] = []
        
        # Règles et cooldowns
        self.rules: List[AlertRule] = []
        self.cooldowns: Dict[str, float] = {}  # clé -> timestamp dernier déclenchement
        
        # Base de données
        self.db_path = Path("./storage/database/alerts.db")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_database()
        
        # Threads
        self.processing_thread = None
        self.cleanup_thread = None
        self.running = False
        
        # Métriques
        self.metrics = {
            "alerts_received": 0,
            "alerts_processed": 0,
            "alerts_sent": 0,
            "alerts_acknowledged": 0,
            "alerts_resolved": 0,
            "errors": 0,
            "last_alert_time": None
        }
        
        # Charge les règles par défaut
        self._load_default_rules()
        
        self.logger.info(f"Gestionnaire d'alertes initialisé")
        self.logger.info(f"  - Email: {'activé' if config.email_enabled else 'désactivé'}")
        self.logger.info(f"  - Webhook: {'activé' if config.webhook_enabled else 'désactivé'}")
        self.logger.info(f"  - Logging: {'activé' if config.log_enabled else 'désactivé'}")
    
    def _init_database(self):
        """Initialise la base de données SQLite"""
        try:
            # Configure connection with timeout to handle concurrent access
            conn = sqlite3.connect(self.db_path, timeout=20.0)
            cursor = conn.cursor()
            
            # Table des alertes
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS alerts (
                    id TEXT PRIMARY KEY,
                    camera_id TEXT,
                    type TEXT,
                    level TEXT,
                    message TEXT,
                    timestamp REAL,
                    data TEXT,
                    status TEXT,
                    acknowledged_by TEXT,
                    acknowledged_at REAL,
                    resolved_at REAL,
                    coordinates TEXT,
                    zone_id TEXT,
                    confidence REAL,
                    duration REAL,
                    snapshot_path TEXT,
                    video_clip_path TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Table d'historique des actions
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS alert_actions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    alert_id TEXT,
                    action TEXT,
                    channel TEXT,
                    status TEXT,
                    details TEXT,
                    timestamp REAL,
                    FOREIGN KEY (alert_id) REFERENCES alerts (id)
                )
            ''')
            
            # Table des règles d'alerte
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS alert_rules (
                    name TEXT PRIMARY KEY,
                    alert_type TEXT,
                    conditions TEXT,
                    actions TEXT,
                    cooldown INTEGER,
                    priority INTEGER,
                    enabled INTEGER,
                    created_at REAL
                )
            ''')
            
            # Index pour améliorer les performances
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_alerts_timestamp ON alerts(timestamp)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_alerts_status ON alerts(status)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_alerts_camera ON alerts(camera_id)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_alerts_type ON alerts(type)')
            
            conn.commit()
            conn.close()
            
            self.logger.info(f"Base de données initialisée: {self.db_path}")
            
        except Exception as e:
            self.logger.error(f"Erreur initialisation base de données: {e}")
            # Fermer la connexion en cas d'erreur
            try:
                if 'conn' in locals():
                    conn.close()
            except:
                pass
            raise
    
    def _load_default_rules(self):
        """Charge les règles d'alerte par défaut"""
        default_rules = [
            AlertRule(
                name="person_no_vest_critical",
                alert_type=AlertType.NO_VEST,
                conditions={"confidence": {"operator": "gte", "value": 0.8}},
                actions=[
                    {"channel": "email", "template": "critical"},
                    {"channel": "webhook", "template": "critical"},
                    {"channel": "log", "level": "error"}
                ],
                cooldown=60,  # 1 minute entre alertes
                priority=10
            ),
            AlertRule(
                name="person_no_vest_high",
                alert_type=AlertType.NO_VEST,
                conditions={"confidence": {"operator": "gte", "value": 0.5}},
                actions=[
                    {"channel": "email", "template": "high"},
                    {"channel": "webhook", "template": "high"},
                    {"channel": "log", "level": "warning"}
                ],
                cooldown=300,  # 5 minutes
                priority=8
            ),
            AlertRule(
                name="parking_full",
                alert_type=AlertType.PARKING_FULL,
                conditions={"occupancy": {"operator": "gte", "value": 0.9}},
                actions=[
                    {"channel": "email", "template": "parking_full"},
                    {"channel": "log", "level": "warning"}
                ],
                cooldown=1800,  # 30 minutes
                priority=7
            ),
            AlertRule(
                name="system_health",
                alert_type=AlertType.SYSTEM,
                conditions={"component": "health"},
                actions=[
                    {"channel": "email", "template": "system"},
                    {"channel": "log", "level": "error"}
                ],
                cooldown=600,  # 10 minutes
                priority=6
            ),
            AlertRule(
                name="camera_offline",
                alert_type=AlertType.CAMERA,
                conditions={"status": "offline"},
                actions=[
                    {"channel": "email", "template": "camera"},
                    {"channel": "log", "level": "warning"}
                ],
                cooldown=3600,  # 1 heure
                priority=5
            )
        ]
        
        self.rules.extend(default_rules)
        self.logger.info(f"{len(default_rules)} règles chargées par défaut")
    
    def _load_rules_from_db(self):
        """Charge les règles depuis la base de données"""
        try:
            # Configure connection with timeout to handle concurrent access
            conn = sqlite3.connect(self.db_path, timeout=20.0)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute('SELECT * FROM alert_rules WHERE enabled = 1')
            rows = cursor.fetchall()
            
            loaded_rules = []
            for row in rows:
                try:
                    rule = AlertRule(
                        name=row['name'],
                        alert_type=AlertType(row['alert_type']) if row['alert_type'] else None,
                        conditions=json.loads(row['conditions']),
                        actions=json.loads(row['actions']),
                        cooldown=row['cooldown'],
                        priority=row['priority'],
                        enabled=bool(row['enabled']),
                        created_at=row['created_at']
                    )
                    loaded_rules.append(rule)
                except Exception as e:
                    self.logger.warning(f"Erreur chargement règle {row['name']}: {e}")
            
            conn.close()
            
            self.logger.info(f"{len(loaded_rules)} règles chargées depuis la DB")
            return loaded_rules
            
        except Exception as e:
            self.logger.error(f"Erreur chargement règles depuis DB: {e}")
            # Fermer la connexion en cas d'erreur
            try:
                if 'conn' in locals():
                    conn.close()
            except:
                pass
            return []
    
    def start(self):
        """Démarre le gestionnaire d'alertes"""
        if self.running:
            self.logger.warning("Gestionnaire d'alertes déjà démarré")
            return
        
        self.running = True
        
        # Charger les règles depuis la base de données
        db_rules = self._load_rules_from_db()
        self.rules.extend(db_rules)
        
        # Thread de traitement des alertes
        self.processing_thread = threading.Thread(
            target=self._process_alerts_loop,
            name="AlertProcessor"
        )
        self.processing_thread.start()
        
        # Thread de nettoyage
        self.cleanup_thread = threading.Thread(
            target=self._cleanup_loop,
            name="AlertCleanup"
        )
        self.cleanup_thread.start()
        
        self.logger.info("Gestionnaire d'alertes démarré")
    
    def stop(self):
        """Arrête le gestionnaire d'alertes"""
        self.running = False
        
        if self.processing_thread:
            self.processing_thread.join(timeout=5)
        
        if self.cleanup_thread:
            self.cleanup_thread.join(timeout=5)
        
        # Sauvegarder l'historique
        self._save_history()
        
        self.logger.info("Gestionnaire d'alertes arrêté")
    
    def send_alert(self, alert_data: Dict[str, Any]) -> Optional[Alert]:
        """
        Envoie une alerte
        
        Args:
            alert_data: Données de l'alerte
            
        Returns:
            Objet Alert créé ou None
        """
        try:
            # Valider les données minimales
            if 'camera_id' not in alert_data:
                alert_data['camera_id'] = 'unknown'
            
            if 'type' not in alert_data:
                self.logger.error("Type d'alerte manquant")
                return None
            
            # Créer l'ID unique
            alert_id = self._generate_alert_id(alert_data)
            
            # Vérifier les doublons récents
            if self._is_duplicate(alert_id, alert_data):
                self.logger.debug(f"Alerte dupliquée ignorée: {alert_id}")
                return None
            
            # Créer l'objet Alert
            alert = self._create_alert_object(alert_id, alert_data)
            
            # Vérifier les filtres de niveau
            if self.config.min_level:
                min_level_value = AlertLevel(self.config.min_level).value
                alert_level_value = alert.level.value
                
                # Comparer les niveaux (ordre: info < low < medium < high < critical)
                levels_order = {level.value: i for i, level in enumerate(AlertLevel)}
                if levels_order.get(alert_level_value, 0) < levels_order.get(min_level_value, 0):
                    self.logger.debug(f"Alerte filtrée par niveau: {alert.level.value}")
                    return None
            
            # Vérifier les types filtrés
            if (self.config.alert_types and 
                alert.type not in self.config.alert_types):
                self.logger.debug(f"Alerte filtrée par type: {alert.type.value}")
                return None
            
            # Mettre en file d'attente
            try:
                self.alert_queue.put(alert, block=False)
                self.metrics["alerts_received"] += 1
                self.metrics["last_alert_time"] = time.time()
                
                # Stocker temporairement
                self.active_alerts[alert.id] = alert
                
                self.logger.info(f"Alerte reçue: {alert.id} - {alert.type.value} - {alert.level.value}")
                return alert
                
            except queue.Full:
                self.logger.error("File d'alertes pleine, alerte perdue")
                self.metrics["errors"] += 1
                return None
                
        except Exception as e:
            self.logger.error(f"Erreur création alerte: {e}")
            self.metrics["errors"] += 1
            return None
    
    def _generate_alert_id(self, alert_data: Dict[str, Any]) -> str:
        """Génère un ID unique pour l'alerte"""
        # Basé sur le contenu pour détecter les doublons
        content = f"{alert_data.get('camera_id', '')}" \
                  f"{alert_data.get('type', '')}" \
                  f"{alert_data.get('timestamp', time.time())}" \
                  f"{json.dumps(alert_data.get('data', {}), sort_keys=True)}"
        
        # Hash pour ID court
        hash_obj = hashlib.md5(content.encode())
        short_hash = hash_obj.hexdigest()[:12]
        
        # Ajouter timestamp pour unicité
        timestamp = int(time.time() * 1000)
        return f"alert_{timestamp}_{short_hash}"
    
    def _is_duplicate(self, alert_id: str, alert_data: Dict[str, Any]) -> bool:
        """Vérifie si l'alerte est un doublon récent"""
        # Vérifier dans les alertes actives
        if alert_id in self.active_alerts:
            alert = self.active_alerts[alert_id]
            if alert.get_age() < 10:  # Moins de 10 secondes
                return True
        
        # Vérifier dans la base de données (dernières 60 secondes)
        cutoff = time.time() - 60
        try:
            # Configure connection with timeout to handle concurrent access
            conn = sqlite3.connect(self.db_path, timeout=20.0)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT COUNT(*) FROM alerts 
                WHERE id = ? AND timestamp > ?
            ''', (alert_id, cutoff))
            
            count = cursor.fetchone()[0]
            conn.close()
            
            return count > 0
            
        except Exception as e:
            self.logger.debug(f"Erreur vérification doublon: {e}")
            # Fermer la connexion en cas d'erreur
            try:
                if 'conn' in locals():
                    conn.close()
            except:
                pass
            return False
    
    def _create_alert_object(self, alert_id: str, alert_data: Dict[str, Any]) -> Alert:
        """Crée un objet Alert à partir des données"""
        # Valeurs par défaut
        alert_type = AlertType(alert_data.get('type', 'custom'))
        alert_level = AlertLevel(alert_data.get('level', 'medium'))
        message = alert_data.get('message', 'Alerte non spécifiée')
        camera_id = alert_data.get('camera_id', 'unknown')
        timestamp = alert_data.get('timestamp', time.time())
        
        # Données additionnelles
        data = alert_data.get('data', {})
        coordinates = alert_data.get('coordinates')
        zone_id = alert_data.get('zone_id')
        confidence = alert_data.get('confidence', 0.0)
        snapshot_path = alert_data.get('snapshot_path')
        video_clip_path = alert_data.get('video_clip_path')
        
        # Calculer la durée si fournie
        duration = alert_data.get('duration', 0.0)
        
        return Alert(
            id=alert_id,
            camera_id=camera_id,
            type=alert_type,
            level=alert_level,
            message=message,
            timestamp=timestamp,
            data=data,
            coordinates=coordinates,
            zone_id=zone_id,
            confidence=confidence,
            duration=duration,
            snapshot_path=snapshot_path,
            video_clip_path=video_clip_path
        )
    
    def _process_alerts_loop(self):
        """Boucle de traitement des alertes"""
        self.logger.info("Démarrage du traitement des alertes")
        
        while self.running:
            try:
                # Attendre une alerte (avec timeout pour vérifier running)
                try:
                    alert = self.alert_queue.get(timeout=1)
                except queue.Empty:
                    continue
                
                # Traiter l'alerte
                self._process_alert(alert)
                
                # Marquer comme terminée
                self.alert_queue.task_done()
                
                # Mettre à jour les métriques
                self.metrics["alerts_processed"] += 1
                
            except Exception as e:
                self.logger.error(f"Erreur traitement alerte: {e}")
                self.metrics["errors"] += 1
                time.sleep(1)
    
    def _process_alert(self, alert: Alert):
        """Traite une alerte individuelle"""
        try:
            # Sauvegarder dans la base de données
            self._save_alert_to_db(alert)
            
            # Appliquer les règles correspondantes
            matched_rules = self._apply_rules(alert)
            
            # Envoyer les notifications
            for rule in matched_rules:
                for action in rule.actions:
                    self._execute_action(alert, action)
            
            # Ajouter à l'historique (limité)
            self.alert_history.append(alert)
            if len(self.alert_history) > 1000:
                self.alert_history = self.alert_history[-1000:]
            
            self.logger.info(f"Alerte traitée: {alert.id} - {len(matched_rules)} règles appliquées")
            
        except Exception as e:
            self.logger.error(f"Erreur traitement alerte {alert.id}: {e}")
    
    def _save_alert_to_db(self, alert: Alert):
        """Sauvegarde une alerte dans la base de données avec gestion des erreurs"""
        # Retry logic for database operations
        max_retries = 3
        for attempt in range(max_retries):
            try:
                # Configure connection with timeout to handle concurrent access
                conn = sqlite3.connect(self.db_path, timeout=20.0)
                cursor = conn.cursor()
                
                cursor.execute('''
                    INSERT OR REPLACE INTO alerts 
                    (id, camera_id, type, level, message, timestamp, data, status, 
                     acknowledged_by, acknowledged_at, resolved_at, coordinates, 
                     zone_id, confidence, duration, snapshot_path, video_clip_path)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    alert.id,
                    alert.camera_id,
                    alert.type.value,
                    alert.level.value,
                    alert.message,
                    alert.timestamp,
                    json.dumps(alert.data),
                    alert.status.value,
                    alert.acknowledged_by,
                    alert.acknowledged_at,
                    alert.resolved_at,
                    json.dumps(alert.coordinates) if alert.coordinates else None,
                    alert.zone_id,
                    alert.confidence,
                    alert.duration,
                    alert.snapshot_path,
                    alert.video_clip_path
                ))
                
                conn.commit()
                conn.close()
                return  # Success, exit the retry loop
                
            except OperationalError as e:
                if "database is locked" in str(e) and attempt < max_retries - 1:
                    self.logger.warning(f"Database locked, retrying in 1 second (attempt {attempt + 1}/{max_retries}): {e}")
                    time.sleep(1)
                else:
                    self.logger.error(f"Erreur sauvegarde alerte {alert.id} dans DB après {attempt + 1} tentatives: {e}")
                    if 'conn' in locals():
                        try:
                            conn.close()
                        except:
                            pass
                    raise
            except Exception as e:
                self.logger.error(f"Erreur sauvegarde alerte {alert.id} dans DB: {e}")
                if 'conn' in locals():
                    try:
                        conn.close()
                    except:
                        pass
                raise
    
    def _apply_rules(self, alert: Alert) -> List[AlertRule]:
        """Applique les règles correspondant à l'alerte"""
        matched_rules = []
        
        for rule in self.rules:
            if not rule.enabled:
                continue
            
            # Vérifier le cooldown
            cooldown_key = f"{rule.name}_{alert.camera_id}"
            last_trigger = self.cooldowns.get(cooldown_key, 0)
            
            if time.time() - last_trigger < rule.cooldown:
                continue
            
            # Vérifier si la règle correspond
            if rule.matches(alert):
                matched_rules.append(rule)
                self.cooldowns[cooldown_key] = time.time()
        
        # Trier par priorité (descendante)
        matched_rules.sort(key=lambda r: r.priority, reverse=True)
        
        return matched_rules
    
    def _execute_action(self, alert: Alert, action: Dict[str, Any]):
        """Exécute une action de notification"""
        channel = action.get('channel')
        
        try:
            if channel == 'email' and self.config.email_enabled:
                self._send_email_notification(alert, action)
                self._log_action(alert.id, 'email', 'sent')
                
            elif channel == 'webhook' and self.config.webhook_enabled:
                self._send_webhook_notification(alert, action)
                self._log_action(alert.id, 'webhook', 'sent')
                
            elif channel == 'log' and self.config.log_enabled:
                self._log_notification(alert, action)
                self._log_action(alert.id, 'log', 'logged')
                
            elif channel == 'api':
                # Pour intégration interne
                self._trigger_api_callback(alert, action)
                self._log_action(alert.id, 'api', 'triggered')
            
            self.metrics["alerts_sent"] += 1
            
        except Exception as e:
            self.logger.error(f"Erreur exécution action {channel}: {e}")
            self._log_action(alert.id, channel, 'failed', str(e))
    
    def _send_email_notification(self, alert: Alert, action: Dict[str, Any]):
        """Envoie une notification par email"""
        if not self.config.sender_email or not self.config.recipients:
            self.logger.warning("Configuration email incomplète")
            return
        
        try:
            # Créer le message
            msg = MIMEMultipart()
            msg['From'] = self.config.sender_email
            msg['To'] = ', '.join(self.config.recipients)
            msg['Subject'] = self._generate_email_subject(alert)
            
            # Corps du message
            body = self._generate_email_body(alert, action.get('template'))
            msg.attach(MIMEText(body, 'html' if '<html>' in body else 'plain'))
            
            # Joindre une image si disponible
            if alert.snapshot_path and Path(alert.snapshot_path).exists():
                with open(alert.snapshot_path, 'rb') as f:
                    img = MIMEImage(f.read())
                    img.add_header('Content-ID', '<snapshot>')
                    msg.attach(img)
            
            # Connexion au serveur SMTP
            with smtplib.SMTP(self.config.smtp_server, self.config.smtp_port) as server:
                if self.config.smtp_port == 587:
                    server.starttls()
                
                if self.config.smtp_username and self.config.smtp_password:
                    server.login(self.config.smtp_username, self.config.smtp_password)
                
                server.send_message(msg)
            
            self.logger.info(f"Email envoyé pour alerte {alert.id}")
            
        except Exception as e:
            self.logger.error(f"Erreur envoi email: {e}")
            raise
    
    def _generate_email_subject(self, alert: Alert) -> str:
        """Génère le sujet de l'email"""
        prefix = "🚨 " if alert.level == AlertLevel.CRITICAL else "⚠️ "
        
        subjects = {
            AlertType.NO_VEST: f"{prefix}Alerte: Personne sans gilet détectée",
            AlertType.PERSON: f"{prefix}Alerte: Personne détectée",
            AlertType.VEHICLE: f"{prefix}Alerte: Véhicule détecté",
            AlertType.PARKING_FULL: f"{prefix}Alerte: Parking plein",
            AlertType.ZONE_INTRUSION: f"{prefix}Alerte: Intrusion dans une zone",
            AlertType.SYSTEM: f"{prefix}Alerte système",
            AlertType.CAMERA: f"{prefix}Alerte caméra",
        }
        
        return subjects.get(alert.type, f"{prefix}Alerte: {alert.type.value}")
    
    def _generate_email_body(self, alert: Alert, template: str = None) -> str:
        """Génère le corps de l'email"""
        # Template par défaut
        if template == "critical":
            return self._generate_critical_email_template(alert)
        elif template == "high":
            return self._generate_high_email_template(alert)
        else:
            return self._generate_default_email_template(alert)
    
    def _generate_critical_email_template(self, alert: Alert) -> str:
        """Template pour alertes critiques"""
        time_str = format_datetime(alert.timestamp)
        
        return f"""
        <html>
        <body style="font-family: Arial, sans-serif; padding: 20px;">
            <div style="background-color: #ff4444; color: white; padding: 15px; border-radius: 5px;">
                <h2>🚨 ALERTE CRITIQUE</h2>
            </div>
            
            <div style="margin-top: 20px; padding: 15px; border: 2px solid #ff4444; border-radius: 5px;">
                <h3>{alert.message}</h3>
                
                <table style="width: 100%; border-collapse: collapse; margin-top: 15px;">
                    <tr>
                        <td style="padding: 8px; border-bottom: 1px solid #ddd;"><strong>Type:</strong></td>
                        <td style="padding: 8px; border-bottom: 1px solid #ddd;">{alert.type.value}</td>
                    </tr>
                    <tr>
                        <td style="padding: 8px; border-bottom: 1px solid #ddd;"><strong>Niveau:</strong></td>
                        <td style="padding: 8px; border-bottom: 1px solid #ddd;">{alert.level.value}</td>
                    </tr>
                    <tr>
                        <td style="padding: 8px; border-bottom: 1px solid #ddd;"><strong>Caméra:</strong></td>
                        <td style="padding: 8px; border-bottom: 1px solid #ddd;">{alert.camera_id}</td>
                    </tr>
                    <tr>
                        <td style="padding: 8px; border-bottom: 1px solid #ddd;"><strong>Date/Heure:</strong></td>
                        <td style="padding: 8px; border-bottom: 1px solid #ddd;">{time_str}</td>
                    </tr>
                    <tr>
                        <td style="padding: 8px; border-bottom: 1px solid #ddd;"><strong>Confidence:</strong></td>
                        <td style="padding: 8px; border-bottom: 1px solid #ddd;">{alert.confidence:.1%}</td>
                    </tr>
                </table>
                
                <div style="margin-top: 20px;">
                    <p><strong>Action requise:</strong> Intervention immédiate nécessaire</p>
                </div>
            </div>
            
            <div style="margin-top: 20px; font-size: 12px; color: #666;">
                <p>Cette alerte a été générée automatiquement par le système de supervision vidéo.</p>
                <p>ID: {alert.id}</p>
            </div>
        </body>
        </html>
        """
    
    def _generate_default_email_template(self, alert: Alert) -> str:
        """Template par défaut pour les emails"""
        time_str = format_datetime(alert.timestamp)
        
        return f"""
        Alerte système de supervision vidéo
        
        Type: {alert.type.value}
        Niveau: {alert.level.value}
        Message: {alert.message}
        
        Détails:
        - Caméra: {alert.camera_id}
        - Date/Heure: {time_str}
        - Confidence: {alert.confidence:.1%}
        - Zone: {alert.zone_id or 'Non spécifiée'}
        
        ID de l'alerte: {alert.id}
        
        ---
        Généré automatiquement par le système de supervision vidéo
        """
    
    def _send_webhook_notification(self, alert: Alert, action: Dict[str, Any]):
        """Envoie une notification par webhook"""
        if not self.config.webhook_url:
            self.logger.warning("URL webhook non configurée")
            return
        
        try:
            # Préparer les données
            webhook_data = {
                "alert": alert.to_dict(),
                "timestamp": time.time(),
                "system": {
                    "name": "VideoSupervisionSystem",
                    "version": "2.0.0"
                },
                "action": action
            }
            
            # Envoyer la requête
            response = requests.post(
                self.config.webhook_url,
                json=webhook_data,
                headers=self.config.webhook_headers,
                timeout=self.config.webhook_timeout
            )
            
            response.raise_for_status()
            
            self.logger.info(f"Webhook envoyé pour alerte {alert.id}")
            
        except requests.RequestException as e:
            self.logger.error(f"Erreur envoi webhook: {e}")
            raise
    
    def _log_notification(self, alert: Alert, action: Dict[str, Any]):
        """Log une notification"""
        log_level = action.get('level', 'info').upper()
        
        log_message = (
            f"ALERTE - ID: {alert.id}, "
            f"Type: {alert.type.value}, "
            f"Niveau: {alert.level.value}, "
            f"Caméra: {alert.camera_id}, "
            f"Message: {alert.message}"
        )
        
        # Utiliser le niveau de log approprié
        log_method = getattr(self.logger, log_level.lower(), self.logger.info)
        log_method(log_message)
        
        # Écrire dans le fichier de log dédié
        if self.config.log_file:
            log_dir = Path(self.config.log_file).parent
            log_dir.mkdir(parents=True, exist_ok=True)
            
            with open(self.config.log_file, 'a', encoding='utf-8') as f:
                timestamp = format_datetime(time.time())
                f.write(f"{timestamp} - {log_level} - {log_message}\n")
    
    def _trigger_api_callback(self, alert: Alert, action: Dict[str, Any]):
        """Déclenche un callback API interne"""
        # Implémentation dépendante du système
        # Peut être surchargée par les classes enfants
        pass
    
    def _log_action(self, alert_id: str, channel: str, status: str, details: str = ""):
        """Enregistre une action dans la base de données"""
        # Retry logic for database operations
        max_retries = 3
        for attempt in range(max_retries):
            try:
                # Configure connection with timeout to handle concurrent access
                conn = sqlite3.connect(self.db_path, timeout=20.0)
                cursor = conn.cursor()
                
                cursor.execute('''
                    INSERT INTO alert_actions 
                    (alert_id, action, channel, status, details, timestamp)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (alert_id, 'notification', channel, status, details, time.time()))
                
                conn.commit()
                conn.close()
                return  # Success, exit the retry loop
                
            except OperationalError as e:
                if "database is locked" in str(e) and attempt < max_retries - 1:
                    self.logger.warning(f"Database locked, retrying in 1 second (attempt {attempt + 1}/{max_retries}): {e}")
                    time.sleep(1)
                else:
                    self.logger.error(f"Erreur log action après {attempt + 1} tentatives: {e}")
                    if 'conn' in locals():
                        try:
                            conn.close()
                        except:
                            pass
                    raise
            except Exception as e:
                self.logger.error(f"Erreur log action: {e}")
                if 'conn' in locals():
                    try:
                        conn.close()
                    except:
                        pass
                raise
    
    def _cleanup_loop(self):
        """Boucle de nettoyage des alertes expirées"""
        self.logger.info("Démarrage du nettoyage des alertes")
        
        cleanup_interval = 300  # 5 minutes
        
        while self.running:
            try:
                time.sleep(cleanup_interval)
                self._cleanup_expired_alerts()
                self._cleanup_old_cooldowns()
                self._cleanup_database()
                
            except Exception as e:
                self.logger.error(f"Erreur nettoyage: {e}")
    
    def _cleanup_expired_alerts(self):
        """Nettoie les alertes expirées"""
        expired_ids = []
        current_time = time.time()
        
        for alert_id, alert in list(self.active_alerts.items()):
            if alert.is_expired(ttl=7200):  # 2 heures
                expired_ids.append(alert_id)
                
                # Marquer comme expirée dans la base de données
                self._update_alert_status(alert_id, AlertStatus.EXPIRED)
        
        # Supprimer de la mémoire
        for alert_id in expired_ids:
            del self.active_alerts[alert_id]
        
        if expired_ids:
            self.logger.info(f"{len(expired_ids)} alertes expirées nettoyées")
    
    def _cleanup_old_cooldowns(self):
        """Nettoie les cooldowns expirés"""
        current_time = time.time()
        expired_keys = []
        
        for key, last_trigger in list(self.cooldowns.items()):
            # Supprimer les cooldowns de plus de 24 heures
            if current_time - last_trigger > 86400:
                expired_keys.append(key)
        
        for key in expired_keys:
            del self.cooldowns[key]
    
    def _cleanup_database(self):
        """Nettoie la base de données (anciennes alertes)"""
        # Retry logic for database operations
        max_retries = 3
        for attempt in range(max_retries):
            try:
                # Configure connection with timeout to handle concurrent access
                conn = sqlite3.connect(self.db_path, timeout=20.0)
                cursor = conn.cursor()
                
                # Supprimer les alertes de plus de 30 jours
                cutoff = time.time() - (30 * 24 * 3600)
                
                cursor.execute('DELETE FROM alerts WHERE timestamp < ?', (cutoff,))
                deleted_count = cursor.rowcount
                
                cursor.execute('DELETE FROM alert_actions WHERE timestamp < ?', (cutoff,))
                
                # Important: Commit before VACUUM to end any pending transaction
                conn.commit()
                conn.close()
                
                # VACUUM doit être exécuté dans une connexion séparée et hors transaction
                if deleted_count > 0:
                    # Configure connection with timeout to handle concurrent access
                    # Use isolation_level=None to ensure autocommit mode for VACUUM
                    vacuum_conn = sqlite3.connect(self.db_path, timeout=20.0, isolation_level=None)
                    vacuum_conn.execute('VACUUM')
                    vacuum_conn.close()
                    
                    self.logger.info(f"{deleted_count} anciennes alertes supprimées de la DB")
                
                return  # Success, exit the retry loop
                
            except OperationalError as e:
                if "database is locked" in str(e) and attempt < max_retries - 1:
                    self.logger.warning(f"Database locked, retrying in 1 second (attempt {attempt + 1}/{max_retries}): {e}")
                    time.sleep(1)
                else:
                    self.logger.error(f"Erreur nettoyage DB après {attempt + 1} tentatives: {e}")
                    # Fermer les connexions en cas d'erreur
                    try:
                        if 'conn' in locals():
                            conn.close()
                    except:
                        pass
                    try:
                        if 'vacuum_conn' in locals():
                            vacuum_conn.close()
                    except:
                        pass
                    raise
            except Exception as e:
                self.logger.error(f"Erreur nettoyage DB: {e}")
                # Fermer les connexions en cas d'erreur
                try:
                    if 'conn' in locals():
                        conn.close()
                except:
                    pass
                try:
                    if 'vacuum_conn' in locals():
                        vacuum_conn.close()
                except:
                    pass
                raise
    
    def _update_alert_status(self, alert_id: str, status: AlertStatus):
        """Met à jour le statut d'une alerte dans la base de données"""
        # Retry logic for database operations
        max_retries = 3
        for attempt in range(max_retries):
            try:
                # Configure connection with timeout to handle concurrent access
                conn = sqlite3.connect(self.db_path, timeout=20.0)
                cursor = conn.cursor()
                
                cursor.execute('''
                    UPDATE alerts 
                    SET status = ?, resolved_at = ?
                    WHERE id = ?
                ''', (status.value, time.time() if status == AlertStatus.RESOLVED else None, alert_id))

                conn.commit()
                conn.close()
                return  # Success, exit the retry loop
                
            except OperationalError as e:
                if "database is locked" in str(e) and attempt < max_retries - 1:
                    self.logger.warning(f"Database locked, retrying in 1 second (attempt {attempt + 1}/{max_retries}): {e}")
                    time.sleep(1)
                else:
                    self.logger.error(f"Erreur mise à jour statut alerte {alert_id} après {attempt + 1} tentatives: {e}")
                    if 'conn' in locals():
                        try:
                            conn.close()
                        except:
                            pass
                    raise
            except Exception as e:
                self.logger.error(f"Erreur mise à jour statut alerte {alert_id}: {e}")
                if 'conn' in locals():
                    try:
                        conn.close()
                    except:
                        pass
                raise
    
    def _save_history(self):
        """Sauvegarde l'historique des alertes"""
        try:
            history_file = Path("./storage/history/alerts_history.json")
            history_file.parent.mkdir(parents=True, exist_ok=True)
            
            history_data = {
                "export_time": time.time(),
                "count": len(self.alert_history),
                "alerts": [alert.to_dict() for alert in self.alert_history[-100:]]  # Dernières 100
            }
            
            # Convert to JSON string before writing
            import json
            safe_write(history_file, json.dumps(history_data, indent=2, ensure_ascii=False))
            
        except Exception as e:
            self.logger.error(f"Erreur sauvegarde historique: {e}")
    
    # -------------------------------------------------------------------
    # API publique
    # -------------------------------------------------------------------
    
    def get_alert(self, alert_id: str) -> Optional[Alert]:
        """Récupère une alerte par son ID"""
        # Chercher dans les alertes actives
        if alert_id in self.active_alerts:
            return self.active_alerts[alert_id]
        
        # Chercher dans la base de données
        try:
            # Configure connection with timeout to handle concurrent access
            conn = sqlite3.connect(self.db_path, timeout=20.0)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute('SELECT * FROM alerts WHERE id = ?', (alert_id,))
            row = cursor.fetchone()
            
            conn.close()
            
            if row:
                return self._row_to_alert(dict(row))
            
        except Exception as e:
            self.logger.error(f"Erreur récupération alerte {alert_id}: {e}")
            # Fermer la connexion en cas d'erreur
            try:
                if 'conn' in locals():
                    conn.close()
            except:
                pass
        
        return None
    
    def get_active_alerts(self, 
                         camera_id: Optional[str] = None,
                         alert_type: Optional[AlertType] = None,
                         min_level: Optional[AlertLevel] = None) -> List[Alert]:
        """Récupère les alertes actives avec filtres"""
        alerts = list(self.active_alerts.values())
        
        # Filtrer
        if camera_id:
            alerts = [a for a in alerts if a.camera_id == camera_id]
        
        if alert_type:
            alerts = [a for a in alerts if a.type == alert_type]
        
        if min_level:
            levels_order = {level.value: i for i, level in enumerate(AlertLevel)}
            min_level_value = levels_order.get(min_level.value, 0)
            alerts = [
                a for a in alerts 
                if levels_order.get(a.level.value, 0) >= min_level_value
            ]
        
        # Trier par timestamp (plus récent d'abord)
        alerts.sort(key=lambda a: a.timestamp, reverse=True)
        
        return alerts
    
    def get_alert_history(self, 
                         limit: int = 100,
                         offset: int = 0,
                         **filters) -> List[Alert]:
        """Récupère l'historique des alertes avec filtres"""
        try:
            # Configure connection with timeout to handle concurrent access
            conn = sqlite3.connect(self.db_path, timeout=20.0)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            # Construire la requête
            query = 'SELECT * FROM alerts WHERE 1=1'
            params = []
            
            if 'camera_id' in filters:
                query += ' AND camera_id = ?'
                params.append(filters['camera_id'])
            
            if 'alert_type' in filters:
                query += ' AND type = ?'
                params.append(filters['alert_type'].value)
            
            if 'min_level' in filters:
                levels_order = {level.value: i for i, level in enumerate(AlertLevel)}
                min_level_value = levels_order.get(filters['min_level'].value, 0)
                query += ' AND level IN (' + ','.join(['?' for _ in range(len([l for l in AlertLevel if levels_order.get(l.value, 0) >= min_level_value]))]) + ')'
                for level in AlertLevel:
                    if levels_order.get(level.value, 0) >= min_level_value:
                        params.append(level.value)
            
            # Tri par timestamp décroissant
            query += ' ORDER BY timestamp DESC'
            
            # Limit et offset
            query += ' LIMIT ? OFFSET ?'
            params.extend([limit, offset])
            
            cursor.execute(query, params)
            rows = cursor.fetchall()
            
            conn.close()
            
            return [self._row_to_alert(dict(row)) for row in rows]
            
        except Exception as e:
            self.logger.error(f"Erreur récupération historique: {e}")
            # Fermer la connexion en cas d'erreur
            try:
                if 'conn' in locals():
                    conn.close()
            except:
                pass
            return []
    
    def _row_to_alert(self, row: Dict) -> Alert:
        """Convertit une ligne de base de données en objet Alert"""
        # Convertir les données JSON
        data = json.loads(row['data']) if row['data'] else {}
        coordinates = json.loads(row['coordinates']) if row['coordinates'] else None
        
        return Alert(
            id=row['id'],
            camera_id=row['camera_id'],
            type=AlertType(row['type']),
            level=AlertLevel(row['level']),
            message=row['message'],
            timestamp=row['timestamp'],
            data=data,
            status=AlertStatus(row['status']),
            acknowledged_by=row['acknowledged_by'],
            acknowledged_at=row['acknowledged_at'],
            resolved_at=row['resolved_at'],
            coordinates=coordinates,
            zone_id=row['zone_id'],
            confidence=row['confidence'],
            duration=row['duration'],
            snapshot_path=row['snapshot_path'],
            video_clip_path=row['video_clip_path']
        )
    
    def acknowledge_alert(self, alert_id: str, user: str = "operator") -> bool:
        """Acquitte une alerte"""
        alert = self.get_alert(alert_id)
        if not alert:
            return False
        
        alert.acknowledge(user)
        
        # Mettre à jour dans la base de données
        self._update_alert_status(alert_id, AlertStatus.ACKNOWLEDGED)
        
        # Mettre à jour dans la mémoire
        if alert_id in self.active_alerts:
            self.active_alerts[alert_id].acknowledge(user)
        
        self.metrics["alerts_acknowledged"] += 1
        self.logger.info(f"Alerte {alert_id} acquittée par {user}")
        
        return True
    
    def resolve_alert(self, alert_id: str) -> bool:
        """Marque une alerte comme résolue"""
        alert = self.get_alert(alert_id)
        if not alert:
            return False
        
        alert.resolve()
        
        # Mettre à jour dans la base de données
        self._update_alert_status(alert_id, AlertStatus.RESOLVED)
        
        # Mettre à jour dans la mémoire
        if alert_id in self.active_alerts:
            self.active_alerts[alert_id].resolve()
        
        self.metrics["alerts_resolved"] += 1
        self.logger.info(f"Alerte {alert_id} marquée comme résolue")
        
        return True
    
    def add_rule(self, rule: AlertRule) -> bool:
        """Ajoute une nouvelle règle d'alerte"""
        try:
            self.rules.append(rule)
            
            # Sauvegarder dans la base de données
            self._save_rule(rule)
            
            self.logger.info(f"Règle ajoutée: {rule.name}")
            return True
            
        except Exception as e:
            self.logger.error(f"Erreur ajout règle {rule.name}: {e}")
            return False
    
    def _save_rule(self, rule: AlertRule):
        """Sauvegarde une règle dans la base de données"""
        # Retry logic for database operations
        max_retries = 3
        for attempt in range(max_retries):
            try:
                # Configure connection with timeout to handle concurrent access
                conn = sqlite3.connect(self.db_path, timeout=20.0)
                cursor = conn.cursor()
                
                cursor.execute('''
                    INSERT OR REPLACE INTO alert_rules 
                    (name, alert_type, conditions, actions, cooldown, priority, enabled, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    rule.name,
                    rule.alert_type.value if rule.alert_type else None,
                    json.dumps(rule.conditions),
                    json.dumps(rule.actions),
                    rule.cooldown,
                    rule.priority,
                    rule.enabled,
                    rule.created_at
                ))
                
                conn.commit()
                conn.close()
                return  # Success, exit the retry loop
                
            except OperationalError as e:
                if "database is locked" in str(e) and attempt < max_retries - 1:
                    self.logger.warning(f"Database locked, retrying in 1 second (attempt {attempt + 1}/{max_retries}): {e}")
                    time.sleep(1)
                else:
                    self.logger.error(f"Erreur sauvegarde règle {rule.name} après {attempt + 1} tentatives: {e}")
                    if 'conn' in locals():
                        try:
                            conn.close()
                        except:
                            pass
                    raise
            except Exception as e:
                self.logger.error(f"Erreur sauvegarde règle {rule.name}: {e}")
                if 'conn' in locals():
                    try:
                        conn.close()
                    except:
                        pass
                raise
    
    def get_metrics(self) -> Dict[str, Any]:
        """Retourne les métriques actuelles"""
        return {
            **self.metrics,
            "active_alerts": len(self.active_alerts),
            "queue_size": self.alert_queue.qsize(),
            "rules_count": len(self.rules),
            "cooldowns_count": len(self.cooldowns)
        }
    
    def get_statistics(self, hours: int = 24) -> Dict[str, Any]:
        """Retourne les statistiques sur une période"""
        try:
            # Configure connection with timeout to handle concurrent access
            conn = sqlite3.connect(self.db_path, timeout=20.0)
            cursor = conn.cursor()
            
            cutoff = time.time() - (hours * 3600)
            
            # Nombre total d'alertes
            cursor.execute('SELECT COUNT(*) FROM alerts WHERE timestamp >= ?', (cutoff,))
            total_alerts = cursor.fetchone()[0]
            
            # Par type
            cursor.execute('''
                SELECT type, COUNT(*) as count 
                FROM alerts 
                WHERE timestamp >= ? 
                GROUP BY type 
                ORDER BY count DESC
            ''', (cutoff,))
            by_type = {row[0]: row[1] for row in cursor.fetchall()}
            
            # Par niveau
            cursor.execute('''
                SELECT level, COUNT(*) as count 
                FROM alerts 
                WHERE timestamp >= ? 
                GROUP BY level 
                ORDER BY count DESC
            ''', (cutoff,))
            by_level = {row[0]: row[1] for row in cursor.fetchall()}
            
            conn.close()
            
            return {
                "period_hours": hours,
                "total_alerts": total_alerts,
                "by_type": by_type,
                "by_level": by_level
            }
            
        except Exception as e:
            self.logger.error(f"Erreur récupération statistiques: {e}")
            # Fermer la connexion en cas d'erreur
            try:
                if 'conn' in locals():
                    conn.close()
            except:
                pass
            return {
                "period_hours": hours,
                "total_alerts": 0,
                "by_type": {},
                "by_level": {}
            }
    
    def export_alerts(self, 
                     output_file: str,
                     format: str = "json",
                     start_time: Optional[float] = None,
                     end_time: Optional[float] = None) -> bool:
        """
        Exporte les alertes dans un fichier
        
        Args:
            output_file: Chemin du fichier de sortie
            format: Format d'export (json, csv)
            start_time: Timestamp de début (optionnel)
            end_time: Timestamp de fin (optionnel)
            
        Returns:
            True si succès
        """
        try:
            # Récupérer les alertes
            filters = {}
            if start_time:
                filters['start_time'] = start_time
            if end_time:
                filters['end_time'] = end_time
            
            alerts = self.get_alert_history(limit=10000, **filters)
            
            if format == "json":
                data = {
                    "export_time": time.time(),
                    "count": len(alerts),
                    "alerts": [alert.to_dict() for alert in alerts]
                }
                # Convert to JSON string before writing
                import json
                safe_write(output_file, json.dumps(data, indent=2, ensure_ascii=False))
                
            elif format == "csv":
                import csv as csv_module
                
                if not alerts:
                    return False
                
                # Préparer les données
                rows = []
                for alert in alerts:
                    row = {
                        "id": alert.id,
                        "timestamp": format_datetime(alert.timestamp),
                        "camera_id": alert.camera_id,
                        "type": alert.type.value,
                        "level": alert.level.value,
                        "message": alert.message,
                        "confidence": alert.confidence,
                        "status": alert.status.value,
                        "zone_id": alert.zone_id or ""
                    }
                    rows.append(row)
                
                # Écrire le CSV
                with open(output_file, 'w', newline='', encoding='utf-8') as f:
                    writer = csv_module.DictWriter(f, fieldnames=rows[0].keys())
                    writer.writeheader()
                    writer.writerows(rows)
            
            else:
                raise ValueError(f"Format non supporté: {format}")
            
            self.logger.info(f"{len(alerts)} alertes exportées vers {output_file}")
            return True
            
        except Exception as e:
            self.logger.error(f"Erreur export alertes: {e}")
            return False

# -------------------------------------------------------------------
# Fabrique simplifiée
# -------------------------------------------------------------------

def create_alert_manager(config_dict: Dict[str, Any]) -> AlertManager:
    """
    Crée un gestionnaire d'alertes à partir d'un dictionnaire de configuration
    
    Args:
        config_dict: Configuration au format dictionnaire
        
    Returns:
        Instance de AlertManager
    """
    # Convertir la configuration
    notification_config = NotificationConfig(**config_dict)
    
    return AlertManager(notification_config)

# -------------------------------------------------------------------
# Exemple d'utilisation
# -------------------------------------------------------------------

if __name__ == "__main__":
    # Configuration d'exemple
    config = NotificationConfig(
        email_enabled=False,
        webhook_enabled=False,
        log_enabled=True,
        min_level=AlertLevel.LOW
    )
    
    # Créer le gestionnaire
    manager = AlertManager(config)
    manager.start()
    
    print("🔔 Gestionnaire d'alertes de démonstration")
    print("=" * 60)
    
    # Envoyer quelques alertes de test
    test_alerts = [
        {
            "camera_id": "parking_cam_01",
            "type": "no_vest",
            "level": "critical",
            "message": "Personne sans gilet détectée",
            "data": {"confidence": 0.95, "person_count": 1},
            "confidence": 0.95
        },
        {
            "camera_id": "entrance_cam_01",
            "type": "person",
            "level": "medium",
            "message": "Personne détectée à l'entrée",
            "data": {"confidence": 0.75},
            "confidence": 0.75
        },
        {
            "camera_id": "parking_cam_02",
            "type": "parking_full",
            "level": "high",
            "message": "Parking plein à 95%",
            "data": {"occupancy": 0.95, "capacity": 100},
            "confidence": 1.0
        }
    ]
    
    for i, alert_data in enumerate(test_alerts):
        print(f"Envoi alerte {i+1}: {alert_data['type']}")
        alert = manager.send_alert(alert_data)
        
        if alert:
            print(f"  ✓ Alerte créée: {alert.id}")
        else:
            print("  ✗ Échec création alerte")
        
        time.sleep(1)
    
    # Attendre le traitement
    time.sleep(2)
    
    # Afficher les métriques
    print("\n📊 Métriques:")
    metrics = manager.get_metrics()
    for key, value in metrics.items():
        print(f"  {key}: {value}")
    
    # Afficher les alertes actives
    print("\n🚨 Alertes actives:")
    active_alerts = manager.get_active_alerts()
    for alert in active_alerts:
        print(f"  - {alert.id}: {alert.type.value} ({alert.level.value})")
    
    # Arrêter le gestionnaire
    manager.stop()
    
    print("\n✅ Démonstration terminée")
    print("\n✅ Démonstration terminée")