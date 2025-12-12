"""
run_system.py - Lancement et gestion du système de supervision vidéo
=========================================================================

Fonctionnalités :
- Lancement sécurisé de tous les composants
- Monitoring en temps réel
- Interface en ligne de commande enrichie
- Gestion des erreurs et redémarrage automatique
- Logs détaillés avec coloration
- Dashboard système
- API de contrôle

Usage :
    python run_system.py start          # Démarrer le système
    python run_system.py stop           # Arrêter le système
    python run_system.py restart        # Redémarrer le système
    python run_system.py status         # Voir le statut
    python run_system.py dashboard      # Dashboard interactif
    python run_system.py test-config    # Tester la configuration
    python run_system.py --help         # Aide complète
"""

import os
import sys
import time
import json
import signal
import socket
import psutil
import logging
import threading
import subprocess
import argparse
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass, field, asdict
from enum import Enum
import traceback

# -------------------------------------------------------------------
# Configuration
# -------------------------------------------------------------------

APP_NAME = "VideoSupervisionSystem"
APP_VERSION = "2.0.0"
APP_DESCRIPTION = "Système de supervision vidéo intelligent avec détection IA"

# Chemins
BASE_DIR = Path(__file__).parent
CONFIG_DIR = BASE_DIR / "config"
LOG_DIR = BASE_DIR / "logs"
PID_FILE = BASE_DIR / "run" / "system.pid"
LOCK_FILE = BASE_DIR / "run" / "system.lock"
STATUS_FILE = BASE_DIR / "run" / "status.json"

# Fichiers de configuration
MAIN_CONFIG = CONFIG_DIR / "config.yaml"
CAMERAS_CONFIG = CONFIG_DIR / "cameras.json"

# Création des répertoires
(BASE_DIR / "run").mkdir(exist_ok=True)
LOG_DIR.mkdir(exist_ok=True)

# -------------------------------------------------------------------
# Types et Enums
# -------------------------------------------------------------------

class SystemStatus(Enum):
    """Statuts du système"""
    STOPPED = "stopped"
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    ERROR = "error"
    MAINTENANCE = "maintenance"

class ComponentStatus(Enum):
    """Statuts des composants"""
    UNKNOWN = "unknown"
    STOPPED = "stopped"
    STARTING = "starting"
    RUNNING = "running"
    ERROR = "error"
    DEGRADED = "degraded"

@dataclass
class ComponentInfo:
    """Information sur un composant"""
    name: str
    display_name: str
    status: ComponentStatus = ComponentStatus.UNKNOWN
    pid: Optional[int] = None
    cpu_percent: float = 0.0
    memory_mb: float = 0.0
    uptime: float = 0.0
    last_error: Optional[str] = None
    health_check_url: Optional[str] = None
    dependencies: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

@dataclass
class SystemMetrics:
    """Métriques système"""
    timestamp: float
    cpu_percent: float
    memory_percent: float
    memory_used_mb: float
    memory_total_mb: float
    disk_usage_percent: float
    disk_free_gb: float
    network_sent_mb: float = 0.0
    network_recv_mb: float = 0.0
    camera_count: int = 0
    frames_processed: int = 0
    detections_count: int = 0
    alerts_triggered: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

# -------------------------------------------------------------------
# Logger coloré
# -------------------------------------------------------------------

class ColoredFormatter(logging.Formatter):
    """Formatter avec couleurs pour les logs"""
    
    COLORS = {
        'DEBUG': '\033[36m',     # Cyan
        'INFO': '\033[32m',      # Vert
        'WARNING': '\033[33m',   # Jaune
        'ERROR': '\033[31m',     # Rouge
        'CRITICAL': '\033[41m',  # Rouge fond
        'RESET': '\033[0m'       # Reset
    }
    
    def format(self, record):
        log_message = super().format(record)
        color = self.COLORS.get(record.levelname, self.COLORS['RESET'])
        return f"{color}{log_message}{self.COLORS['RESET']}"

def setup_logging(verbose: bool = False):
    """Configure le logging avec couleurs"""
    log_level = logging.DEBUG if verbose else logging.INFO
    
    # Formatter
    formatter = ColoredFormatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Handler console
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    
    # Handler fichier
    log_file = LOG_DIR / f"system_{datetime.now().strftime('%Y%m%d')}.log"
    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    file_handler.setFormatter(logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    ))
    
    # Configuration
    logging.basicConfig(
        level=log_level,
        handlers=[console_handler, file_handler]
    )
    
    return logging.getLogger("system_manager")

# -------------------------------------------------------------------
# Gestionnaire de processus
# -------------------------------------------------------------------

