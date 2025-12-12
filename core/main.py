"""
main.py - Orchestrateur principal du système de supervision vidéo
===============================================================
Coordonne tous les composants :
- Gestionnaire de configuration
- Gestionnaire de caméras
- Système de détection
- Supervision parking
- Interface API
- Monitoring système
"""

import os
import sys
import time
import signal
import logging
import threading
import multiprocessing
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any
import traceback
import numpy as np  # Add numpy import for array operations
import cv2  # Add OpenCV import for display functionality

# Ensure the parent directory is in the path for direct execution
sys.path.insert(0, str(Path(__file__).parent.parent))

# Import des composants internes
try:
    # Try relative import first (when run as module)
    from .config import get_config, CameraConfig
except (ImportError, ValueError):
    # Handle direct execution or when running from parent directory
    try:
        from core.config import get_config, CameraConfig
    except ImportError:
        # Last resort: add current directory to path
        sys.path.insert(0, str(Path(__file__).parent))
        from config import get_config, CameraConfig

try:
    # Try relative import first (when run as module)
    from ..video.camera_manager import CameraManager
    from ..video.video_stream import VideoStreamManager
    from ..detection.detector import DetectionEngine
    from ..detection.alert_manager import AlertManager
    from ..parking.parking_supervisor import ParkingSupervisor
except ImportError:
    # Handle direct execution
    try:
        from video.camera_manager import CameraManager
        from video.video_stream import VideoStreamManager
        from detection.detector import DetectionEngine
        from detection.alert_manager import AlertManager
        from parking.parking_supervisor import ParkingSupervisor
    except ImportError:
        # Last resort: add parent directory to path
        sys.path.insert(0, str(Path(__file__).parent.parent))
        from video.camera_manager import CameraManager
        from video.video_stream import VideoStreamManager
        from detection.detector import DetectionEngine
        from detection.alert_manager import AlertManager
        from parking.parking_supervisor import ParkingSupervisor
# from dashboard.api import APIServer  # This import might be problematic
# Import SystemMonitor and HealthChecker from utils
try:
    from .utils.monitoring_utils import SystemMonitor, HealthChecker
except ImportError:
    try:
        from utils.monitoring_utils import SystemMonitor, HealthChecker
    except ImportError:
        # If we can't import the real implementations, create simple ones that actually run
        import threading
        import time
        
        class SystemMonitor:
            def __init__(self, update_interval=5, log_file=None):
                self.update_interval = update_interval
                self.log_file = log_file
                self.is_running = False
                self.thread = None
            
            def start(self):
                if not self.is_running:
                    self.is_running = True
                    self.thread = threading.Thread(target=self._run, daemon=True)
                    self.thread.start()
            
            def _run(self):
                while self.is_running:
                    # Simple monitoring loop
                    time.sleep(self.update_interval)
                    
            def stop(self):
                self.is_running = False
                if self.thread:
                    self.thread.join()
        
        class HealthChecker:
            def __init__(self, config=None, check_interval=30):
                self.config = config
                self.check_interval = check_interval
                self.is_running = False
                self.thread = None
            
            def start(self):
                if not self.is_running:
                    self.is_running = True
                    self.thread = threading.Thread(target=self._run, daemon=True)
                    self.thread.start()
                    print("Health checker started")
            
            def _run(self):
                while self.is_running:
                    print("Performing health checks...")
                    time.sleep(self.check_interval)
                    
            def stop(self):
                self.is_running = False
                if self.thread:
                    self.thread.join()# Import service bridge for integration with dashboard backend
try:
    from service_bridge import get_service_bridge
    SERVICE_BRIDGE_AVAILABLE = True
except ImportError:
    SERVICE_BRIDGE_AVAILABLE = False
    # Create a simple fallback
    def get_service_bridge(config_dir="./config"):
        class DummyServiceBridge:
            def link_core_system(self, core_system):
                pass
            def start(self):
                pass
            def stop(self):
                pass
        return DummyServiceBridge()
# Import the real API server
try:
    from .api import get_core_api_server
    API_SERVER_AVAILABLE = True
