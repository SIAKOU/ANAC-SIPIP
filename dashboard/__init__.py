"""
Dashboard Package - Interface web et API
======================================

Contient les composants pour :
- Interface web de supervision
- API REST pour l'intégration
- WebSocket pour le temps réel
- Gestion des utilisateurs
"""

# Exposition des API
__all__ = []

# Version du module dashboard
__version__ = "1.0.0"

# Classes d'exception
class DashboardError(Exception):
    """Exception de base pour les erreurs dashboard"""
    pass

class APIAuthError(DashboardError):
    """Erreur d'authentification API"""
    pass

class WebSocketError(DashboardError):
    """Erreur WebSocket"""
    pass

# Routes API principales
API_ENDPOINTS = {
    'system': {
        'status': '/api/system/status',
        'health': '/api/system/health',
        'metrics': '/api/system/metrics',
        'config': '/api/system/config',
    },
    'cameras': {
        'list': '/api/cameras',
        'add': '/api/cameras',
        'get': '/api/cameras/{id}',
        'update': '/api/cameras/{id}',
        'delete': '/api/cameras/{id}',
        'stream': '/api/cameras/{id}/stream',
        'snapshot': '/api/cameras/{id}/snapshot',
    },
    'detection': {
        'status': '/api/detection/status',
        'alerts': '/api/detection/alerts',
        'stats': '/api/detection/stats',
        'config': '/api/detection/config',
    },
    'parking': {
        'zones': '/api/parking/zones',
        'occupancy': '/api/parking/occupancy',
        'stats': '/api/parking/stats',
        'vehicles': '/api/parking/vehicles',
    },
    'alerts': {
        'list': '/api/alerts',
        'acknowledge': '/api/alerts/{id}/acknowledge',
        'history': '/api/alerts/history',
        'settings': '/api/alerts/settings',
    },
}

# Fonctions utilitaires exportées
def validate_api_key(api_key: str, valid_keys: list) -> bool:
    """
    Valide une clé API
    
    Args:
        api_key: Clé API à valider
        valid_keys: Liste des clés valides
        
    Returns:
        True si valide
    """
    if not api_key:
        return False
    
    # Vérifier dans la liste des clés valides
    return api_key in valid_keys

def generate_api_key(length: int = 32) -> str:
    """
    Génère une nouvelle clé API
    
    Args:
        length: Longueur de la clé
        
    Returns:
        Clé API générée
    """
    import secrets
    import string
    
    alphabet = string.ascii_letters + string.digits
    return ''.join(secrets.choice(alphabet) for _ in range(length))

def get_api_documentation() -> dict:
    """
    Retourne la documentation de l'API
    
    Returns:
        Documentation structurée
    """
    docs = {
        'title': 'Video Supervision System API',
        'version': __version__,
        'description': 'API pour la supervision vidéo intelligente',
        'endpoints': {}
    }
    
    for category, endpoints in API_ENDPOINTS.items():
        docs['endpoints'][category] = {}
        for name, endpoint in endpoints.items():
            docs['endpoints'][category][name] = {
                'path': endpoint,
                'methods': get_methods_for_endpoint(name),
                'description': get_endpoint_description(name),
                'parameters': get_endpoint_parameters(name)
            }
    
    return docs

def get_methods_for_endpoint(endpoint_name: str) -> list:
    """Retourne les méthodes HTTP pour un endpoint"""
    methods = {
        'list': ['GET'],
        'get': ['GET'],
        'add': ['POST'],
        'update': ['PUT', 'PATCH'],
        'delete': ['DELETE'],
        'status': ['GET'],
        'config': ['GET', 'PUT'],
    }
    return methods.get(endpoint_name, ['GET'])

def get_endpoint_description(endpoint_name: str) -> str:
    """Retourne la description d'un endpoint"""
    descriptions = {
        'status': 'Retourne le statut du système',
        'health': 'Vérifie la santé du système',
        'metrics': 'Retourne les métriques système',
        'config': 'Gère la configuration',
        'list': 'Liste les éléments',
        'add': 'Ajoute un nouvel élément',
        'get': 'Récupère un élément spécifique',
        'update': 'Met à jour un élément',
        'delete': 'Supprime un élément',
        'stream': 'Flux vidéo en direct',
        'snapshot': 'Capture instantanée',
        'alerts': 'Gestion des alertes',
        'stats': 'Statistiques',
        'zones': 'Zones de parking',
        'occupancy': 'Taux d\'occupation',
        'vehicles': 'Véhicules détectés',
        'acknowledge': 'Acquitter une alerte',
        'history': 'Historique des alertes',
        'settings': 'Paramètres d\'alerte',
    }
    return descriptions.get(endpoint_name, 'Endpoint non documenté')

def get_endpoint_parameters(endpoint_name: str) -> list:
    """Retourne les paramètres d'un endpoint"""
    # Implémentation basique
    return []

# Initialisation
def init_dashboard_module(host: str = "0.0.0.0", port: int = 5000):
    """
    Initialise le module dashboard
    
    Args:
        host: Hôte du serveur
        port: Port du serveur
        
    Returns:
        Informations d'initialisation
    """
    try:
        # Vérifier les dépendances
        import fastapi
        return {
            'module': 'dashboard',
            'version': __version__,
            'fastapi_version': fastapi.__version__,
            'server': {
                'host': host,
                'port': port,
                'url': f'http://{host}:{port}'
            },
            'endpoints': API_ENDPOINTS,
            'initialized': True
        }
    except ImportError as e:
        return {
            'module': 'dashboard',
            'version': __version__,
            'error': f'Dépendance manquante: {e}',
            'initialized': False
        }