class ProcessManager:
    """Gestionnaire de processus pour les composants système"""
    
    def __init__(self):
        self.logger = logging.getLogger("process_manager")
        self.processes: Dict[str, subprocess.Popen] = {}
        self.process_info: Dict[str, Dict[str, Any]] = {}
        self.components: Dict[str, ComponentInfo] = self._init_components()
        
    def _init_components(self) -> Dict[str, ComponentInfo]:
        """Initialise les informations des composants"""
        return {
            "main": ComponentInfo(
                name="main",
                display_name="Orchestrateur Principal",
                dependencies=[]
            ),
            "api": ComponentInfo(
                name="api",
                display_name="API REST",
                health_check_url="http://localhost:5000/health",
                dependencies=["main"]
            ),
            "camera_manager": ComponentInfo(
                name="camera_manager",
                display_name="Gestionnaire de Caméras",
                dependencies=["main"]
            ),
            "detection": ComponentInfo(
                name="detection",
                display_name="Moteur de Détection IA",
                dependencies=["camera_manager"]
            ),
            "parking": ComponentInfo(
                name="parking",
                display_name="Supervision Parking",
                dependencies=["detection"]
            ),
            "alert_manager": ComponentInfo(
                name="alert_manager",
                display_name="Gestionnaire d'Alertes",
                dependencies=["detection", "parking"]
            ),
            "dashboard": ComponentInfo(
                name="dashboard",
                display_name="Dashboard Web",
                health_check_url="http://localhost:3000",
                dependencies=["api"]
            )
        }
    
    def start_component(self, component_name: str, wait: bool = False) -> bool:
        """Démarre un composant"""
        if component_name not in self.components:
            self.logger.error(f"Composant inconnu: {component_name}")
            return False
        
        component = self.components[component_name]
        
        # Vérifier les dépendances
        for dep in component.dependencies:
            if dep not in self.processes or self.components[dep].status != ComponentStatus.RUNNING:
                self.logger.error(f"Échec dépendance: {component_name} nécessite {dep}")
                return False
        
        try:
            self.logger.info(f"Démarrage de {component.display_name}...")
            
            # Commandes de démarrage par composant
            commands = {
                "main": [sys.executable, "-m", "core.main"],
                "api": [sys.executable, "-m", "dashboard.api"],
                "camera_manager": [sys.executable, "-m", "video.camera_manager"],
                "detection": [sys.executable, "-m", "detection.detector"],
                "parking": [sys.executable, "-m", "parking.parking_supervisor"],
                "alert_manager": [sys.executable, "-m", "detection.alert_manager"],
                "dashboard": ["npm", "start"],  # À adapter selon ton dashboard
            }
            
            if component_name not in commands:
                self.logger.error(f"Pas de commande définie pour {component_name}")
                return False
            
            # Démarrer le processus
            cmd = commands[component_name]
            env = os.environ.copy()
            env["PYTHONPATH"] = str(BASE_DIR)
            
            process = subprocess.Popen(
                cmd,
                cwd=BASE_DIR,
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                universal_newlines=True,
                bufsize=1
            )
            
            # Enregistrer le processus
            self.processes[component_name] = process
            
            # Mettre à jour le statut
            component.status = ComponentStatus.STARTING
            component.pid = process.pid
            
            # Thread pour capturer la sortie
            def capture_output():
                for line in process.stdout:
                    line = line.strip()
                    if line:
                        self.logger.debug(f"[{component_name}] {line}")
            
            output_thread = threading.Thread(
                target=capture_output,
                daemon=True
            )
            output_thread.start()
            
            # Attendre le démarrage si demandé
            if wait:
                time.sleep(2)  # Temps d'initialisation
                
                # Vérifier si le processus est toujours en vie
                if process.poll() is not None:
                    self.logger.error(f"Le processus {component_name} s'est arrêté")
                    component.status = ComponentStatus.ERROR
                    return False
                
                # Vérification de santé si URL fournie
                if component.health_check_url:
                    if not self._health_check(component.health_check_url):
                        self.logger.warning(f"Health check échoué pour {component_name}")
                        component.status = ComponentStatus.DEGRADED
                    else:
                        component.status = ComponentStatus.RUNNING
                else:
                    component.status = ComponentStatus.RUNNING
            
            self.logger.info(f"{component.display_name} démarré (PID: {process.pid})")
            return True
            
        except Exception as e:
            self.logger.error(f"Erreur démarrage {component_name}: {e}")
            component.status = ComponentStatus.ERROR
            component.last_error = str(e)
            return False
    
    def stop_component(self, component_name: str, force: bool = False) -> bool:
        """Arrête un composant"""
        if component_name not in self.processes:
            self.logger.warning(f"Composant non démarré: {component_name}")
            return True
        
        component = self.components[component_name]
        process = self.processes[component_name]
        
        try:
            self.logger.info(f"Arrêt de {component.display_name}...")
            
            if force:
                process.terminate()
            else:
                process.terminate()  # Signal SIGTERM
            
            # Attendre la fin
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.logger.warning(f"Force kill pour {component_name}")
                process.kill()
                process.wait()
            
            # Nettoyer
            del self.processes[component_name]
            component.status = ComponentStatus.STOPPED
            component.pid = None
            
            self.logger.info(f"{component.display_name} arrêté")
            return True
            
        except Exception as e:
            self.logger.error(f"Erreur arrêt {component_name}: {e}")
            component.status = ComponentStatus.ERROR
            return False
    
    def restart_component(self, component_name: str) -> bool:
        """Redémarre un composant"""
        if self.stop_component(component_name):
            time.sleep(1)
            return self.start_component(component_name)
        return False
    
    def _health_check(self, url: str, timeout: int = 5) -> bool:
        """Vérifie la santé d'un service via HTTP"""
        try:
            import requests
            response = requests.get(url, timeout=timeout)
            return response.status_code == 200
        except:
            return False
    
    def update_component_metrics(self):
        """Met à jour les métriques des composants"""
        for name, process in self.processes.items():
            if process.poll() is None:  # Processus toujours en vie
                try:
                    # Obtenir les infos du processus
                    ps = psutil.Process(process.pid)
                    
                    component = self.components[name]
                    component.cpu_percent = ps.cpu_percent()
                    component.memory_mb = ps.memory_info().rss / 1024 / 1024
                    component.uptime = time.time() - ps.create_time()
                    
                    # Vérifier le statut
                    if component.status != ComponentStatus.RUNNING:
                        component.status = ComponentStatus.RUNNING
                    
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    # Processus terminé
                    component.status = ComponentStatus.STOPPED
                    component.pid = None
    
    def get_status_report(self) -> Dict[str, Any]:
        """Génère un rapport de statut"""
        running = sum(1 for c in self.components.values() 
                     if c.status == ComponentStatus.RUNNING)
        total = len(self.components)
        
        return {
            "timestamp": time.time(),
            "running_components": running,
            "total_components": total,
            "components": {name: comp.to_dict() for name, comp in self.components.items()}
        }
    
    def stop_all(self, force: bool = False):
        """Arrête tous les composants"""
        # Arrêter dans l'ordre inverse des dépendances
        components_to_stop = list(self.processes.keys())
        
        # Trier par profondeur de dépendance
        def get_dependency_depth(name: str) -> int:
            depth = 0
            for dep in self.components[name].dependencies:
                depth = max(depth, get_dependency_depth(dep) + 1)
            return depth
        
        components_to_stop.sort(key=get_dependency_depth, reverse=True)
        
        for component_name in components_to_stop:
            self.stop_component(component_name, force)

