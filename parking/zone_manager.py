"""
Zone Manager - Gestionnaire de zones de parking
============================================

Gère les zones de parking définies dans la configuration.
"""

from typing import Dict, List, Optional, Any


class ZoneManager:
    """
    Gestionnaire de zones de parking
    """
    
    def __init__(self, config: Optional[Dict] = None):
        """
        Initialise le gestionnaire de zones
        
        Args:
            config: Configuration des zones
        """
        self.config = config or {}
        self.zones = {}
        self.logger = None
        
    def load_zones(self, zones_config: List[Dict]) -> bool:
        """
        Charge la configuration des zones
        
        Args:
            zones_config: Liste des configurations de zones
            
        Returns:
            True si le chargement a réussi
        """
        try:
            for zone_data in zones_config:
                zone_id = zone_data.get('id')
                if zone_id:
                    self.zones[zone_id] = zone_data
            return True
        except Exception as e:
            if self.logger:
                self.logger.error(f"Erreur lors du chargement des zones: {e}")
            return False
    
    def get_zone(self, zone_id: str) -> Optional[Dict]:
        """
        Récupère une zone par son ID
        
        Args:
            zone_id: ID de la zone
            
        Returns:
            Configuration de la zone ou None si non trouvée
        """
        return self.zones.get(zone_id)
    
    def get_all_zones(self) -> Dict:
        """
        Récupère toutes les zones
        
        Returns:
            Dictionnaire de toutes les zones
        """
        return self.zones.copy()
    
    def update_zone_occupancy(self, zone_id: str, occupied: int) -> bool:
        """
        Met à jour l'occupation d'une zone
        
        Args:
            zone_id: ID de la zone
            occupied: Nombre de véhicules occupés
            
        Returns:
            True si la mise à jour a réussi
        """
        if zone_id in self.zones:
            self.zones[zone_id]['occupied'] = occupied
            self.zones[zone_id]['available'] = max(0, self.zones[zone_id].get('capacity', 1) - occupied)
            return True
        return False


# Singleton instance for easy access
zone_manager = ZoneManager()