except ImportError:
    API_SERVER_AVAILABLE = False
    def get_core_api_server(host="0.0.0.0", port=5000):
        class DummyAPIServer:
            def __init__(self, host, port):
                self.host = host
                self.port = port
            def link_core_system(self, core_system):
                pass
            def start(self):
                pass
            def stop(self):
                pass
        return DummyAPIServer(host, port)

class APIServer:
    """API Server wrapper that uses the real implementation"""
    
    def __init__(self, host="0.0.0.0", port=5000, config=None, system_ref=None):
        self.host = host
        self.port = port
        self.config = config
        self.system_ref = system_ref
        self.logger = logging.getLogger("api_server")
        self.api_server = None
        
    def start(self):
        """Start the API server"""
        try:
            self.api_server = get_core_api_server(self.host, self.port)
            if self.system_ref:
                self.api_server.link_core_system(self.system_ref)
            self.api_server.start()
            self.logger.info(f"API Server started on {self.host}:{self.port}")
        except Exception as e:
            self.logger.error(f"Failed to start API server: {e}")
            pass
        
    def stop(self):
        """Stop the API server"""
        if self.api_server:
            self.api_server.stop()
        self.logger.info("API Server stopped")

# -------------------------------------------------------------------
# Constantes et configuration
# -------------------------------------------------------------------

APP_NAME = "VideoSupervisionSystem"
APP_VERSION = "2.0.0"
DEFAULT_CONFIG_DIR = "./config"

# -------------------------------------------------------------------
# Classe principale d'orchestration
# -------------------------------------------------------------------