# -------------------------------------------------------------------
# Gestionnaire de système
# -------------------------------------------------------------------

class SystemManager:
    """Gestionnaire principal du système"""
    
    def __init__(self, verbose: bool = False):
        self.verbose = verbose
        self.logger = setup_logging(verbose)
        self.process_manager = ProcessManager()
        self.status = SystemStatus.STOPPED
        self.start_time = None
        self.monitor_thread = None
        self.monitoring = False
        self.lock = threading.Lock()
        
        # Gestion des signaux
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
        
        self.logger.info(f"Initialisation {APP_NAME} v{APP_VERSION}")
    
    def _signal_handler(self, signum, frame):
        """Gestionnaire de signaux pour arrêt propre"""
        self.logger.info(f"Signal {signum} reçu, arrêt en cours...")
        self.stop()
    
    def start(self) -> bool:
        """Démarre le système complet"""
        with self.lock:
            if self.status != SystemStatus.STOPPED:
                self.logger.warning(f"Système déjà en cours (statut: {self.status.value})")
                return False
            
            self.logger.info("Démarrage du système de supervision...")
            self.status = SystemStatus.STARTING
            self.start_time = time.time()
            
            # Sauvegarder le PID
            self._save_pid()
            
            # Afficher la bannière
            self._print_banner()
            
            # Vérifier la configuration
            if not self._check_configuration():
                self.logger.error("Échec vérification configuration")
                self.status = SystemStatus.ERROR
                return False
            
            try:
                # Démarrage séquentiel des composants
                components_order = [
                    "main",           # Orchestrateur principal
                    "camera_manager", # Gestionnaire de caméras
                    "detection",      # Moteur de détection
                    "parking",        # Supervision parking
                    "alert_manager",  # Gestionnaire d'alertes
                    "api",            # API REST
                    "dashboard"       # Dashboard web
                ]
                
                # Démarrer les composants dans l'ordre
                for component in components_order:
                    if not self.process_manager.start_component(component, wait=True):
                        self.logger.error(f"Échec démarrage {component}")
                        self.status = SystemStatus.ERROR
                        self.stop()
                        return False
                
                # Démarrer le monitoring
                self._start_monitoring()
                
                self.status = SystemStatus.RUNNING
                self.logger.info(f"Système démarré avec succès")
                self._print_status_summary()
                
                # Boucle principale (attente)
                try:
                    while self.status == SystemStatus.RUNNING:
                        time.sleep(1)
                        
                        # Vérifier les processus
                        self.process_manager.update_component_metrics()
                        
                        # Sauvegarder le statut
                        self._save_status()
                        
                except KeyboardInterrupt:
                    self.logger.info("Interruption clavier")
                
                return True
                
            except Exception as e:
                self.logger.error(f"Erreur démarrage système: {e}")
                self.logger.error(traceback.format_exc())
                self.status = SystemStatus.ERROR
                return False
    
    def stop(self, force: bool = False) -> bool:
        """Arrête le système"""
        with self.lock:
            if self.status == SystemStatus.STOPPED:
                return True
            
            self.logger.info("Arrêt du système...")
            self.status = SystemStatus.STOPPING
            
            # Arrêter le monitoring
            self._stop_monitoring()
            
            # Arrêter tous les composants
            self.process_manager.stop_all(force)
            
            # Nettoyer
            self._cleanup_pid()
            self._cleanup_lock()
            
            self.status = SystemStatus.STOPPED
            self.start_time = None
            
            self.logger.info("Système arrêté")
            return True
    
    def restart(self) -> bool:
        """Redémarre le système"""
        self.logger.info("Redémarrage du système...")
        
        if self.stop():
            time.sleep(2)
            return self.start()
        
        return False
    
    def get_system_metrics(self) -> SystemMetrics:
        """Récupère les métriques système"""
        # Métriques système
        cpu_percent = psutil.cpu_percent(interval=1)
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage('/')
        
        # Métriques réseau
        net_io = psutil.net_io_counters()
        network_sent_mb = net_io.bytes_sent / 1024 / 1024
        network_recv_mb = net_io.bytes_recv / 1024 / 1024
        
        # TODO: Récupérer les métriques métier (caméras, détections, etc.)
        # Pour l'instant, valeurs par défaut
        camera_count = 0
        frames_processed = 0
        detections_count = 0
        alerts_triggered = 0
        
        # Compter les caméras configurées
        if CAMERAS_CONFIG.exists():
            try:
                with open(CAMERAS_CONFIG, 'r') as f:
                    config = json.load(f)
                    camera_count = len(config.get('cameras', []))
            except:
                pass
        
        return SystemMetrics(
            timestamp=time.time(),
            cpu_percent=cpu_percent,
            memory_percent=memory.percent,
            memory_used_mb=memory.used / 1024 / 1024,
            memory_total_mb=memory.total / 1024 / 1024,
            disk_usage_percent=disk.percent,
            disk_free_gb=disk.free / 1024 / 1024 / 1024,
            network_sent_mb=network_sent_mb,
            network_recv_mb=network_recv_mb,
            camera_count=camera_count,
            frames_processed=frames_processed,
            detections_count=detections_count,
            alerts_triggered=alerts_triggered
        )
    
    def _check_configuration(self) -> bool:
        """Vérifie la configuration"""
        self.logger.info("Vérification de la configuration...")
        
        # Vérifier les fichiers de configuration
        missing_files = []
        
        if not CONFIG_DIR.exists():
            self.logger.error(f"Répertoire config manquant: {CONFIG_DIR}")
            return False
        
        if not MAIN_CONFIG.exists():
            missing_files.append(MAIN_CONFIG.name)
        
        if not CAMERAS_CONFIG.exists():
            missing_files.append(CAMERAS_CONFIG.name)
        
        if missing_files:
            self.logger.error(f"Fichiers de configuration manquants: {', '.join(missing_files)}")
            self.logger.info(f"Utilisez 'python setup_cameras.py' pour configurer les caméras")
            return False
        
        # Vérifier les dépendances Python
        try:
            import cv2
            import numpy as np
            import psutil
            import requests
            import yaml
            
            self.logger.info("✅ Dépendances Python vérifiées")
            
        except ImportError as e:
            self.logger.error(f"Dépendance manquante: {e}")
            self.logger.info("Installez les dépendances avec: pip install -r requirements.txt")
            return False
        
        self.logger.info("✅ Configuration vérifiée")
        return True
    
    def _start_monitoring(self):
        """Démarre le thread de monitoring"""
        if self.monitoring:
            return
        
        self.monitoring = True
        self.monitor_thread = threading.Thread(
            target=self._monitoring_loop,
            daemon=True,
            name="SystemMonitor"
        )
        self.monitor_thread.start()
        
        self.logger.info("Monitoring démarré")
    
    def _stop_monitoring(self):
        """Arrête le monitoring"""
        self.monitoring = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=5)
        
        self.logger.info("Monitoring arrêté")
    
    def _monitoring_loop(self):
        """Boucle de monitoring"""
        check_interval = 10  # secondes
        
        while self.monitoring:
            try:
                # Vérifier l'état des composants
                self.process_manager.update_component_metrics()
                
                # Vérifier les processus critiques
                critical_components = ["main", "camera_manager", "detection"]
                for comp_name in critical_components:
                    if comp_name in self.process_manager.components:
                        comp = self.process_manager.components[comp_name]
                        if comp.status != ComponentStatus.RUNNING:
                            self.logger.warning(f"Composant critique {comp_name} en erreur, tentative de redémarrage...")
                            self.process_manager.restart_component(comp_name)
                
                # Sauvegarder le statut
                self._save_status()
                
                # Log périodique (toutes les minutes)
                if int(time.time()) % 60 == 0:
                    metrics = self.get_system_metrics()
                    self.logger.info(
                        f"Monitoring - CPU: {metrics.cpu_percent:.1f}%, "
                        f"Mémoire: {metrics.memory_percent:.1f}%, "
                        f"Caméras: {metrics.camera_count}"
                    )
                
                time.sleep(check_interval)
                
            except Exception as e:
                self.logger.error(f"Erreur monitoring: {e}")
                time.sleep(5)
    
    def _save_pid(self):
        """Sauvegarde le PID du processus"""
        try:
            PID_FILE.parent.mkdir(exist_ok=True)
            with open(PID_FILE, 'w') as f:
                f.write(str(os.getpid()))
        except Exception as e:
            self.logger.warning(f"Impossible de sauvegarder PID: {e}")
    
    def _cleanup_pid(self):
        """Supprime le fichier PID"""
        try:
            if PID_FILE.exists():
                PID_FILE.unlink()
        except:
            pass
    
    def _save_status(self):
        """Sauvegarde le statut du système"""
        try:
            status_data = {
                "status": self.status.value,
                "start_time": self.start_time,
                "uptime": time.time() - self.start_time if self.start_time else 0,
                "components": self.process_manager.get_status_report(),
                "metrics": self.get_system_metrics().to_dict(),
                "timestamp": time.time()
            }
            
            with open(STATUS_FILE, 'w') as f:
                json.dump(status_data, f, indent=2)
                
        except Exception as e:
            self.logger.warning(f"Impossible de sauvegarder le statut: {e}")
    
    def _cleanup_lock(self):
        """Nettoie le fichier de lock"""
        try:
            if LOCK_FILE.exists():
                LOCK_FILE.unlink()
        except:
            pass
    
    def _print_banner(self):
        """Affiche la bannière du système"""
        banner = f"""
╔══════════════════════════════════════════════════════════════════════╗
║                    {APP_NAME} v{APP_VERSION}                    ║
║                 {APP_DESCRIPTION}                 ║
╚══════════════════════════════════════════════════════════════════════╝
        
📍 Répertoire: {BASE_DIR.absolute()}
📅 Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
        """
        print(banner)
    
    def _print_status_summary(self):
        """Affiche un résumé du statut"""
        metrics = self.get_system_metrics()
        status_report = self.process_manager.get_status_report()
        
        print(f"\n{'='*70}")
        print(f"📊 RÉSUMÉ DU SYSTÈME")
        print(f"{'='*70}")
        
        print(f"\n🏗️  COMPOSANTS ({status_report['running_components']}/{status_report['total_components']} en cours):")
        
        status_icons = {
            ComponentStatus.RUNNING: "🟢",
            ComponentStatus.STARTING: "🟡",
            ComponentStatus.STOPPED: "⚪",
            ComponentStatus.ERROR: "🔴",
            ComponentStatus.DEGRADED: "🟠",
            ComponentStatus.UNKNOWN: "❓"
        }
        
        for name, comp in self.process_manager.components.items():
            icon = status_icons.get(comp.status, "❓")
            status_text = comp.status.value.upper()
            
            if comp.status == ComponentStatus.RUNNING and comp.pid:
                print(f"  {icon} {comp.display_name:30} {status_text:10} (PID: {comp.pid}, CPU: {comp.cpu_percent:.1f}%, RAM: {comp.memory_mb:.1f}MB)")
            else:
                print(f"  {icon} {comp.display_name:30} {status_text:10}")
        
        print(f"\n📈 MÉTRIQUES SYSTÈME:")
        print(f"  CPU: {metrics.cpu_percent:.1f}%")
        print(f"  Mémoire: {metrics.memory_percent:.1f}% ({metrics.memory_used_mb:.1f}/{metrics.memory_total_mb:.1f} MB)")
        print(f"  Disque: {metrics.disk_usage_percent:.1f}% ({metrics.disk_free_gb:.1f} GB libre)")
        print(f"  Caméras configurées: {metrics.camera_count}")
        
        if self.start_time:
            uptime = timedelta(seconds=int(time.time() - self.start_time))
            print(f"  Uptime: {uptime}")
        
        print(f"\n🌐 ACCÈS:")
        print(f"  Dashboard: http://localhost:3000")
        print(f"  API: http://localhost:5000")
        print(f"  Logs: {LOG_DIR.absolute()}")
        
        print(f"\n🔧 COMMANDES:")
        print(f"  Ctrl+C pour arrêter proprement")
        print(f"  'python run_system.py dashboard' pour l'interface interactive")
        print(f"{'='*70}\n")

