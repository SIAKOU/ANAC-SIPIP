# Package: parking




"""
Parking Package - Gestion intelligente du parking
==============================================

Contient les composants pour :
- Supervision des zones de parking
- Détection et suivi des véhicules
- Calcul d'occupation
- Gestion des places
- Statistiques et rapports
"""

from .parking_supervisor import ParkingSupervisor
from .vehicle_detector import VehicleDetector
from .occupancy_tracker import OccupancyTracker
from .zone_manager import ZoneManager
from .statistics import ParkingStatistics

# Exposition des API
__all__ = [
    'ParkingSupervisor',
    'VehicleDetector',
    'OccupancyTracker',
    'ZoneManager',
    'ParkingStatistics',
]

# Version du module parking
__version__ = "1.0.0"

# Classes d'exception
class ParkingError(Exception):
    """Exception de base pour les erreurs de parking"""
    pass

class ZoneError(ParkingError):
    """Erreur de gestion des zones"""
    pass

class OccupancyError(ParkingError):
    """Erreur de calcul d'occupation"""
    pass

# Types de zones
class ZoneType:
    """Types de zones de parking"""
    REGULAR = "regular"       # Place standard
    DISABLED = "disabled"     # Place handicapée
    RESERVED = "reserved"     # Place réservée
    ELECTRIC = "electric"     # Borne électrique
    LOADING = "loading"       # Zone de chargement
    EMERGENCY = "emergency"   # Zone d'urgence

# Types de véhicules
class VehicleType:
    """Types de véhicules"""
    CAR = "car"              # Voiture
    MOTORCYCLE = "motorcycle" # Moto
    TRUCK = "truck"          # Camion
    BUS = "bus"              # Bus
    BICYCLE = "bicycle"      # Vélo
    OTHER = "other"          # Autre

# Fonctions utilitaires exportées
def create_parking_zone(
    zone_id: str,
    zone_type: str = ZoneType.REGULAR,
    polygon: list = None,
    capacity: int = 1,
    metadata: dict = None
) -> dict:
    """
    Crée une configuration de zone de parking
    
    Args:
        zone_id: Identifiant unique de la zone
        zone_type: Type de zone
        polygon: Liste de points [[x1,y1], [x2,y2], ...]
        capacity: Capacité en véhicules
        metadata: Métadonnées supplémentaires
        
    Returns:
        Configuration de la zone
    """
    if polygon is None:
        polygon = [[0, 0], [100, 0], [100, 100], [0, 100]]
    
    if metadata is None:
        metadata = {}
    
    return {
        'id': zone_id,
        'type': zone_type,
        'polygon': polygon,
        'capacity': capacity,
        'metadata': metadata,
        'occupied': 0,
        'available': capacity
    }

def calculate_parking_metrics(zones: list) -> dict:
    """
    Calcule les métriques de parking
    
    Args:
        zones: Liste des zones de parking
        
    Returns:
        Dictionnaire de métriques
    """
    total_capacity = sum(zone.get('capacity', 0) for zone in zones)
    total_occupied = sum(zone.get('occupied', 0) for zone in zones)
    total_available = total_capacity - total_occupied
    
    # Par type de zone
    by_type = {}
    for zone in zones:
        zone_type = zone.get('type', 'unknown')
        if zone_type not in by_type:
            by_type[zone_type] = {
                'capacity': 0,
                'occupied': 0,
                'available': 0
            }
        
        by_type[zone_type]['capacity'] += zone.get('capacity', 0)
        by_type[zone_type]['occupied'] += zone.get('occupied', 0)
        by_type[zone_type]['available'] += zone.get('available', 0)
    
    return {
        'total': {
            'capacity': total_capacity,
            'occupied': total_occupied,
            'available': total_available,
            'occupancy_rate': total_occupied / total_capacity if total_capacity > 0 else 0
        },
        'by_type': by_type,
        'timestamp': time.time()
    }

def draw_parking_zones(image, zones, draw_ids=True):
    """
    Dessine les zones de parking sur une image
    
    Args:
        image: Image numpy array
        zones: Liste des zones de parking
        draw_ids: Afficher les IDs des zones
        
    Returns:
        Image avec zones dessinées
    """
    import cv2
    import numpy as np
    
    result = image.copy()
    
    # Couleurs par type de zone
    colors = {
        ZoneType.REGULAR: (0, 255, 0),     # Vert
        ZoneType.DISABLED: (255, 0, 0),    # Bleu
        ZoneType.RESERVED: (0, 0, 255),    # Rouge
        ZoneType.ELECTRIC: (255, 255, 0),  # Cyan
        ZoneType.LOADING: (255, 0, 255),   # Magenta
        ZoneType.EMERGENCY: (0, 165, 255), # Orange
    }
    
    for zone in zones:
        zone_type = zone.get('type', ZoneType.REGULAR)
        polygon = zone.get('polygon', [])
        occupied = zone.get('occupied', 0)
        capacity = zone.get('capacity', 1)
        
        if len(polygon) < 3:
            continue
        
        # Convertir en array numpy
        pts = np.array(polygon, np.int32)
        pts = pts.reshape((-1, 1, 2))
        
        # Couleur selon occupation
        color = colors.get(zone_type, (128, 128, 128))
        
        if occupied >= capacity:
            # Zone pleine
            color = (0, 0, 255)  # Rouge
        elif occupied > 0:
            # Zone partiellement occupée
            color = (0, 255, 255)  # Jaune
        
        # Dessiner le polygone
        cv2.polylines(result, [pts], True, color, 2)
        
        # Remplir avec transparence
        overlay = result.copy()
        cv2.fillPoly(overlay, [pts], color)
        cv2.addWeighted(overlay, 0.3, result, 0.7, 0, result)
        
        # Ajouter l'ID et l'occupation
        if draw_ids:
            # Centre de la zone
            x_coords = [p[0] for p in polygon]
            y_coords = [p[1] for p in polygon]
            center_x = int(sum(x_coords) / len(x_coords))
            center_y = int(sum(y_coords) / len(y_coords))
            
            text = f"{zone.get('id', '')}: {occupied}/{capacity}"
            cv2.putText(
                result, text,
                (center_x - 40, center_y),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5, (255, 255, 255), 2
            )
    
    return result

# Initialisation
import time

def init_parking_module():
    """
    Initialise le module parking
    
    Returns:
        Informations d'initialisation
    """
    return {
        'module': 'parking',
        'version': __version__,
        'zone_types': [ZoneType.REGULAR, ZoneType.DISABLED, ZoneType.RESERVED,
                      ZoneType.ELECTRIC, ZoneType.LOADING, ZoneType.EMERGENCY],
        'vehicle_types': [VehicleType.CAR, VehicleType.MOTORCYCLE, VehicleType.TRUCK,
                         VehicleType.BUS, VehicleType.BICYCLE, VehicleType.OTHER],
        'initialized': True
    }
