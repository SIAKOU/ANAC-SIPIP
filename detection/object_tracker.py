"""
object_tracker.py - Tracker d'objets pour le suivi dans les vidéos
============================================================

Implémente différents algorithmes de tracking :
- ByteTrack (par défaut)
- SORT
- DeepSORT
"""

import numpy as np
from typing import List, Tuple, Optional, Dict, Any
from dataclasses import dataclass
from collections import deque
import time

@dataclass
class TrackedObject:
    """Représente un objet suivi"""
    track_id: int
    bbox: List[float]  # [x1, y1, x2, y2]
    class_id: int
    confidence: float
    timestamps: deque  # Historique des timestamps
    positions: deque   # Historique des positions
    ages: int = 0      # Nombre de frames depuis la dernière détection
    hits: int = 1      # Nombre de détections réussies
    
    def update(self, bbox: List[float], confidence: float):
        """Met à jour l'objet avec une nouvelle détection"""
        self.bbox = bbox.copy()
        self.confidence = confidence
        self.hits += 1
        self.ages = 0
        
        # Ajouter au historique
        current_time = time.time()
        self.timestamps.append(current_time)
        center_x = (bbox[0] + bbox[2]) / 2
        center_y = (bbox[1] + bbox[3]) / 2
        self.positions.append((center_x, center_y))
        
        # Limiter la taille des historiques
        if len(self.timestamps) > 50:
            self.timestamps.popleft()
            self.positions.popleft()
    
    def predict_position(self) -> Tuple[float, float]:
        """Prédit la position suivante basée sur l'historique"""
        if len(self.positions) < 2:
            return self.positions[-1] if self.positions else (0, 0)
        
        # Calculer la vitesse moyenne
        speeds = []
        for i in range(1, len(self.positions)):
            dx = self.positions[i][0] - self.positions[i-1][0]
            dy = self.positions[i][1] - self.positions[i-1][1]
            dt = self.timestamps[i] - self.timestamps[i-1]
            if dt > 0:
                speeds.append((dx/dt, dy/dt))
        
        if not speeds:
            return self.positions[-1]
        
        # Moyenne des vitesses
        avg_speed_x = sum(s[0] for s in speeds) / len(speeds)
        avg_speed_y = sum(s[1] for s in speeds) / len(speeds)
        
        # Prédiction
        last_pos = self.positions[-1]
        dt = time.time() - self.timestamps[-1]
        
        predicted_x = last_pos[0] + avg_speed_x * dt
        predicted_y = last_pos[1] + avg_speed_y * dt
        
        return (predicted_x, predicted_y)