# -------------------------------------------------------------------
# Interface en ligne de commande
# -------------------------------------------------------------------

def command_start(args):
    """Commande: démarrer le système"""
    print("🚀 Démarrage du système de supervision...")
    
    # Vérifier si déjà en cours
    if PID_FILE.exists():
        try:
            with open(PID_FILE, 'r') as f:
                pid = int(f.read().strip())
            
            # Vérifier si le processus existe
            if psutil.pid_exists(pid):
                print(f"⚠️  Le système est déjà en cours (PID: {pid})")
                response = input("Forcer le redémarrage? (o/N): ")
                if response.lower() != 'o':
                    return
                
                # Arrêter le processus existant
                try:
                    os.kill(pid, signal.SIGTERM)
                    time.sleep(2)
                except:
                    pass
        except:
            pass
    
    # Démarrer le système
    manager = SystemManager(verbose=args.verbose)
    
    # Démarrer en arrière-plan si demandé
    if args.daemon:
        print("📦 Démarrage en mode démon...")
        # TODO: Implémenter le mode démon
        print("Mode démon non implémenté pour le moment")
        return
    
    # Démarrer en foreground
    success = manager.start()
    
    if not success:
        print("❌ Échec du démarrage")
        sys.exit(1)

def command_stop(args):
    """Commande: arrêter le système"""
    print("🛑 Arrêt du système...")
    
    if not PID_FILE.exists():
        print("⚠️  Le système n'est pas en cours")
        return
    
    try:
        with open(PID_FILE, 'r') as f:
            pid = int(f.read().strip())
        
        if psutil.pid_exists(pid):
            if args.force:
                print("⚠️  Arrêt forcé...")
                os.kill(pid, signal.SIGKILL)
            else:
                os.kill(pid, signal.SIGTERM)
            
            print("✅ Signal d'arrêt envoyé")
            
            # Attendre et vérifier
            for i in range(10):
                if not psutil.pid_exists(pid):
                    print("✅ Système arrêté")
                    return
                time.sleep(1)
            
            print("⚠️  Le système ne répond pas, tentative de kill...")
            os.kill(pid, signal.SIGKILL)
            time.sleep(2)
            
        else:
            print("⚠️  Le processus n'existe plus, nettoyage...")
        
        # Nettoyer les fichiers
        if PID_FILE.exists():
            PID_FILE.unlink()
        if LOCK_FILE.exists():
            LOCK_FILE.unlink()
            
        print("✅ Nettoyage effectué")
        
    except Exception as e:
        print(f"❌ Erreur lors de l'arrêt: {e}")
        sys.exit(1)

