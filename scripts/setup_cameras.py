"""
setup_cameras.py - Configuration et gestion des caméras pour le système de supervision
===============================================================================

Fonctionnalités:
- Configuration interactive des caméras
- Test de connexion aux flux RTSP/IP
- Génération automatique de configuration
- Vérification de la qualité des flux
- Export/import de configuration
- Interface en ligne de commande

Utilisation:
    python setup_cameras.py --add-camera
    python setup_cameras.py --test-all
    python setup_cameras.py --generate-config
"""

import os
import sys
import json
import time
import cv2
import argparse
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
import numpy as np
from datetime import datetime

# -------------------------------------------------------------------
# Configuration de base
# -------------------------------------------------------------------

CONFIG_DIR = Path("./config")
CAMERAS_CONFIG_FILE = CONFIG_DIR / "cameras.json"
BACKUP_DIR = CONFIG_DIR / "backups"

# Création des répertoires
CONFIG_DIR.mkdir(exist_ok=True)
BACKUP_DIR.mkdir(exist_ok=True)

# -------------------------------------------------------------------
# Classes pour la gestion des caméras
# -------------------------------------------------------------------

class CameraTester:
    """Testeur de caméras pour vérifier la connectivité et la qualité"""
    
    def __init__(self, timeout: int = 10):
        self.timeout = timeout
        self.results = {}
        
    def test_camera(self, camera_config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Teste une caméra avec sa configuration
        
        Args:
            camera_config: Configuration de la caméra
            
        Returns:
            Résultats du test
        """
        camera_id = camera_config.get('id', 'unknown')
        camera_name = camera_config.get('name', 'Unnamed')
        source = camera_config.get('url', camera_config.get('source', ''))
        
        print(f"\n🔍 Test de la caméra: {camera_name} ({camera_id})")
        print(f"   Source: {source}")
        
        result = {
            'camera_id': camera_id,
            'camera_name': camera_name,
            'source': source,
            'timestamp': datetime.now().isoformat(),
            'success': False,
            'error': None,
            'properties': {},
            'frames_received': 0,
            'test_duration': 0,
            'fps': 0,
            'resolution': None,
            'connection_time': 0,
            'quality_score': 0
        }
        
        start_time = time.time()
        cap = None
        
        try:
            # Préparer la source
            source_prepared = self._prepare_source(source, camera_config)
            
            # Ouvrir la capture vidéo avec timeout
            print(f"   Connexion en cours...", end='', flush=True)
            cap = cv2.VideoCapture(source_prepared)
            
            # Définir le timeout d'ouverture
            cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, self.timeout * 1000)
            
            # Vérifier la connexion
            if not cap.isOpened():
                result['error'] = "Impossible d'ouvrir le flux"
                return result
            
            connection_time = time.time() - start_time
            result['connection_time'] = connection_time
            print(f" ✓ ({connection_time:.1f}s)")
            
            # Récupérer les propriétés
            properties = self._get_camera_properties(cap)
            result['properties'] = properties
            
            # Test de lecture de frames
            print(f"   Test de lecture des frames...", end='', flush=True)
            frames_to_test = 30  # Tester 30 frames
            frames_received = 0
            fps_start = time.time()
            
            for i in range(frames_to_test):
                ret, frame = cap.read()
                if ret and frame is not None:
                    frames_received += 1
                    
                    # Enregistrer la résolution à la première frame
                    if i == 0:
                        height, width = frame.shape[:2]
                        result['resolution'] = f"{width}x{height}"
                    
                    # Calculer un score de qualité basique
                    if i % 10 == 0:
                        quality = self._assess_frame_quality(frame)
                        result['quality_score'] = max(result['quality_score'], quality)
                else:
                    if i == 0:
                        result['error'] = "Aucune frame reçue"
                        break
                
                # Petite pause pour éviter la surcharge
                time.sleep(0.01)
            
            fps_end = time.time()
            test_duration = fps_end - fps_start
            
            # Calculer le FPS
            if test_duration > 0:
                result['fps'] = frames_received / test_duration
            else:
                result['fps'] = 0
            
            result['frames_received'] = frames_received
            result['test_duration'] = test_duration
            
            # Déterminer le succès
            if frames_received > 0:
                result['success'] = True
                print(f" ✓ ({frames_received}/{frames_to_test} frames, {result['fps']:.1f} FPS)")
                
                # Évaluation
                if result['fps'] >= 10:
                    print(f"   ✅ Bonne connectivité ({result['fps']:.1f} FPS)")
                elif result['fps'] >= 5:
                    print(f"   ⚠️  Connectivité moyenne ({result['fps']:.1f} FPS)")
                else:
                    print(f"   ❌ Connectivité faible ({result['fps']:.1f} FPS)")
                
                if result['quality_score'] >= 70:
                    print(f"   ✅ Bonne qualité d'image ({result['quality_score']}/100)")
                elif result['quality_score'] >= 40:
                    print(f"   ⚠️  Qualité d'image moyenne ({result['quality_score']}/100)")
                else:
                    print(f"   ❌ Mauvaise qualité d'image ({result['quality_score']}/100)")
            else:
                result['error'] = "Aucune frame valide reçue"
                print(f" ❌")
            
        except Exception as e:
            result['error'] = str(e)
            print(f" ❌ Erreur: {e}")
        
        finally:
            if cap is not None:
                cap.release()
        
        result['test_duration'] = time.time() - start_time
        self.results[camera_id] = result
        return result
    
    def _prepare_source(self, source: str, config: Dict[str, Any]) -> str:
        """Prépare la source avec les informations d'authentification"""
        if not source:
            return ""
        
        # Ajouter les credentials RTSP si fournis
        if config.get('type') == 'rtsp' and config.get('username') and config.get('password'):
            if 'rtsp://' in source and '@' not in source:
                # Format: rtsp://username:password@ip:port/path
                protocol = 'rtsp://'
                if source.startswith('rtsps://'):
                    protocol = 'rtsps://'
                    path = source[8:]
                else:
                    path = source[7:]
                
                source = f"{protocol}{config['username']}:{config['password']}@{path}"
        
        return source
    
    def _get_camera_properties(self, cap: cv2.VideoCapture) -> Dict[str, float]:
        """Récupère les propriétés de la caméra"""
        properties = {}
        
        # Propriétés courantes
        prop_map = {
            cv2.CAP_PROP_FRAME_WIDTH: 'frame_width',
            cv2.CAP_PROP_FRAME_HEIGHT: 'frame_height',
            cv2.CAP_PROP_FPS: 'fps',
            cv2.CAP_PROP_BRIGHTNESS: 'brightness',
            cv2.CAP_PROP_CONTRAST: 'contrast',
            cv2.CAP_PROP_SATURATION: 'saturation',
            cv2.CAP_PROP_HUE: 'hue',
            cv2.CAP_PROP_GAIN: 'gain',
            cv2.CAP_PROP_EXPOSURE: 'exposure',
            cv2.CAP_PROP_AUTO_EXPOSURE: 'auto_exposure',
            cv2.CAP_PROP_AUTOFOCUS: 'autofocus',
        }
        
        for prop_id, prop_name in prop_map.items():
            try:
                value = cap.get(prop_id)
                if value != -1:  # -1 signifie non supporté
                    properties[prop_name] = float(value)
            except:
                pass
        
        return properties
    
    def _assess_frame_quality(self, frame: np.ndarray) -> float:
        """Évalue la qualité d'une frame (0-100)"""
        if frame is None:
            return 0
        
        try:
            # Convertir en niveaux de gris
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            
            # 1. Contraste (variance des pixels)
            contrast = np.std(gray)
            
            # 2. Netteté (Laplacian variance)
            laplacian = cv2.Laplacian(gray, cv2.CV_64F)
            sharpness = laplacian.var()
            
            # 3. Luminosité (moyenne)
            brightness = np.mean(gray)
            
            # Score composite (poids arbitraires)
            score = 0
            
            # Contraste (max score 40)
            if contrast > 50:
                score += 40
            elif contrast > 30:
                score += 30
            elif contrast > 15:
                score += 20
            else:
                score += 10
            
            # Netteté (max score 40)
            if sharpness > 100:
                score += 40
            elif sharpness > 50:
                score += 30
            elif sharpness > 20:
                score += 20
            else:
                score += 10
            
            # Luminosité (max score 20)
            if 50 <= brightness <= 200:
                score += 20
            elif 30 <= brightness <= 220:
                score += 15
            else:
                score += 5
            
            return min(score, 100)
        
        except:
            return 50  # Score par défaut
    
    def generate_report(self) -> Dict[str, Any]:
        """Génère un rapport complet des tests"""
        total_cameras = len(self.results)
        successful = sum(1 for r in self.results.values() if r['success'])
        failed = total_cameras - successful
        
        # Statistiques
        avg_fps = np.mean([r['fps'] for r in self.results.values() if r['success']]) if successful > 0 else 0
        avg_quality = np.mean([r['quality_score'] for r in self.results.values() if r['success']]) if successful > 0 else 0
        
        report = {
            'generated_at': datetime.now().isoformat(),
            'summary': {
                'total_cameras': total_cameras,
                'successful': successful,
                'failed': failed,
                'success_rate': successful / total_cameras if total_cameras > 0 else 0,
                'average_fps': float(avg_fps),
                'average_quality': float(avg_quality)
            },
            'cameras': self.results,
            'recommendations': self._generate_recommendations()
        }
        
        return report
    
    def _generate_recommendations(self) -> List[str]:
        """Génère des recommandations basées sur les tests"""
        recommendations = []
        
        for camera_id, result in self.results.items():
            if not result['success']:
                recommendations.append(f"⚠️  Caméra {camera_id} ({result['camera_name']}): Échec de connexion. Vérifier l'URL et les credentials.")
            
            elif result['fps'] < 5:
                recommendations.append(f"⚠️  Caméra {camera_id}: FPS très bas ({result['fps']:.1f}). Vérifier la bande passante ou réduire la résolution.")
            
            elif result['quality_score'] < 40:
                recommendations.append(f"⚠️  Caméra {camera_id}: Qualité d'image faible ({result['quality_score']}/100). Ajuster les paramètres de la caméra.")
        
        if not recommendations:
            recommendations.append("✅ Toutes les caméras sont correctement configurées.")
        
        return recommendations

# -------------------------------------------------------------------
# Gestionnaire de configuration
# -------------------------------------------------------------------

class CameraConfigManager:
    """Gestionnaire de configuration des caméras"""
    
    def __init__(self, config_file: Path = CAMERAS_CONFIG_FILE):
        self.config_file = config_file
        self.config = self._load_config()
    
    def _load_config(self) -> Dict[str, Any]:
        """Charge la configuration depuis le fichier"""
        if not self.config_file.exists():
            # Configuration par défaut
            return {
                "version": "1.0",
                "last_updated": datetime.now().isoformat(),
                "cameras": []
            }
        
        try:
            with open(self.config_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"❌ Erreur de chargement de la configuration: {e}")
            return {
                "version": "1.0",
                "last_updated": datetime.now().isoformat(),
                "cameras": []
            }
    
    def save_config(self):
        """Sauvegarde la configuration dans le fichier"""
        try:
            # Créer une sauvegarde
            self._create_backup()
            
            # Sauvegarder
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=2, ensure_ascii=False)
            
            print(f"✅ Configuration sauvegardée: {self.config_file}")
            return True
        
        except Exception as e:
            print(f"❌ Erreur de sauvegarde: {e}")
            return False
    
    def _create_backup(self):
        """Crée une sauvegarde de la configuration"""
        if self.config_file.exists():
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_file = BACKUP_DIR / f"cameras_backup_{timestamp}.json"
            
            try:
                import shutil
                shutil.copy2(self.config_file, backup_file)
                print(f"📦 Backup créé: {backup_file}")
            except Exception as e:
                print(f"⚠️  Impossible de créer le backup: {e}")
    
    def add_camera(self, camera_config: Dict[str, Any]) -> bool:
        """Ajoute une nouvelle caméra à la configuration"""
        # Validation basique
        required_fields = ['id', 'name', 'type', 'url']
        for field in required_fields:
            if field not in camera_config:
                print(f"❌ Champ requis manquant: {field}")
                return False
        
        # Vérifier l'unicité de l'ID
        camera_id = camera_config['id']
        existing_ids = [cam['id'] for cam in self.config['cameras']]
        
        if camera_id in existing_ids:
            print(f"❌ ID de caméra déjà existant: {camera_id}")
            return False
        
        # Ajouter des métadonnées par défaut
        camera_config['enabled'] = camera_config.get('enabled', True)
        camera_config['priority'] = camera_config.get('priority', 99)
        camera_config['fps'] = camera_config.get('fps', 15.0)
        camera_config['location'] = camera_config.get('location', '')
        camera_config['created_at'] = datetime.now().isoformat()
        camera_config['last_tested'] = None
        camera_config['status'] = 'unknown'
        
        # Ajouter à la configuration
        self.config['cameras'].append(camera_config)
        self.config['last_updated'] = datetime.now().isoformat()
        
        print(f"✅ Caméra ajoutée: {camera_config['name']} ({camera_id})")
        return True
    
    def remove_camera(self, camera_id: str) -> bool:
        """Retire une caméra de la configuration"""
        for i, camera in enumerate(self.config['cameras']):
            if camera['id'] == camera_id:
                removed_camera = self.config['cameras'].pop(i)
                self.config['last_updated'] = datetime.now().isoformat()
                print(f"✅ Caméra retirée: {removed_camera['name']} ({camera_id})")
                return True
        
        print(f"❌ Caméra non trouvée: {camera_id}")
        return False
    
    def update_camera(self, camera_id: str, updates: Dict[str, Any]) -> bool:
        """Met à jour une caméra existante"""
        for camera in self.config['cameras']:
            if camera['id'] == camera_id:
                # Mettre à jour les champs
                for key, value in updates.items():
                    camera[key] = value
                
                camera['updated_at'] = datetime.now().isoformat()
                self.config['last_updated'] = datetime.now().isoformat()
                
                print(f"✅ Caméra mise à jour: {camera['name']} ({camera_id})")
                return True
        
        print(f"❌ Caméra non trouvée: {camera_id}")
        return False
    
    def get_camera(self, camera_id: str) -> Optional[Dict[str, Any]]:
        """Récupère une caméra par son ID"""
        for camera in self.config['cameras']:
            if camera['id'] == camera_id:
                return camera
        return None
    
    def list_cameras(self) -> List[Dict[str, Any]]:
        """Liste toutes les caméras"""
        return self.config['cameras']
    
    def get_enabled_cameras(self) -> List[Dict[str, Any]]:
        """Récupère la liste des caméras activées"""
        return [cam for cam in self.config['cameras'] if cam.get('enabled', True)]
    
    def test_all_cameras(self) -> Dict[str, Any]:
        """Teste toutes les caméras et met à jour leur statut"""
        tester = CameraTester()
        results = {}
        
        print(f"\n{'='*60}")
        print(f"🧪 TEST DE TOUTES LES CAMÉRAS")
        print(f"{'='*60}")
        
        cameras = self.get_enabled_cameras()
        total = len(cameras)
        
        if total == 0:
            print("Aucune caméra à tester.")
            return {}
        
        for i, camera in enumerate(cameras, 1):
            print(f"\n[{i}/{total}] ", end='')
            result = tester.test_camera(camera)
            results[camera['id']] = result
            
            # Mettre à jour le statut dans la configuration
            status_update = {
                'last_tested': result['timestamp'],
                'status': 'online' if result['success'] else 'offline',
                'test_result': result
            }
            self.update_camera(camera['id'], status_update)
        
        # Générer le rapport
        report = tester.generate_report()
        
        print(f"\n{'='*60}")
        print(f"📊 RAPPORT DE TEST")
        print(f"{'='*60}")
        print(f"Caméras testées: {report['summary']['total_cameras']}")
        print(f"Succès: {report['summary']['successful']}")
        print(f"Échecs: {report['summary']['failed']}")
        print(f"Taux de succès: {report['summary']['success_rate']:.1%}")
        print(f"FPS moyen: {report['summary']['average_fps']:.1f}")
        print(f"Qualité moyenne: {report['summary']['average_quality']:.0f}/100")
        
        print(f"\n📋 RECOMMANDATIONS:")
        for rec in report['recommendations']:
            print(f"  {rec}")
        
        # Sauvegarder le rapport
        self._save_test_report(report)
        
        return report
    
    def _save_test_report(self, report: Dict[str, Any]):
        """Sauvegarde le rapport de test"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_file = BACKUP_DIR / f"test_report_{timestamp}.json"
        
        try:
            with open(report_file, 'w', encoding='utf-8') as f:
                json.dump(report, f, indent=2, ensure_ascii=False)
            
            print(f"\n📄 Rapport sauvegardé: {report_file}")
        except Exception as e:
            print(f"⚠️  Impossible de sauvegarder le rapport: {e}")
    
    def export_config(self, output_file: Path) -> bool:
        """Exporte la configuration vers un fichier"""
        try:
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=2, ensure_ascii=False)
            
            print(f"✅ Configuration exportée: {output_file}")
            return True
        
        except Exception as e:
            print(f"❌ Erreur d'export: {e}")
            return False
    
    def import_config(self, input_file: Path) -> bool:
        """Importe la configuration depuis un fichier"""
        try:
            with open(input_file, 'r', encoding='utf-8') as f:
                imported_config = json.load(f)
            
            # Fusionner les configurations
            imported_cameras = imported_config.get('cameras', [])
            
            for camera in imported_cameras:
                # Vérifier si la caméra existe déjà
                existing = self.get_camera(camera['id'])
                if existing:
                    # Demander confirmation pour le remplacement
                    print(f"⚠️  Caméra existante: {existing['name']}")
                    response = input(f"Remplacer par {camera['name']}? (o/n): ")
                    if response.lower() != 'o':
                        continue
                
                # Ajouter la caméra
                self.add_camera(camera)
            
            print(f"✅ Configuration importée: {len(imported_cameras)} caméras")
            return True
        
        except Exception as e:
            print(f"❌ Erreur d'import: {e}")
            return False

# -------------------------------------------------------------------
# Interface en ligne de commande
# -------------------------------------------------------------------

def interactive_camera_setup():
    """Interface interactive pour l'ajout de caméras"""
    print(f"\n{'='*60}")
    print(f"➕ AJOUT INTERACTIF D'UNE CAMÉRA")
    print(f"{'='*60}")
    
    camera_config = {}
    
    # ID de la caméra
    camera_id = input("\n1. ID unique de la caméra (ex: parking-entrance): ").strip()
    if not camera_id:
        print("❌ ID requis")
        return None
    camera_config['id'] = camera_id
    
    # Nom de la caméra
    camera_name = input("2. Nom de la caméra (ex: 'Entrée Parking'): ").strip()
    camera_config['name'] = camera_name if camera_name else camera_id
    
    # Type de caméra
    print("\n3. Type de caméra:")
    print("   1) RTSP (caméra IP)")
    print("   2) HTTP (flux MJPEG)")
    print("   3) USB (webcam)")
    print("   4) Fichier vidéo")
    print("   5) ONVIF")
    
    type_choice = input("   Choix (1-5): ").strip()
    type_map = {
        '1': 'rtsp',
        '2': 'http',
        '3': 'usb',
        '4': 'file',
        '5': 'onvif'
    }
    camera_config['type'] = type_map.get(type_choice, 'rtsp')
    
    # URL/Source
    if camera_config['type'] == 'rtsp':
        default_url = 'rtsp://admin:password@192.168.1.100:554/stream1'
        url = input(f"4. URL RTSP [défaut: {default_url}]: ").strip()
        camera_config['url'] = url if url else default_url
    
    elif camera_config['type'] == 'http':
        default_url = 'http://192.168.1.100/video.mjpg'
        url = input(f"4. URL HTTP [défaut: {default_url}]: ").strip()
        camera_config['url'] = url if url else default_url
    
    elif camera_config['type'] == 'usb':
        device_id = input("4. ID du périphérique USB (ex: 0, 1) [défaut: 0]: ").strip()
        camera_config['url'] = device_id if device_id else '0'
    
    elif camera_config['type'] == 'file':
        file_path = input("4. Chemin du fichier vidéo: ").strip()
        camera_config['url'] = file_path
    
    elif camera_config['type'] == 'onvif':
        onvif_url = input("4. URL ONVIF (ex: http://192.168.1.100/onvif/device_service): ").strip()
        camera_config['url'] = onvif_url
    
    # Authentification
    if camera_config['type'] in ['rtsp', 'http', 'onvif']:
        print("\n5. Authentification (laisser vide si aucune):")
        username = input("   Nom d'utilisateur: ").strip()
        password = input("   Mot de passe: ").strip()
        
        if username:
            camera_config['username'] = username
        if password:
            camera_config['password'] = password
    
    # Emplacement
    location = input("\n6. Emplacement physique (ex: 'Entrée principale'): ").strip()
    if location:
        camera_config['location'] = location
    
    # FPS cible
    fps = input("\n7. FPS cible [défaut: 15]: ").strip()
    if fps and fps.isdigit():
        camera_config['fps'] = float(fps)
    else:
        camera_config['fps'] = 15.0
    
    # Priorité
    priority = input("\n8. Priorité (1=haute, 99=basse) [défaut: 99]: ").strip()
    if priority and priority.isdigit():
        camera_config['priority'] = int(priority)
    else:
        camera_config['priority'] = 99
    
    # Tags
    print("\n9. Tags (séparés par des virgules):")
    print("   Ex: parking,entrance,security,outdoor")
    tags_input = input("   Tags: ").strip()
    if tags_input:
        camera_config['tags'] = [tag.strip() for tag in tags_input.split(',')]
    
    # Afficher le résumé
    print(f"\n{'='*60}")
    print(f"📋 RÉSUMÉ DE LA CONFIGURATION")
    print(f"{'='*60}")
    for key, value in camera_config.items():
        if key != 'password':
            print(f"  {key}: {value}")
        else:
            print(f"  {key}: {'*' * len(value)}")
    
    # Confirmation
    confirm = input("\n✅ Ajouter cette caméra? (o/n): ").strip().lower()
    
    if confirm == 'o':
        return camera_config
    else:
        print("❌ Ajout annulé")
        return None

