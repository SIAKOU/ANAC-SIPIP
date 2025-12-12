"""
analyzer.py - Analyseur_video pour la supervision
==============================================

Analyse comportementale et statistiques :
- Densite de personnes
- Mouvements anormaux
- Zones a risque
- Statistiques temporelles
"""

import numpy as np
from typing import List, Dict, Any, Optional, Tuple
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import time
import math

@dataclass
class ZoneStats:
    """Statistiques pour une zone"""
    zone_id: str
    name: str
    occupancy_history: deque = field(default_factory=lambda: deque(maxlen=1000))
    entry_count: int = 0
    exit_count: int = 0
    peak_occupancy: int = 0
    avg_occupancy: float = 0.0


@dataclass
class BehaviorAnalysis:
    """Analyse comportementale"""
    person_id: int
    zone_entries: Dict[str, int] = field(default_factory=dict)
    停留_time: Dict[str, float] = field(default_factory=dict)
    movement_patterns: List[Tuple[float, float]] = field(default_factory=list)
    anomaly_score: float = 0.0


class VideoAnalyzer:
    """Analyseur-video principal"""
    
    def __init__(self, zones_config: Optional[List[Dict[str, Any]]] = None):
        """
        Initialise l'analyseur
        
        Args:
            zones_config: Configuration des zones a analyser
        """
        self.zones_config = zones_config or []
        self.zone_stats: Dict[str, ZoneStats] = {}
        self.behavior_analyses: Dict[int, BehaviorAnalysis] = {}
        self.trajectory_history: Dict[int, deque] = {}
        self.detection_history: deque = deque(maxlen=10000)
        
        # Initialiser les zones
        for zone in self.zones_config:
            zone_id = zone.get('id', f"zone_{len(self.zone_stats)}")
            self.zone_stats[zone_id] = ZoneStats(
                zone_id=zone_id,
                name=zone.get('name', zone_id)
            )
        
        # Statistiques globales
        self.global_stats = {
            'total_people_detected': 0,
            'peak_hourly_count': 0,
            'avg_daily_count': 0,
            'anomaly_events': 0
        }
    
    def analyze_frame(self, 
                     detections: List[Dict[str, Any]], 
                     timestamp: Optional[float] = None) -> Dict[str, Any]:
        """
        Analyse une frame de detections
        
        Args:
            detections: Liste de detections avec positions
            timestamp: Timestamp de la frame
            
        Returns:
            Resultats d'analyse
        """
        if timestamp is None:
            timestamp = time.time()
        
        # Stocker les detections
        self.detection_history.append({
            'timestamp': timestamp,
            'detections': detections
        })
        
        # Mettre a jour les statistiques globales
        person_count = sum(1 for det in detections 
                          if det.get('class_name') == 'person')
        self.global_stats['total_people_detected'] += person_count
        
        # Analyser les zones
        zone_analysis = self._analyze_zones(detections, timestamp)
        
        # Analyser les comportements
        behavior_analysis = self._analyze_behaviors(detections, timestamp)
        
        # Detecter les anomalies
        anomalies = self._detect_anomalies(detections, timestamp)
        
        return {
            'timestamp': timestamp,
            'person_count': person_count,
            'zone_analysis': zone_analysis,
            'behavior_analysis': behavior_analysis,
            'anomalies': anomalies,
            'global_stats': self.global_stats.copy()
        }
    
    def _analyze_zones(self, 
                      detections: List[Dict[str, Any]], 
                      timestamp: float) -> Dict[str, Any]:
        """Analyse l'occupation des zones"""
        zone_occupancy = defaultdict(int)
        
        # Compter les personnes dans chaque zone
        for det in detections:
            if det.get('class_name') != 'person':
                continue
                
            det_center = self._get_bbox_center(det.get('bbox', [0, 0, 0, 0]))
            
            for zone in self.zones_config:
                zone_id = zone.get('id')
                if not zone_id:
                    continue
                    
                if self._point_in_zone(det_center, zone):
                    zone_occupancy[zone_id] += 1
        
        # Mettre a jour les statistiques des zones
        for zone_id, count in zone_occupancy.items():
            if zone_id in self.zone_stats:
                stats = self.zone_stats[zone_id]
                stats.occupancy_history.append((timestamp, count))
                
                # Mettre a jour les maxima
                stats.peak_occupancy = max(stats.peak_occupancy, count)
                
                # Calculer la moyenne
                if stats.occupancy_history:
                    occupancies = [occ[1] for occ in stats.occupancy_history]
                    stats.avg_occupancy = sum(occupancies) / len(occupancies)
        
        return dict(zone_occupancy)
    
    def _analyze_behaviors(self, 
                          detections: List[Dict[str, Any]], 
                          timestamp: float) -> List[Dict[str, Any]]:
        """Analyse les comportements individuels"""
        behaviors = []
        
        for det in detections:
            if det.get('class_name') != 'person' or 'track_id' not in det:
                continue
                
            track_id = det['track_id']
            if track_id is None:
                continue
            
            # Initialiser l'analyse si necessaire
            if track_id not in self.behavior_analyses:
                self.behavior_analyses[track_id] = BehaviorAnalysis(person_id=track_id)
                self.trajectory_history[track_id] = deque(maxlen=100)
            
            analysis = self.behavior_analyses[track_id]
            
            # Mettre a jour la trajectoire
            bbox = det.get('bbox', [0, 0, 0, 0])
            center = self._get_bbox_center(bbox)
            self.trajectory_history[track_id].append((timestamp, center))
            analysis.movement_patterns.append(center)
            
            # Analyser les zones
            for zone in self.zones_config:
                zone_id = zone.get('id')
                if not zone_id:
                    continue
                    
                if self._point_in_zone(center, zone):
                    analysis.zone_entries[zone_id] = analysis.zone_entries.get(zone_id, 0) + 1
            
            # Calculer le score d'anomalie
            analysis.anomaly_score = self._calculate_anomaly_score(track_id)
            
            behaviors.append({
                'person_id': track_id,
                'position': center,
                'anomaly_score': analysis.anomaly_score,
                'zones_visited': list(analysis.zone_entries.keys())
            })
        
        return behaviors
    
    def _detect_anomalies(self, 
                         detections: List[Dict[str, Any]], 
                         timestamp: float) -> List[Dict[str, Any]]:
        """Detecte les comportements anormaux"""
        anomalies = []
        
        # Densite anormale
        person_count = sum(1 for det in detections 
                          if det.get('class_name') == 'person')
        
        if person_count > 20:  # Seuil arbitraire
            anomalies.append({
                'type': 'high_density',
                'severity': 'medium',
                'description': f'Densite elevee: {person_count} personnes detectees',
                'timestamp': timestamp
            })
        
        # Mouvements suspects
        for det in detections:
            if (det.get('class_name') == 'person' and 
                'track_id' in det and det['track_id'] is not None):
                
                track_id = det['track_id']
                if (track_id in self.behavior_analyses and 
                    self.behavior_analyses[track_id].anomaly_score > 0.7):
                    
                    anomalies.append({
                        'type': 'suspicious_behavior',
                        'severity': 'high',
                        'description': f'Comportement suspect detecte pour la personne {track_id}',
                        'person_id': track_id,
                        'score': self.behavior_analyses[track_id].anomaly_score,
                        'timestamp': timestamp
                    })
        
        # Mettre a jour le compteur d'anomalies
        self.global_stats['anomaly_events'] += len(anomalies)
        
        return anomalies
    
    def _point_in_zone(self, point: Tuple[float, float], zone: Dict[str, Any]) -> bool:
        """Verifie si un point est dans une zone"""
        zone_type = zone.get('type', 'rectangle')
        
        if zone_type == 'rectangle':
            x, y = point
            rect = zone.get('rectangle', [0, 0, 100, 100])
            return (rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3])
        
        elif zone_type == 'polygon':
            polygon = zone.get('points', [])
            return self._point_in_polygon(point, polygon)
        
        return False
    
    def _point_in_polygon(self, point: Tuple[float, float], polygon: List[List[float]]) -> bool:
        """Algorithme point-in-polygon (ray casting)"""
        x, y = point
        n = len(polygon)
        inside = False
        
        p1x, p1y = polygon[0]
        for i in range(1, n + 1):
            p2x, p2y = polygon[i % n]
            if y > min(p1y, p2y):
                if y <= max(p1y, p2y):
                    if x <= max(p1x, p2x):
                        if p1y != p2y:
                            xinters = (y - p1y) * (p2x - p1x) / (p2y - p1y) + p1x
                        if p1x == p2x or x <= xinters:
                            inside = not inside
            p1x, p1y = p2x, p2y
        
        return inside
    
    def _get_bbox_center(self, bbox: List[float]) -> Tuple[float, float]:
        """Calcule le centre d'une bounding box"""
        if len(bbox) >= 4:
            return ((bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2)
        return (0, 0)
    
    def _calculate_anomaly_score(self, track_id: int) -> float:
        """Calcule un score d'anomalie pour une trajectoire"""
        if track_id not in self.trajectory_history:
            return 0.0
        
        trajectory = self.trajectory_history[track_id]
        if len(trajectory) < 5:
            return 0.0
        
        # Calculer la regularite du mouvement
        speeds = []
        directions = []
        
        for i in range(1, len(trajectory)):
            t1, pos1 = trajectory[i-1]
            t2, pos2 = trajectory[i]
            
            dt = t2 - t1
            if dt <= 0:
                continue
                
            # Vitesse
            dx = pos2[0] - pos1[0]
            dy = pos2[1] - pos1[1]
            distance = math.sqrt(dx*dx + dy*dy)
            speed = distance / dt
            speeds.append(speed)
            
            # Direction
            if distance > 0:
                direction = math.atan2(dy, dx)
                directions.append(direction)
        
        if not speeds:
            return 0.0
        
        # Score base sur la variabilite
        avg_speed = sum(speeds) / len(speeds)
        speed_variance = sum((s - avg_speed)**2 for s in speeds) / len(speeds)
        
        # Normaliser le score (0-1)
        anomaly_score = min(1.0, speed_variance / 1000.0)
        
        return anomaly_score
    
    def get_zone_statistics(self, hours: int = 24) -> Dict[str, Any]:
        """Retourne les statistiques des zones sur une periode"""
        cutoff_time = time.time() - (hours * 3600)
        
        stats = {}
        for zone_id, zone_stat in self.zone_stats.items():
            # Filtrer l'historique
            recent_occupancy = [
                occ for occ in zone_stat.occupancy_history 
                if occ[0] >= cutoff_time
            ]
            
            if recent_occupancy:
                occupancies = [occ[1] for occ in recent_occupancy]
                stats[zone_id] = {
                    'current_occupancy': occupancies[-1] if occupancies else 0,
                    'peak_occupancy': max(occupancies),
                    'avg_occupancy': sum(occupancies) / len(occupancies),
                    'total_entries': zone_stat.entry_count,
                    'total_exits': zone_stat.exit_count
                }
            else:
                stats[zone_id] = {
                    'current_occupancy': 0,
                    'peak_occupancy': 0,
                    'avg_occupancy': 0,
                    'total_entries': 0,
                    'total_exits': 0
                }
        
        return stats
    
    def get_behavior_report(self) -> Dict[str, Any]:
        """Genere un rapport comportemental detaille"""
        report = {
            'total_tracked_persons': len(self.behavior_analyses),
            'anomaly_scores': {},
            'zone_visits': {},
            'movement_patterns': {}
        }
        
        for person_id, analysis in self.behavior_analyses.items():
            report['anomaly_scores'][person_id] = analysis.anomaly_score
            report['zone_visits'][person_id] = analysis.zone_entries
            
            # Resume des mouvements
            if analysis.movement_patterns:
                report['movement_patterns'][person_id] = {
                    'total_positions': len(analysis.movement_patterns),
                    'first_position': analysis.movement_patterns[0],
                    'last_position': analysis.movement_patterns[-1]
                }
        
        return report
    
    def reset_analytics(self):
        """Reinitialise toutes les analyses"""
        self.zone_stats.clear()
        self.behavior_analyses.clear()
        self.trajectory_history.clear()
        self.detection_history.clear()
        
        # Reinitialiser les statistiques globales
        self.global_stats = {
            'total_people_detected': 0,
            'peak_hourly_count': 0,
            'avg_daily_count': 0,
            'anomaly_events': 0
        }
        
        # Reinitialiser les zones
        for zone in self.zones_config:
            zone_id = zone.get('id', f"zone_{len(self.zone_stats)}")
            self.zone_stats[zone_id] = ZoneStats(
                zone_id=zone_id,
                name=zone.get('name', zone_id)
            )

# Test et demonstration
def test_analyzer():
    """Test de l'analyseur"""
    print("🧪 TEST DE L'ANALYSEUR VIDEO")
    print("=" * 50)
    
    # Configuration des zones
    zones = [
        {
            'id': 'zone1',
            'name': 'Entree principale',
            'type': 'rectangle',
            'rectangle': [0, 0, 300, 200]
        },
        {
            'id': 'zone2',
            'name': 'Zone de stockage',
            'type': 'polygon',
            'points': [[400, 100], [600, 100], [600, 300], [400, 300]]
        }
    ]
    
    # Creer l'analyseur
    analyzer = VideoAnalyzer(zones_config=zones)
    
    # Simuler quelques frames
    test_detections = [
        {
            'bbox': [50, 50, 150, 150],
            'class_name': 'person',
            'track_id': 1,
            'confidence': 0.9
        },
        {
            'bbox': [450, 150, 550, 250],
            'class_name': 'person',
            'track_id': 2,
            'confidence': 0.8
        }
    ]
    
    # Analyser une frame
    result = analyzer.analyze_frame(test_detections)
    
    print(f"Personnes detectees: {result['person_count']}")
    print(f"Occupation des zones: {result['zone_analysis']}")
    print(f"Anomalies detectees: {len(result['anomalies'])}")
    
    # Statistiques des zones
    zone_stats = analyzer.get_zone_statistics()
    print(f"\nStatistiques des zones: {zone_stats}")
    
    # Rapport comportemental
    behavior_report = analyzer.get_behavior_report()
    print(f"Analyses comportementales: {len(behavior_report['anomaly_scores'])} personnes")
    
    print("\n✅ Test termine")

if __name__ == "__main__":
    test_analyzer()