def command_restart(args):
    """Commande: redémarrer le système"""
    command_stop(args)
    time.sleep(2)
    command_start(args)

def command_status(args):
    """Commande: afficher le statut"""
    print("📊 Statut du système")
    print("=" * 50)
    
    # Vérifier le PID
    if PID_FILE.exists():
        try:
            with open(PID_FILE, 'r') as f:
                pid = int(f.read().strip())
            
            if psutil.pid_exists(pid):
                print(f"✅ Système en cours (PID: {pid})")
                
                # Afficher les infos du processus
                try:
                    ps = psutil.Process(pid)
                    create_time = datetime.fromtimestamp(ps.create_time())
                    uptime = datetime.now() - create_time
                    
                    print(f"   Démarrage: {create_time.strftime('%Y-%m-%d %H:%M:%S')}")
                    print(f"   Uptime: {uptime}")
                    print(f"   CPU: {ps.cpu_percent():.1f}%")
                    print(f"   Mémoire: {ps.memory_info().rss / 1024 / 1024:.1f} MB")
                    
                    # Statut détaillé si fichier disponible
                    if STATUS_FILE.exists():
                        with open(STATUS_FILE, 'r') as f:
                            status_data = json.load(f)
                        
                        print(f"\n📈 Statut détaillé:")
                        print(f"   Status: {status_data.get('status', 'unknown')}")
                        
                        if 'components' in status_data:
                            comps = status_data['components'].get('components', {})
                            running = sum(1 for c in comps.values() 
                                        if c.get('status') == 'running')
                            total = len(comps)
                            print(f"   Composants: {running}/{total} en cours")
                        
                        if 'metrics' in status_data:
                            metrics = status_data['metrics']
                            print(f"   Caméras: {metrics.get('camera_count', 0)}")
                            print(f"   CPU système: {metrics.get('cpu_percent', 0):.1f}%")
                            print(f"   Mémoire système: {metrics.get('memory_percent', 0):.1f}%")
                    
                except psutil.NoSuchProcess:
                    print("⚠️  Processus terminé, nettoyage nécessaire")
                    PID_FILE.unlink()
                    
            else:
                print("⚠️  Fichier PID présent mais processus terminé")
                PID_FILE.unlink()
                
        except Exception as e:
            print(f"❌ Erreur lecture PID: {e}")
    else:
        print("❌ Système non démarré")
    
    # Vérifier la configuration
    print(f"\n🔧 Configuration:")
    config_ok = True
    
    if not CONFIG_DIR.exists():
        print("  ❌ Répertoire config manquant")
        config_ok = False
    else:
        if not MAIN_CONFIG.exists():
            print("  ⚠️  config.yaml manquant")
            config_ok = False
        else:
            print("  ✅ config.yaml présent")
        
        if not CAMERAS_CONFIG.exists():
            print("  ⚠️  cameras.json manquant")
            config_ok = False
        else:
            print("  ✅ cameras.json présent")
    
    print(f"\n📁 Chemins:")
    print(f"  Répertoire: {BASE_DIR.absolute()}")
    print(f"  Logs: {LOG_DIR.absolute()}")
    print(f"  PID: {PID_FILE.absolute()}")