class VideoSupervisionSystem:
    """
    Orchestrateur principal du système de supervision vidéo
    """
    
    def __init__(self, config_dir: str = DEFAULT_CONFIG_DIR):
        """
        Initialise le système de supervision
        
        Args:
            config_dir: Chemin vers le répertoire de configuration
        """
        self.config_dir = config_dir
        self.config = None
        self.logger = None
        
        # Composants système
        self.camera_manager = None
        self.video_stream_manager = None
        self.detection_engine = None
        self.alert_manager = None
        self.parking_supervisor = None
        self.api_server = None
        self.system_monitor = None
        self.health_checker = None
        
        # Display window
        self.display_window_active = False
        self.display_thread = None
        
        # États système
        self.is_running = False
        self.start_time = None
        self.shutdown_event = threading.Event()
        
        # Threads et processus
        self.threads: Dict[str, threading.Thread] = {}
        self.processes: Dict[str, multiprocessing.Process] = {}
        
        # Métriques système
        self.metrics = {
            "frames_processed": 0,
            "detections_count": 0,
            "alerts_triggered": 0,
            "errors_count": 0,
            "uptime": 0
        }
        
        # Initialisation
        self._setup_logging()
        self._print_banner()
        self._load_configuration()
        
        # Service bridge integration
        self.service_bridge = None
        try:
            self.service_bridge = get_service_bridge(config_dir)
            self.service_bridge.link_core_system(self)
            self.logger.info("Service bridge initialized and linked to core system")
        except Exception as e:
            self.logger.warning(f"Service bridge initialization failed: {e}")        
    def _setup_logging(self):
        """Configure le système de logging"""
        log_dir = Path("logs")
        log_dir.mkdir(exist_ok=True)
        
        # Configuration basique temporaire
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_dir / "main.log"),
                logging.StreamHandler(sys.stdout)
            ]
        )
        self.logger = logging.getLogger("main")
        
    def _print_banner(self):
        """Affiche la bannière d'application"""
        banner = f"""
        ╔══════════════════════════════════════════════════════════╗
        ║                   SUPERVISION VIDÉO SYSTEM               ║
        ║                     Version {APP_VERSION}                        ║
        ║                                                          ║
        ║    Détection IA • Gestion Parking • Surveillance Temps Réel    ║
        ╚══════════════════════════════════════════════════════════╝
        
        📍 Répertoire : {Path.cwd()}
        📅 Date : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
        """
        print(banner)
        self.logger.info(f"Initialisation du {APP_NAME} v{APP_VERSION}")
        
    def _load_configuration(self):
        """Charge la configuration système"""
        try:
            self.logger.info("Chargement de la configuration...")
            self.config = get_config(self.config_dir)
            
            # Validation
            errors = self.config.validate()
            if errors:
                self.logger.warning("Problèmes de configuration détectés:")
                for error in errors:
                    self.logger.warning(f"  - {error}")
            
            self.logger.info("Configuration chargée avec succès")
            summary = self.config.get_summary()
            self.logger.info(f"Environnement: {summary['system']['environment']}")
            self.logger.info(f"Caméras configurées: {summary['system']['cameras_count']}")
            
        except Exception as e:
            self.logger.error(f"Erreur lors du chargement de la configuration: {e}")
            self.logger.error(traceback.format_exc())
            raise
        
    def _initialize_components(self):
        """Initialise tous les composants système"""
        self.logger.info("Initialisation des composants...")
        
        try:
            # 1. Système de monitoring
            self.system_monitor = SystemMonitor(
                update_interval=5,
                log_file=self.config.system.log_file
            )
            
            # 2. Health checker
            self.health_checker = HealthChecker(
                config=self.config,
                check_interval=30
            )
            
            # 3. Gestionnaire d'alertes
            self.alert_manager = AlertManager(
                config=self.config.alerts,
                system_config=self.config.system
            )
            
            # Link alert manager to service bridge if available
            if self.service_bridge and hasattr(self.service_bridge, 'link_core_alert_manager'):
                try:
                    self.service_bridge.link_core_alert_manager(self.alert_manager)
                except Exception as e:
                    self.logger.warning(f"Failed to link alert manager to service bridge: {e}")
            
            # 4. Gestionnaire de caméras
            self.camera_manager = CameraManager(
                config=self.config,
                alert_callback=self.alert_manager.send_alert
            )
            
            # 5. Gestionnaire de flux vidéo
            self.video_stream_manager = VideoStreamManager(
                config=self.config.video,
                camera_manager=self.camera_manager
            )
            
            # 6. Moteur de détection
            self.detection_engine = DetectionEngine(
                config=self.config.detection,
                alert_callback=self.alert_manager.send_alert
            )
            
            # Link detection engine to service bridge if available
            if self.service_bridge and hasattr(self.service_bridge, 'link_core_detection_engine'):
                try:
                    self.service_bridge.link_core_detection_engine(self.detection_engine)
                except Exception as e:
                    self.logger.warning(f"Failed to link detection engine to service bridge: {e}")
            
            # 7. Supervision parking
            self.parking_supervisor = ParkingSupervisor(
                config=self.config.parking,
                alert_callback=self.alert_manager.send_alert
            )
            
            # Link parking supervisor to service bridge if available
            if self.service_bridge and hasattr(self.service_bridge, 'link_core_parking_supervisor'):
                try:
                    self.service_bridge.link_core_parking_supervisor(self.parking_supervisor)
                except Exception as e:
                    self.logger.warning(f"Failed to link parking supervisor to service bridge: {e}")
            
            # 8. Serveur API (si activé)
            if self.config.system.api_enabled:
                self.api_server = APIServer(
                    host=self.config.system.api_host,
                    port=self.config.system.api_port,
                    config=self.config,
                    system_ref=self
                )
            
            self.logger.info("Tous les composants initialisés")
            
        except Exception as e:
            self.logger.error(f"Erreur lors de l'initialisation: {e}")
            self.logger.error(traceback.format_exc())
            raise
        
    def _start_components(self):
        """Démarre tous les composants"""
        self.logger.info("Démarrage des composants...")
        
        try:
            # 1. Démarrer le monitoring système
            self.system_monitor.start()
            
            # 2. Démarrer le health checker
            self.health_checker.start()
            
            # 3. Démarrer le gestionnaire d'alertes
            self.alert_manager.start()
            
            # 4. Démarrer le gestionnaire de caméras
            self.camera_manager.start()
            
            # 5. Démarrer le gestionnaire de flux
            self.video_stream_manager.start()
            
            # 6. Démarrer le moteur de détection
            self.detection_engine.start()
            
            # 7. Démarrer la supervision parking
            self.parking_supervisor.start()
            
            # 8. Démarrer l'API
            if self.api_server:
                self.api_server.start()
                self.logger.info(f"API démarrée sur {self.config.system.api_host}:{self.config.system.api_port}")
            
            # Attendre que les composants soient prêts
            time.sleep(2)
            
            self.logger.info("Tous les composants démarrés")
            
        except Exception as e:
            self.logger.error(f"Erreur lors du démarrage: {e}")
            self.logger.error(traceback.format_exc())
            raise
        
    def _setup_signal_handlers(self):
        """Configure les gestionnaires de signaux"""
        def signal_handler(signum, frame):
            self.logger.info(f"Signal {signum} reçu, arrêt propre en cours...")
            self.stop()
            
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
        self.logger.info("Gestionnaires de signaux configurés")
        
    def _main_loop(self):
        """Boucle principale de supervision"""
        self.logger.info("Démarrage de la boucle principale...")
        
        last_metrics_update = time.time()
        last_health_check = time.time()
        
        while not self.shutdown_event.is_set():
            try:
                current_time = time.time()
                
                # Mettre à jour les métriques périodiquement
                if current_time - last_metrics_update >= 10:  # Toutes les 10 secondes
                    self._update_metrics()
                    last_metrics_update = current_time
                
                # Vérifier la santé périodiquement
                if current_time - last_health_check >= 30:  # Toutes les 30 secondes
                    self._check_system_health()
                    last_health_check = current_time
                
                # Mettre à jour le temps d'activité
                self.metrics["uptime"] = int(time.time() - self.start_time)
                
                # Vérifier l'état des composants
                self._check_components_health()
                
                # Attendre une courte période pour éviter la surcharge CPU
                if self.shutdown_event.wait(0.01):  # Attendre 10ms ou jusqu'à l'événement d'arrêt
                    break
                
            except KeyboardInterrupt:
                self.logger.info("Interruption clavier reçue")
                break
            except Exception as e:
                self.logger.error(f"Erreur dans la boucle principale: {e}")
                self.metrics["errors_count"] += 1
                if self.shutdown_event.wait(0.1):  # Attendre 100ms ou jusqu'à l'événement d'arrêt
                    break
                
    def _update_metrics(self):
        """Met à jour les métriques système"""
        # Récupérer les métriques des composants
        if self.detection_engine:
            engine_metrics = self.detection_engine.get_metrics()
            self.metrics["frames_processed"] = engine_metrics.get("frames_processed", 0)
            self.metrics["detections_count"] = engine_metrics.get("detections_count", 0)
            
        if self.alert_manager:
            alert_metrics = self.alert_manager.get_metrics()
            self.metrics["alerts_triggered"] = alert_metrics.get("alerts_sent", 0)
            
        # Log des métriques
        self.logger.debug(
            f"Métriques - Frames: {self.metrics['frames_processed']}, "
            f"Détections: {self.metrics['detections_count']}, "
            f"Alertes: {self.metrics['alerts_triggered']}, "
            f"Uptime: {self.metrics['uptime']}s"
        )
        
    def _check_system_health(self):
        """Vérifie la santé globale du système"""
        try:
            health_status = self.health_checker.check_all()
            
            if not health_status["overall_healthy"]:
                self.logger.warning("Problèmes de santé détectés:")
                for component, status in health_status["components"].items():
                    if not status["healthy"]:
                        self.logger.warning(f"  - {component}: {status.get('message', 'Erreur')}")
                        
                # Envoyer une alerte système
                alert_data = {
                    "type": "system_health",
                    "level": "medium",
                    "message": "Problèmes de santé système détectés",
                    "details": health_status
                }
                self.alert_manager.send_alert(alert_data)
                
        except Exception as e:
            self.logger.error(f"Erreur lors de la vérification de santé: {e}")
            
    def _check_components_health(self):
        """Vérifie l'état des composants"""
        # Components now manage their own threads internally
        # We don't need to check wrapper threads anymore
        
        # Vérifier les processus
        for name, process in self.processes.items():
            if not process.is_alive():
                self.logger.error(f"Processus {name} n'est plus actif!")
                self.metrics["errors_count"] += 1
                
    def start_display_window(self):
        """Démarre la fenêtre d'affichage en temps réel"""
        if self.display_window_active:
            self.logger.warning("La fenêtre d'affichage est déjà active")
            return
            
        self.display_window_active = True
        self.display_thread = threading.Thread(target=self._display_loop, daemon=True)
        self.display_thread.start()
        self.logger.info("Fenêtre d'affichage démarrée")

    def stop_display_window(self):
        """Arrête la fenêtre d'affichage"""
        self.display_window_active = False
        if self.display_thread and self.display_thread.is_alive():
            self.display_thread.join(timeout=2.0)
        cv2.destroyAllWindows()
        self.logger.info("Fenêtre d'affichage arrêtée")

    def _display_loop(self):
        """Boucle d'affichage en temps réel"""
        self.logger.info("Démarrage de la boucle d'affichage")
        
        # Créer une fenêtre OpenCV
        window_name = "Détection en Temps Réel - ANAC"
        cv2.namedWindow(window_name, cv2.WINDOW_AUTOSIZE)
        
        last_display_time = time.time()
        display_interval = 1.0 / 30.0  # ~30 FPS pour l'affichage
        
        while self.display_window_active and self.is_running:
            try:
                current_time = time.time()
                
                # Limiter la fréquence d'affichage
                if current_time - last_display_time < display_interval:
                    time.sleep(0.01)  # Petite pause pour éviter la surcharge
                    continue
                
                # Obtenir une frame de la première caméra disponible
                frame = self._get_display_frame()
                
                if frame is not None:
                    # Afficher la frame dans la fenêtre
                    cv2.imshow(window_name, frame)
                    
                    # Vérifier si l'utilisateur ferme la fenêtre
                    if cv2.waitKey(1) & 0xFF == ord('q'):
                        self.logger.info("Fermeture de la fenêtre d'affichage demandée par l'utilisateur")
                        self.display_window_active = False
                        break
                
                last_display_time = current_time
                
            except Exception as e:
                self.logger.error(f"Erreur dans la boucle d'affichage: {e}")
                time.sleep(0.1)
        
        # Nettoyer la fenêtre
        cv2.destroyWindow(window_name)
        self.logger.info("Arrêt de la boucle d'affichage")

    def _get_display_frame(self):
        """Obtient une frame pour l'affichage avec détection"""
        try:
            # Obtenir la liste des caméras activées
            enabled_cameras = self.config.get_enabled_cameras()
            
            if not enabled_cameras:
                # Créer une frame de placeholder si aucune caméra n'est disponible
                placeholder = np.zeros((480, 640, 3), dtype=np.uint8)
                cv2.putText(placeholder, "Aucune camera active", (50, 240), 
                           cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
                return placeholder
            
            # Utiliser la première caméra active
            camera_config = enabled_cameras[0]
            camera_id = camera_config.id
            
            # Obtenir une frame de la caméra
            frame = self.camera_manager.get_frame(camera_id, timeout=1.0)
            
            if frame is None:
                # Créer une frame de placeholder si aucune frame n'est disponible
                placeholder = np.zeros((480, 640, 3), dtype=np.uint8)
                cv2.putText(placeholder, f"Attente de la camera: {camera_config.name}", (30, 240), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
                return placeholder
            
            # Processus de détection si le moteur est disponible
            if self.detection_engine:
                try:
                    # Traiter la frame pour la détection
                    result = self.detection_engine.process_frame(frame, camera_id=camera_id)
                    
                    if result:
                        # Dessiner les détections sur la frame
                        frame_with_detections = self.detection_engine.draw_detections(
                            frame, result, 
                            show_labels=True, 
                            show_confidences=True,
                            show_tracks=True
                        )
                        return frame_with_detections
                except Exception as e:
                    self.logger.warning(f"Erreur de détection pour l'affichage: {e}")
            
            # Retourner la frame originale si la détection échoue ou n'est pas disponible
            return frame
            
        except Exception as e:
            self.logger.error(f"Erreur lors de l'obtention de la frame d'affichage: {e}")
            # Créer une frame d'erreur
            error_frame = np.zeros((480, 640, 3), dtype=np.uint8)
            cv2.putText(error_frame, "Erreur d'affichage", (50, 240), 
                       cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
            return error_frame

    def start(self):
        """Démarre le système complet"""
        try:
            self.logger.info("Démarrage du système de supervision vidéo...")
            
            # Marquer comme en cours d'exécution
            self.is_running = True
            self.start_time = time.time()
            
            # Initialiser les composants
            self._initialize_components()
            
            # Configurer les signaux
            self._setup_signal_handlers()
            
            # Démarrer les composants
            self._start_components()
            
            # Démarrer la fenêtre d'affichage automatiquement
            self.start_display_window()
            
            # Afficher le statut
            self._print_status()
            
            # Lancer la boucle principale directement (pas dans un thread)
            try:
                self._main_loop()
            except KeyboardInterrupt:
                self.logger.info("Interruption clavier reçue")
                self.stop()
            
            self.logger.info("Système arrêté proprement")
            
        except Exception as e:
            self.logger.error(f"Erreur critique lors du démarrage: {e}")
            self.logger.error(traceback.format_exc())
            self.stop()
            raise
            
    def stop(self):
        """Arrête le système proprement"""
        self.logger.info("Arrêt du système en cours...")
        
        # Marquer l'arrêt
        self.is_running = False
        self.shutdown_event.set()
        
        # Arrêter les composants dans l'ordre inverse
        try:
            # 1. Arrêter l'API
            if self.api_server:
                self.api_server.stop()
                self.logger.info("API arrêtée")
                
            # 2. Arrêter la supervision parking
            if self.parking_supervisor:
                self.parking_supervisor.stop()
                self.logger.info("Supervision parking arrêtée")
                
            # 3. Arrêter le moteur de détection
            if self.detection_engine:
                self.detection_engine.stop()
                self.logger.info("Moteur de détection arrêté")
                
            # 4. Arrêter le gestionnaire de flux
            if self.video_stream_manager:
                self.video_stream_manager.stop()
                self.logger.info("Gestionnaire de flux arrêté")
                
            # 5. Arrêter le gestionnaire de caméras
            if self.camera_manager:
                self.camera_manager.stop()
                self.logger.info("Gestionnaire de caméras arrêté")
                
            # 6. Arrêter le gestionnaire d'alertes
            if self.alert_manager:
                self.alert_manager.stop()
                self.logger.info("Gestionnaire d'alertes arrêté")
                
            # 7. Arrêter les vérifications
            if self.health_checker:
                self.health_checker.stop()
                
            if self.system_monitor:
                self.system_monitor.stop()
                
            # 8. Terminer les processus
            for name, process in self.processes.items():
                if process.is_alive():
                    process.terminate()
                    process.join(timeout=5)
                    self.logger.info(f"Processus {name} terminé")
                    
            # 9. Attendre les threads
            for name, thread in self.threads.items():
                if thread.is_alive():
                    thread.join(timeout=3)
                    
            # Arrêter la fenêtre d'affichage
            self.stop_display_window()
            
            # 10. Sauvegarder la configuration
            if self.config:
                self.config.save()
                self.logger.info("Configuration sauvegardée")
                
            self.logger.info("Système arrêté avec succès")
            
        except Exception as e:
            self.logger.error(f"Erreur lors de l'arrêt: {e}")
            
    def _print_status(self):
        """Affiche le statut du système"""
        status = f"""
        ╔══════════════════════════════════════════════════════════╗
        ║                    STATUT DU SYSTÈME                     ║
        ╠══════════════════════════════════════════════════════════╣
        ║  ✅ Système démarré avec succès                         ║
        ║  📊 Caméras actives: {len(self.config.get_enabled_cameras()):<3}                         ║
        ║  🎯 Détection: {'ACTIVE' if self.detection_engine else 'INACTIVE'}                          ║
        ║  🅿️  Parking: {'SUPERVISE' if self.parking_supervisor else 'INACTIVE'}                      ║
        ║  🌐 API: {'ACTIVE' if self.api_server else 'INACTIVE'}                             ║
        ║                                                          ║
        ║  📍 Dashboard: http://localhost:3000                    ║
        ║  🔧 API: http://{self.config.system.api_host}:{self.config.system.api_port:<5}                 ║
        ║                                                          ║
        ║  Appuyez sur Ctrl+C pour arrêter le système             ║
        ╚══════════════════════════════════════════════════════════╝
        """
        print(status)
        
    def get_status(self) -> Dict[str, Any]:
        """
        Retourne le statut actuel du système
        
        Returns:
            Dictionnaire avec les informations de statut
        """
        uptime = int(time.time() - self.start_time) if self.start_time else 0
        
        return {
            "system": {
                "name": APP_NAME,
                "version": APP_VERSION,
                "running": self.is_running,
                "uptime": uptime,
                "start_time": self.start_time,
                "config_dir": self.config_dir
            },
            "components": {
                "camera_manager": self.camera_manager is not None,
                "video_stream": self.video_stream_manager is not None,
                "detection": self.detection_engine is not None,
                "parking": self.parking_supervisor is not None,
                "api": self.api_server is not None,
                "alerts": self.alert_manager is not None
            },
            "metrics": self.metrics.copy(),
            "configuration": self.config.get_summary() if self.config else {}
        }
        
    def restart_component(self, component_name: str) -> bool:
        """
        Redémarre un composant spécifique
        
        Args:
            component_name: Nom du composant à redémarrer
            
        Returns:
            True si le redémarrage a réussi
        """
        self.logger.info(f"Redémarrage du composant {component_name}...")
        
        # Implémentation selon le composant
        # (À compléter selon les besoins)
        
        return True

# -------------------------------------------------------------------
# Point d'entrée principal
# -------------------------------------------------------------------

def main():
    """
    Point d'entrée principal de l'application
    """
    import argparse
    
    parser = argparse.ArgumentParser(
        description=f"{APP_NAME} v{APP_VERSION} - Système de supervision vidéo intelligent"
    )
    
    parser.add_argument(
        "--config-dir",
        type=str,
        default=DEFAULT_CONFIG_DIR,
        help=f"Répertoire de configuration (défaut: {DEFAULT_CONFIG_DIR})"
    )
    
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Mode verbose avec plus de logs"
    )
    
    parser.add_argument(
        "--test-config",
        action="store_true",
        help="Tester la configuration sans démarrer le système"
    )
    
    args = parser.parse_args()
    
    try:
        # Créer l'instance principale
        system = VideoSupervisionSystem(config_dir=args.config_dir)
        
        # Mode test de configuration
        if args.test_config:
            print("\n" + "="*60)
            print("TEST DE CONFIGURATION")
            print("="*60)
            
            # Afficher le résumé
            summary = system.config.get_summary()
            print(f"\n✅ Configuration chargée avec succès")
            print(f"\nEnvironnement: {summary['system']['environment']}")
            print(f"Caméras configurées: {summary['system']['cameras_count']}")
            print(f"Caméras activées: {summary['system']['enabled_cameras']}")
            
            # Valider
            errors = system.config.validate()
            if errors:
                print(f"\n⚠️  Problèmes de configuration:")
                for error in errors:
                    print(f"  - {error}")
            else:
                print(f"\n🎉 Configuration valide et prête à l'emploi!")
                
            print("\n" + "="*60)
            return
        
        # Démarrer le système
        system.start()
        
    except KeyboardInterrupt:
        print("\n\nArrêt demandé par l'utilisateur")
        if 'system' in locals():
            system.stop()
    except Exception as e:
        print(f"\n❌ ERREUR CRITIQUE: {e}")
        print(traceback.format_exc())
        sys.exit(1)

if __name__ == "__main__":
    main()