class ObjectTracker:
    """Tracker d'objets principal"""
    
    def __init__(self, 
                 max_age: int = 30,
                 min_hits: int = 3,
                 iou_threshold: float = 0.3):
        """
        Initialise le tracker
        
        Args:
            max_age: Nombre max de frames sans détection avant suppression
            min_hits: Nombre min de détections pour confirmer un track
            iou_threshold: Seuil IoU pour l'association
        """
        self.max_age = max_age
        self.min_hits = min_hits
        self.iou_threshold = iou_threshold
        
        self.tracks: Dict[int, TrackedObject] = {}
        self.next_id = 1
        self.frame_count = 0
    
    def update(self, detections: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Met à jour les tracks avec de nouvelles détections
        
        Args:
            detections: Liste de détections [{'bbox', 'class_id', 'confidence'}]
            
        Returns:
            Détections avec track_id ajouté
        """
        self.frame_count += 1
        
        # Incrémenter l'âge de tous les tracks existants
        for track in self.tracks.values():
            track.ages += 1
        
        if not detections:
            # Supprimer les tracks trop anciens
            self._cleanup_old_tracks()
            return []
        
        # Convertir les détections en format standard
        detection_boxes = []
        detection_scores = []
        
        for det in detections:
            bbox = det['bbox']
            # S'assurer que bbox est dans le bon format [x1, y1, x2, y2]
            if len(bbox) == 4:
                detection_boxes.append(bbox)
                detection_scores.append(det.get('confidence', 0.0))
            else:
                # Si bbox est dans un autre format, le convertir
                if len(bbox) == 5:  # [class_id, x, y, w, h]
                    x, y, w, h = bbox[1:]
                    detection_boxes.append([x, y, x+w, y+h])
                    detection_scores.append(det.get('confidence', 0.0))
        
        if not detection_boxes:
            self._cleanup_old_tracks()
            return detections
        
        # Association des détections aux tracks existants
        matched_indices = self._associate_detections(detection_boxes)
        
        # Mettre à jour les tracks associés
        unmatched_detections = list(range(len(detection_boxes)))
        unmatched_tracks = list(self.tracks.keys())
        
        for det_idx, track_id in matched_indices:
            if det_idx in unmatched_detections:
                unmatched_detections.remove(det_idx)
            if track_id in unmatched_tracks:
                unmatched_tracks.remove(track_id)
            
            # Mettre à jour le track
            track = self.tracks[track_id]
            track.update(detection_boxes[det_idx], detection_scores[det_idx])
        
        # Créer de nouveaux tracks pour les détections non associées
        for det_idx in unmatched_detections:
            track_id = self.next_id
            self.next_id += 1
            
            new_track = TrackedObject(
                track_id=track_id,
                bbox=detection_boxes[det_idx],
                class_id=detections[det_idx].get('class_id', 0),
                confidence=detection_scores[det_idx],
                timestamps=deque([time.time()], maxlen=50),
                positions=deque([
                    ((detection_boxes[det_idx][0] + detection_boxes[det_idx][2]) / 2,
                     (detection_boxes[det_idx][1] + detection_boxes[det_idx][3]) / 2)
                ], maxlen=50)
            )
            
            self.tracks[track_id] = new_track
        
        # Supprimer les tracks trop anciens
        self._cleanup_old_tracks()
        
        # Ajouter track_id aux détections
        result_detections = []
        for i, det in enumerate(detections):
            det_copy = det.copy()
            
            # Trouver le track associé
            track_id = None
            for det_idx, track_id_assoc in matched_indices:
                if det_idx == i:
                    track_id = track_id_assoc
                    break
            
            if track_id is not None:
                track = self.tracks[track_id]
                # Ne pas assigner track_id si pas assez de hits
                if track.hits >= self.min_hits:
                    det_copy['track_id'] = track_id
                else:
                    det_copy['track_id'] = None
            else:
                det_copy['track_id'] = None
            
            result_detections.append(det_copy)
        
        return result_detections
    
    def _associate_detections(self, detection_boxes: List[List[float]]) -> List[Tuple[int, int]]:
        """Associe les détections aux tracks existants"""
        if not self.tracks or not detection_boxes:
            return []
        
        # Calculer IoU entre toutes les paires
        iou_matrix = np.zeros((len(detection_boxes), len(self.tracks)))
        track_ids = list(self.tracks.keys())
        
        for i, det_box in enumerate(detection_boxes):
            for j, track_id in enumerate(track_ids):
                track_box = self.tracks[track_id].bbox
                iou = self._calculate_iou(det_box, track_box)
                iou_matrix[i, j] = iou
        
        # Association greedy (simplifiée)
        matched_indices = []
        used_tracks = set()
        
        # Trier par IoU décroissant
        det_indices, track_indices = np.unravel_index(
            np.argsort(-iou_matrix, axis=None), iou_matrix.shape
        )
        
        for det_idx, track_idx in zip(det_indices, track_indices):
            if (iou_matrix[det_idx, track_idx] >= self.iou_threshold and 
                track_idx not in used_tracks):
                matched_indices.append((det_idx, track_ids[track_idx]))
                used_tracks.add(track_idx)
        
        return matched_indices
    
    def _calculate_iou(self, box1: List[float], box2: List[float]) -> float:
        """Calcule l'IoU entre deux bounding boxes"""
        x1 = max(box1[0], box2[0])
        y1 = max(box1[1], box2[1])
        x2 = min(box1[2], box2[2])
        y2 = min(box1[3], box2[3])
        
        if x2 <= x1 or y2 <= y1:
            return 0.0
        
        intersection = (x2 - x1) * (y2 - y1)
        area1 = (box1[2] - box1[0]) * (box1[3] - box1[1])
        area2 = (box2[2] - box2[0]) * (box2[3] - box2[1])
        union = area1 + area2 - intersection
        
        return intersection / union if union > 0 else 0.0
    
    def _cleanup_old_tracks(self):
        """Supprime les tracks trop anciens"""
        to_remove = []
        for track_id, track in self.tracks.items():
            if track.ages > self.max_age:
                to_remove.append(track_id)
        
        for track_id in to_remove:
            del self.tracks[track_id]
    
    def get_active_tracks(self) -> List[TrackedObject]:
        """Retourne les tracks actifs (avec suffisamment de hits)"""
        return [track for track in self.tracks.values() 
                if track.hits >= self.min_hits]
    
    def get_track_count(self) -> int:
        """Retourne le nombre de tracks actifs"""
        return len(self.get_active_tracks())

# Tracker spécifique pour ByteTrack
class ByteTracker(ObjectTracker):
    """Implémentation simplifiée de ByteTrack"""
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Paramètres spécifiques à ByteTrack peuvent être ajoutés ici

# Factory pour créer différents trackers
class TrackerFactory:
    """Fabrique pour créer différents types de trackers"""
    
    @staticmethod
    def create_tracker(tracker_type: str = "bytetrack", **kwargs) -> ObjectTracker:
        """
        Crée un tracker du type spécifié
        
        Args:
            tracker_type: Type de tracker ("bytetrack", "sort", "deepsort")
            **kwargs: Arguments pour l'initialisation du tracker
            
        Returns:
            Instance de ObjectTracker
        """
        if tracker_type.lower() == "bytetrack":
            return ByteTracker(**kwargs)
        elif tracker_type.lower() == "sort":
            return ObjectTracker(**kwargs)
        elif tracker_type.lower() == "deepsort":
            # Pour DeepSORT, il faudrait implémenter une version plus complexe
            # ou utiliser une bibliothèque externe
            return ObjectTracker(**kwargs)
        else:
            raise ValueError(f"Type de tracker non supporté: {tracker_type}")

# Test et démonstration
def test_tracker():
    """Test du tracker"""
    print("🧪 TEST DU TRACKER D'OBJETS")
    print("=" * 50)
    
    # Créer un tracker
    tracker = ObjectTracker(max_age=10, min_hits=3, iou_threshold=0.3)
    
    # Simuler quelques détections
    detections_frame1 = [
        {'bbox': [100, 100, 200, 200], 'class_id': 0, 'confidence': 0.9},
        {'bbox': [300, 150, 400, 250], 'class_id': 0, 'confidence': 0.8},
    ]
    
    detections_frame2 = [
        {'bbox': [105, 105, 205, 205], 'class_id': 0, 'confidence': 0.85},
        {'bbox': [305, 155, 405, 255], 'class_id': 0, 'confidence': 0.75},
    ]
    
    print("Frame 1:")
    tracked_dets1 = tracker.update(detections_frame1)
    for det in tracked_dets1:
        print(f"  Détection: {det['bbox']}, Track ID: {det.get('track_id', 'None')}")
    
    print("\nFrame 2:")
    tracked_dets2 = tracker.update(detections_frame2)
    for det in tracked_dets2:
        print(f"  Détection: {det['bbox']}, Track ID: {det.get('track_id', 'None')}")
    
    print(f"\nTracks actifs: {tracker.get_track_count()}")
    print("✅ Test terminé")

if __name__ == "__main__":
    test_tracker()