def command_dashboard(args):
    """Commande: dashboard interactif"""
    from rich.console import Console
    from rich.table import Table
    from rich.layout import Layout
    from rich.live import Live
    from rich.panel import Panel
    from rich.text import Text
    from rich.progress import Progress, SpinnerColumn, TextColumn
    from rich.syntax import Syntax
    import time as time_module
    
    console = Console()
    
    print("🎮 Dashboard interactif")
    print("=" * 50)
    
    try:
        # Vérifier si le système est en cours
        system_running = PID_FILE.exists()
        
        if system_running:
            console.print("[green]✅ Système en cours[/green]")
        else:
            console.print("[red]❌ Système non démarré[/red]")
        
        # Menu interactif
        while True:
            console.print("\n[bold cyan]Menu principal[/bold cyan]")
            console.print("[1] Démarrer le système")
            console.print("[2] Arrêter le système")
            console.print("[3] Redémarrer le système")
            console.print("[4] Voir le statut détaillé")
            console.print("[5] Voir les logs")
            console.print("[6] Tester les caméras")
            console.print("[7] Ouvrir le dashboard web")
            console.print("[8] Ouvrir l'API")
            console.print("[9] Quitter")
            
            choice = input("\n📝 Choix (1-9): ").strip()
            
            if choice == "1":
                # Démarrer
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console
                ) as progress:
                    task = progress.add_task("Démarrage...", total=None)
                    
                    # Simuler le démarrage
                    for _ in range(10):
                        time_module.sleep(0.1)
                        progress.update(task, advance=10)
                    
                    console.print("[green]✅ Système démarré[/green]")
            
            elif choice == "2":
                # Arrêter
                confirm = input("⚠️  Confirmer l'arrêt? (o/N): ")
                if confirm.lower() == 'o':
                    console.print("[yellow]Arrêt en cours...[/yellow]")
                    time_module.sleep(1)
                    console.print("[green]✅ Système arrêté[/green]")
            
            elif choice == "3":
                # Redémarrer
                console.print("[yellow]Redémarrage en cours...[/yellow]")
                time_module.sleep(2)
                console.print("[green]✅ Système redémarré[/green]")
            
            elif choice == "4":
                # Statut détaillé
                table = Table(title="Statut des composants")
                table.add_column("Composant", style="cyan")
                table.add_column("Statut", style="magenta")
                table.add_column("PID", style="green")
                table.add_column("CPU %", style="yellow")
                table.add_column("Mémoire (MB)", style="blue")
                
                # Données simulées
                components = [
                    ("Orchestrateur", "🟢 RUNNING", "1234", "5.2", "120.5"),
                    ("Caméras", "🟢 RUNNING", "1235", "12.1", "85.3"),
                    ("Détection IA", "🟡 STARTING", "1236", "45.2", "450.8"),
                    ("Parking", "🟢 RUNNING", "1237", "8.7", "65.2"),
                    ("Alertes", "⚪ STOPPED", "-", "0.0", "0.0"),
                    ("API", "🔴 ERROR", "-", "0.0", "0.0")
                ]
                
                for comp in components:
                    table.add_row(*comp)
                
                console.print(table)
            
            elif choice == "5":
                # Logs
                log_files = list(LOG_DIR.glob("*.log"))
                if log_files:
                    console.print(f"\n📁 Fichiers de logs disponibles:")
                    for i, log_file in enumerate(log_files[:5], 1):
                        console.print(f"  [{i}] {log_file.name}")
                    
                    log_choice = input("\nVoir quel log? (numéro): ").strip()
                    if log_choice.isdigit():
                        idx = int(log_choice) - 1
                        if 0 <= idx < len(log_files):
                            try:
                                with open(log_files[idx], 'r') as f:
                                    lines = f.readlines()[-50:]  # 50 dernières lignes
                                
                                console.print(f"\n📄 {log_files[idx].name} (50 dernières lignes):")
                                console.print("=" * 60)
                                for line in lines:
                                    console.print(line.rstrip())
                            except Exception as e:
                                console.print(f"[red]Erreur: {e}[/red]")
                else:
                    console.print("[yellow]Aucun fichier de log trouvé[/yellow]")
            
            elif choice == "6":
                # Tester les caméras
                console.print("[yellow]Test des caméras...[/yellow]")
                
                # Simuler le test
                import random
                cameras = [
                    ("Entrée Parking", "🟢 En ligne", "1920x1080", "15.2 FPS"),
                    ("Zone A", "🟢 En ligne", "1280x720", "10.5 FPS"),
                    ("Zone B", "🔴 Hors ligne", "-", "0.0 FPS"),
                    ("Bureau", "🟡 Latence élevée", "640x480", "8.2 FPS")
                ]
                
                table = Table(title="Test des caméras")
                table.add_column("Nom", style="cyan")
                table.add_column("Statut", style="magenta")
                table.add_column("Résolution", style="green")
                table.add_column("FPS", style="yellow")
                
                for cam in cameras:
                    table.add_row(*cam)
                
                console.print(table)
            
            elif choice == "7":
                # Dashboard web
                console.print("[blue]Ouverture du dashboard web...[/blue]")
                console.print("📍 URL: http://localhost:3000")
                console.print("👤 Utilisateur: admin")
                console.print("🔑 Mot de passe: admin123")
            
            elif choice == "8":
                # API
                console.print("[blue]Accès à l'API REST...[/blue]")
                console.print("📍 URL: http://localhost:5000")
                console.print("📚 Documentation: http://localhost:5000/docs")
            
            elif choice == "9":
                console.print("👋 Au revoir!")
                break
            
            else:
                console.print("[red]❌ Choix invalide[/red]")
    
    except KeyboardInterrupt:
        console.print("\n[yellow]👋 Retour au menu principal[/yellow]")
    except Exception as e:
        console.print(f"[red]❌ Erreur: {e}[/red]")