def main():
    """Fonction principale"""
    parser = argparse.ArgumentParser(
        description="Configuration et gestion des caméras de surveillance",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemples:
  %(prog)s --add-camera          # Ajout interactif d'une caméra
  %(prog)s --list                # Liste toutes les caméras
  %(prog)s --test-all            # Teste toutes les caméras
  %(prog)s --test camera_id      # Teste une caméra spécifique
  %(prog)s --remove camera_id    # Supprime une caméra
  %(prog)s --enable camera_id    # Active une caméra
  %(prog)s --disable camera_id   # Désactive une caméra
  %(prog)s --generate-config     # Génère un fichier de configuration
  %(prog)s --export output.json  # Exporte la configuration
  %(prog)s --import input.json   # Importe une configuration
        """
    )
    
    parser.add_argument('--add-camera', action='store_true',
                       help='Ajouter une caméra interactivement')
    parser.add_argument('--list', action='store_true',
                       help='Lister toutes les caméras')
    parser.add_argument('--test-all', action='store_true',
                       help='Tester toutes les caméras')
    parser.add_argument('--test', type=str,
                       help='Tester une caméra spécifique')
    parser.add_argument('--remove', type=str,
                       help='Supprimer une caméra par son ID')
    parser.add_argument('--enable', type=str,
                       help='Activer une caméra')
    parser.add_argument('--disable', type=str,
                       help='Désactiver une caméra')
    parser.add_argument('--generate-config', action='store_true',
                       help='Générer un fichier de configuration')
    parser.add_argument('--export', type=str,
                       help='Exporter la configuration vers un fichier')
    parser.add_argument('--import', type=str, dest='import_file',
                       help='Importer une configuration depuis un fichier')
    parser.add_argument('--show-config', action='store_true',
                       help='Afficher le chemin de configuration')
    
    args = parser.parse_args()
    
    # Initialiser le gestionnaire
    manager = CameraConfigManager()
    
    # Afficher le chemin de configuration
    if args.show_config:
        print(f"📁 Répertoire de configuration: {CONFIG_DIR.absolute()}")
        print(f"📄 Fichier de configuration: {CAMERAS_CONFIG_FILE.absolute()}")
        return
    
    # Ajout interactif
    if args.add_camera:
        camera_config = interactive_camera_setup()
        if camera_config:
            if manager.add_camera(camera_config):
                # Tester automatiquement
                tester = CameraTester()
                result = tester.test_camera(camera_config)
                
                if result['success']:
                    print("✅ Caméra ajoutée et testée avec succès!")
                    manager.update_camera(camera_config['id'], {
                        'last_tested': result['timestamp'],
                        'status': 'online'
                    })
                else:
                    print("⚠️  Caméra ajoutée mais échec du test initial")
                    manager.update_camera(camera_config['id'], {
                        'last_tested': result['timestamp'],
                        'status': 'offline'
                    })
                
                manager.save_config()
    
    # Lister les caméras
    elif args.list:
        cameras = manager.list_cameras()
        print(f"\n{'='*60}")
        print(f"📋 LISTE DES CAMÉRAS ({len(cameras)})")
        print(f"{'='*60}")
        
        if not cameras:
            print("Aucune caméra configurée.")
            return
        
        for i, camera in enumerate(cameras, 1):
            status = camera.get('status', 'unknown')
            status_icon = '🟢' if status == 'online' else '🔴' if status == 'offline' else '⚪'
            enabled_icon = '✅' if camera.get('enabled', True) else '❌'
            
            print(f"\n[{i}] {enabled_icon} {status_icon} {camera['name']} ({camera['id']})")
            print(f"    Type: {camera.get('type', 'unknown')}")
            print(f"    URL: {camera.get('url', 'N/A')}")
            print(f"    Emplacement: {camera.get('location', 'Non spécifié')}")
            print(f"    FPS: {camera.get('fps', 'N/A')}")
            print(f"    Priorité: {camera.get('priority', 99)}")
            
            if 'last_tested' in camera:
                print(f"    Dernier test: {camera['last_tested']}")
    
    # Tester toutes les caméras
    elif args.test_all:
        manager.test_all_cameras()
        manager.save_config()
    
    # Tester une caméra spécifique
    elif args.test:
        camera = manager.get_camera(args.test)
        if camera:
            tester = CameraTester()
            result = tester.test_camera(camera)
            
            # Mettre à jour le statut
            manager.update_camera(args.test, {
                'last_tested': result['timestamp'],
                'status': 'online' if result['success'] else 'offline'
            })
            manager.save_config()
        else:
            print(f"❌ Caméra non trouvée: {args.test}")
    
    # Supprimer une caméra
    elif args.remove:
        confirm = input(f"⚠️  Supprimer la caméra '{args.remove}'? (o/n): ").strip().lower()
        if confirm == 'o':
            if manager.remove_camera(args.remove):
                manager.save_config()
    
    # Activer/désactiver une caméra
    elif args.enable:
        if manager.update_camera(args.enable, {'enabled': True}):
            manager.save_config()
            print(f"✅ Caméra '{args.enable}' activée")
        else:
            print(f"❌ Caméra non trouvée: {args.enable}")
    
    elif args.disable:
        if manager.update_camera(args.disable, {'enabled': False}):
            manager.save_config()
            print(f"✅ Caméra '{args.disable}' désactivée")
        else:
            print(f"❌ Caméra non trouvée: {args.disable}")
    
    # Générer une configuration
    elif args.generate_config:
        # Créer un exemple de configuration des caméras
        example_cameras_config = {
            "version": "1.0",
            "last_updated": datetime.now().isoformat(),
            "cameras": [
                {
                    "id": "parking-entrance",
                    "name": "Entrée Parking",
                    "type": "rtsp",
                    "url": "rtsp://admin:password@192.168.1.100:554/stream1",
                    "username": "admin",
                    "password": "password",
                    "location": "Entrée principale",
                    "fps": 15.0,
                    "priority": 1,
                    "enabled": True,
                    "tags": ["parking", "entrance", "security"]
                },
                {
                    "id": "parking-zone-a",
                    "name": "Zone A - Places handicapées",
                    "type": "rtsp",
                    "url": "rtsp://192.168.1.101:554/stream",
                    "location": "Zone A",
                    "fps": 10.0,
                    "priority": 2,
                    "enabled": True,
                    "tags": ["parking", "zone_a", "disabled"]
                },
                {
                    "id": "security-office",
                    "name": "Bureau de sécurité",
                    "type": "usb",
                    "url": "0",
                    "location": "Bureau sécurité",
                    "fps": 20.0,
                    "priority": 3,
                    "enabled": True,
                    "tags": ["indoor", "security", "office"]
                }
            ]
        }
        
        # Créer aussi le fichier de configuration principal
        main_config_content = """version: '2.0.0'
system:
  environment: development
  log_level: INFO
  log_file: ./logs/system.log
  max_log_size_mb: 100
  log_backup_count: 5
  storage_path: ./storage
  database_path: ./storage/database/supervision.db
  backup_interval: 3600
  api_enabled: true
  api_host: 0.0.0.0
  api_port: 5000
  cors_origins:
  - http://localhost:3000
  - http://localhost:5000
  max_workers: 4
  thread_pool_size: 8

detection:
  model_type: yolov8
  model_path: models/yolov8n.pt
  confidence_threshold: 0.25
  iou_threshold: 0.45
  frame_skip: 2
  min_contour_area: 700
  resize_width: 640
  resize_height: 360
  use_gpu: false
  gpu_id: 0
  target_classes:
  - 0
  safety_check_enabled: true
  safety_vest_class: -1
  safety_vest_color_hsv:
  - - [20, 100, 100]
    - [30, 255, 255]
  - - [0, 100, 100]
    - [10, 255, 255]

parking:
  zones: []
  max_capacity: 100
  alert_threshold: 0.8
  tracking_enabled: true
  max_track_age: 30
  min_track_hits: 3

video:
  codec: mp4v
  output_fps: 20.0
  buffer_size: 512
  max_retries: 3
  reconnect_delay: 5
  timeout: 30
  quality: 85
  recording_enabled: true
  recording_duration: 600
  snapshot_on_alert: true

alerts:
  email_enabled: false
  smtp_server: smtp.gmail.com
  smtp_port: 587
  sender_email: ''
  sender_password: ''
  recipients: []
  webhook_enabled: false
  webhook_url: ''
  log_enabled: true
  log_file: ./logs/alerts.log
  cooldown_period: 30

ai:
  gemini_enabled: false
  gemini_api_key: ''
  gemini_model: gemini-pro-vision
  gemini_temperature: 0.4
  gemini_max_tokens: 4096
"""
        
        # Sauvegarder les configurations
        cameras_file = CONFIG_DIR / "cameras_example.json"
        main_config_file = CONFIG_DIR / "config.yaml"
        
        with open(cameras_file, 'w', encoding='utf-8') as f:
            json.dump(example_cameras_config, f, indent=2, ensure_ascii=False)
        
        with open(main_config_file, 'w', encoding='utf-8') as f:
            f.write(main_config_content)
        
        print(f"✅ Exemple de configuration des caméras généré: {cameras_file}")
        print(f"✅ Configuration principale générée: {main_config_file}")
    
    # Exporter la configuration
    elif args.export:
        output_file = Path(args.export)
        if manager.export_config(output_file):
            print(f"✅ Configuration exportée avec succès")
    
    # Importer la configuration
    elif args.import_file:
        input_file = Path(args.import_file)
        if input_file.exists():
            if manager.import_config(input_file):
                manager.save_config()
        else:
            print(f"❌ Fichier non trouvé: {input_file}")
    
    # Aucun argument - afficher l'aide
    else:
        parser.print_help()
        
        # Afficher les informations de base
        print(f"\n{'='*60}")
        print("📊 INFORMATIONS SYSTÈME")
        print(f"{'='*60}")
        print(f"Configuration: {CAMERAS_CONFIG_FILE.absolute()}")
        
        cameras = manager.list_cameras()
        enabled = manager.get_enabled_cameras()
        
        print(f"Caméras configurées: {len(cameras)}")
        print(f"Caméras activées: {len(enabled)}")
        
        if cameras:
            # Caméras récemment testées
            recent_tests = [c for c in cameras if c.get('last_tested')]
            if recent_tests:
                print(f"Caméras récemment testées: {len(recent_tests)}")
                
                online = sum(1 for c in recent_tests if c.get('status') == 'online')
                offline = len(recent_tests) - online
                
                print(f"  En ligne: {online}")
                print(f"  Hors ligne: {offline}")

# -------------------------------------------------------------------
# Point d'entrée
# -------------------------------------------------------------------

if __name__ == "__main__":
    print(f"""
    ╔══════════════════════════════════════════════════════════╗
    ║          SETUP CAMERAS - Configuration des caméras       ║
    ║                   Version 1.0.0                          ║
    ╚══════════════════════════════════════════════════════════╝
    """)
    
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n👋 Arrêt demandé par l'utilisateur")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ ERREUR: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)