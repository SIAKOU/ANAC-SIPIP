# Package: video


"""
Video Package - Gestion des flux vidéo et caméras
==============================================

Contient les composants pour :
- Acquisition vidéo depuis diverses sources
- Gestion des caméras dynamiques
- Optimisation des flux vidéo
- Enregistrement et sauvegarde
"""

from .camera_manager import CameraManager
from .video_stream import VideoStreamManager
from .video_writer import VideoRecorder

# Exposition des API
__all__ = [
    'CameraManager',
    'VideoStreamManager',
    'VideoRecorder',
]

# Version du module video
__version__ = "1.0.0"

# Classes utilitaires
class VideoError(Exception):
    """Exception de base pour les erreurs vidéo"""
    pass

class CameraConnectionError(VideoError):
    """Erreur de connexion caméra"""
    pass

class StreamDecodeError(VideoError):
    """Erreur de décodage de flux"""
    pass

# Fonctions utilitaires exportées
def list_supported_codecs():
    """
    Liste les codecs vidéo supportés
    
    Returns:
        Liste des codecs supportés
    """
    import cv2
    codecs = []
    
    # Codecs courants
    common_codecs = [
        ('mp4v', 'MPEG-4'),
        ('avc1', 'H.264'),
        ('hevc', 'H.265'),
        ('mjpg', 'MJPEG'),
        ('xvid', 'Xvid'),
        ('divx', 'DivX'),
    ]
    
    for fourcc, name in common_codecs:
        try:
            # Tester si le codec est disponible
            test = cv2.VideoWriter_fourcc(*fourcc)
            codecs.append({
                'fourcc': fourcc,
                'name': name,
                'supported': True
            })
        except:
            codecs.append({
                'fourcc': fourcc,
                'name': name,
                'supported': False
            })
    
    return codecs

def get_camera_info(camera_id: str = "0"):
    """
    Récupère les informations d'une caméra USB
    
    Args:
        camera_id: ID de la caméra (numéro ou chemin)
        
    Returns:
        Dictionnaire d'informations
    """
    import cv2
    
    try:
        # Essayer d'ouvrir la caméra
        if camera_id.isdigit():
            cap = cv2.VideoCapture(int(camera_id))
        else:
            cap = cv2.VideoCapture(camera_id)
        
        if not cap.isOpened():
            return {"error": "Impossible d'ouvrir la caméra"}
        
        info = {
            "camera_id": camera_id,
            "is_opened": cap.isOpened(),
            "properties": {}
        }
        
        # Propriétés courantes
        properties = [
            (cv2.CAP_PROP_FRAME_WIDTH, "frame_width"),
            (cv2.CAP_PROP_FRAME_HEIGHT, "frame_height"),
            (cv2.CAP_PROP_FPS, "fps"),
            (cv2.CAP_PROP_BRIGHTNESS, "brightness"),
            (cv2.CAP_PROP_CONTRAST, "contrast"),
            (cv2.CAP_PROP_SATURATION, "saturation"),
            (cv2.CAP_PROP_HUE, "hue"),
            (cv2.CAP_PROP_GAIN, "gain"),
            (cv2.CAP_PROP_EXPOSURE, "exposure"),
            (cv2.CAP_PROP_AUTO_EXPOSURE, "auto_exposure"),
            (cv2.CAP_PROP_AUTOFOCUS, "autofocus"),
        ]
        
        for prop_id, prop_name in properties:
            value = cap.get(prop_id)
            info["properties"][prop_name] = value
        
        cap.release()
        return info
        
    except Exception as e:
        return {"error": str(e)}

# Initialisation
def init_video_module():
    """
    Initialise le module vidéo
    
    Returns:
        True si initialisation réussie
    """
    try:
        import cv2
        print(f"✅ OpenCV version: {cv2.__version__}")
        return True
    except ImportError:
        print("❌ OpenCV non installé")
        return False