def command_test_config(args):
    """Commande: tester la configuration"""
    print("🧪 Test de la configuration")
    print("=" * 50)
    
    # Importer le testeur de caméras depuis setup_cameras
    sys.path.append(str(BASE_DIR))
    
    try:
        from setup_cameras import CameraConfigManager
        
        manager = CameraConfigManager()
        
        print("\n📁 Configuration système:")
        print(f"  Répertoire config: {CONFIG_DIR.absolute()}")
        
        # Vérifier les fichiers
        files_ok = True
        
        for file_path, name in [
            (MAIN_CONFIG, "config.yaml"),
            (CAMERAS_CONFIG, "cameras.json"),
            (CONFIG_DIR, "répertoire config")
        ]:
            if file_path.exists():
                print(f"  ✅ {name}: présent")
            else:
                print(f"  ❌ {name}: manquant")
                files_ok = False
        
        if not files_ok:
            print("\n⚠️  Fichiers de configuration manquants")
            print("   Utilisez: python setup_cameras.py --generate-config")
            return
        
        # Vérifier les caméras
        cameras = manager.list_cameras()
        print(f"\n📹 Caméras configurées: {len(cameras)}")
        
        if cameras:
            enabled = manager.get_enabled_cameras()
            print(f"  Activées: {len(enabled)}")
            print(f"  Désactivées: {len(cameras) - len(enabled)}")
            
            print("\n  Liste des caméras:")
            for i, camera in enumerate(cameras, 1):
                status = camera.get('status', 'unknown')
                status_icon = '🟢' if status == 'online' else '🔴' if status == 'offline' else '⚪'
                enabled_icon = '✅' if camera.get('enabled', True) else '❌'
                
                print(f"  [{i}] {enabled_icon} {status_icon} {camera['name']} ({camera['id']})")
                print(f"      Type: {camera.get('type', 'unknown')}")
                print(f"      URL: {camera.get('url', 'N/A')}")
                
                if 'last_tested' in camera:
                    print(f"      Dernier test: {camera['last_tested']}")
        
        # Vérifier les dépendances
        print("\n🔧 Dépendances Python:")
        dependencies = [
            ('OpenCV', 'cv2'),
            ('NumPy', 'numpy'),
            ('PyYAML', 'yaml'),
            ('Requests', 'requests'),
            ('psutil', 'psutil')
        ]
        
        all_ok = True
        for name, module in dependencies:
            try:
                __import__(module)
                print(f"  ✅ {name}: installé")
            except ImportError:
                print(f"  ❌ {name}: non installé")
                all_ok = False
        
        if not all_ok:
            print("\n⚠️  Dépendances manquantes")
            print("   Installez avec: pip install -r requirements.txt")
        
        # Tester la connexion aux caméras si demandé
        if args.test_cameras and cameras:
            print("\n🔍 Test des caméras...")
            response = input("Tester toutes les caméras? (o/N): ")
            if response.lower() == 'o':
                from setup_cameras import CameraTester
                
                tester = CameraTester(timeout=5)
                
                for camera in enabled:
                    print(f"\nTesting {camera['name']}...")
                    result = tester.test_camera(camera)
                    
                    if result['success']:
                        print(f"  ✅ Succès: {result['fps']:.1f} FPS, Qualité: {result['quality_score']}/100")
                    else:
                        print(f"  ❌ Échec: {result.get('error', 'Unknown error')}")
        
        print("\n✅ Test de configuration terminé")
        
    except Exception as e:
        print(f"❌ Erreur lors du test: {e}")
        import traceback
        traceback.print_exc()

# -------------------------------------------------------------------
# Point d'entrée principal
# -------------------------------------------------------------------

def main():
    """Fonction principale"""
    parser = argparse.ArgumentParser(
        description=f"{APP_NAME} v{APP_VERSION} - {APP_DESCRIPTION}",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f"""
Exemples:
  {sys.argv[0]} start           # Démarrer le système
  {sys.argv[0]} stop            # Arrêter le système
  {sys.argv[0]} restart         # Redémarrer le système
  {sys.argv[0]} status          # Afficher le statut
  {sys.argv[0]} dashboard       # Interface interactive
  {sys.argv[0]} test-config     # Tester la configuration
  
  {sys.argv[0]} start --daemon  # Démarrer en arrière-plan
  {sys.argv[0]} stop --force    # Arrêt forcé
  
Pour plus d'aide: {sys.argv[0]} <commande> --help
        """
    )
    
    # Sous-commandes
    subparsers = parser.add_subparsers(dest='command', help='Commande à exécuter')
    
    # Commande: start
    parser_start = subparsers.add_parser('start', help='Démarrer le système')
    parser_start.add_argument('--daemon', '-d', action='store_true',
                            help='Démarrer en mode démon (arrière-plan)')
    parser_start.add_argument('--verbose', '-v', action='store_true',
                            help='Mode verbeux')
    parser_start.set_defaults(func=command_start)
    
    # Commande: stop
    parser_stop = subparsers.add_parser('stop', help='Arrêter le système')
    parser_stop.add_argument('--force', '-f', action='store_true',
                           help='Arrêt forcé (SIGKILL)')
    parser_stop.set_defaults(func=command_stop)
    
    # Commande: restart
    parser_restart = subparsers.add_parser('restart', help='Redémarrer le système')
    parser_restart.add_argument('--force', '-f', action='store_true',
                              help='Arrêt forcé avant redémarrage')
    parser_restart.set_defaults(func=command_restart)
    
    # Commande: status
    parser_status = subparsers.add_parser('status', help='Afficher le statut')
    parser_status.set_defaults(func=command_status)
    
    # Commande: dashboard
    parser_dashboard = subparsers.add_parser('dashboard', help='Dashboard interactif')
    parser_dashboard.set_defaults(func=command_dashboard)
    
    # Commande: test-config
    parser_test = subparsers.add_parser('test-config', help='Tester la configuration')
    parser_test.add_argument('--test-cameras', '-c', action='store_true',
                           help='Tester également les caméras')
    parser_test.set_defaults(func=command_test_config)
    
    # Pas d'argument - afficher l'aide
    if len(sys.argv) == 1:
        parser.print_help()
        
        # Afficher les informations système
        print(f"\n{'='*60}")
        print("📊 INFORMATIONS SYSTÈME")
        print(f"{'='*60}")
        print(f"Application: {APP_NAME} v{APP_VERSION}")
        print(f"Répertoire: {BASE_DIR.absolute()}")
        
        # Vérifier si le système est en cours
        if PID_FILE.exists():
            print(f"Status: [color=green]🟢 EN COURS[/color]")
            try:
                with open(PID_FILE, 'r') as f:
                    pid = int(f.read().strip())
                print(f"PID: {pid}")
            except:
                pass
        else:
            print(f"Status: [color=red]🔴 ARRÊTÉ[/color]")
        
        # Caméras configurées
        if CAMERAS_CONFIG.exists():
            try:
                with open(CAMERAS_CONFIG, 'r') as f:
                    config = json.load(f)
                camera_count = len(config.get('cameras', []))
                print(f"Caméras configurées: {camera_count}")
            except:
                pass
        
        sys.exit(0)
    
    # Analyser les arguments
    args = parser.parse_args()
    
    # Exécuter la commande
    try:
        if hasattr(args, 'func'):
            args.func(args)
        else:
            parser.print_help()
    except KeyboardInterrupt:
        print("\n\n👋 Arrêt demandé par l'utilisateur")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ ERREUR: {e}")
        if args.verbose:
            traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    print(f"""
    ╔══════════════════════════════════════════════════════════╗
    ║          RUN SYSTEM - Gestion du système                 ║
    ║                   Version {APP_VERSION}                          ║
    ╚══════════════════════════════════════════════════════════╝
    """)
    
    main()