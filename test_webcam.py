#!/usr/bin/env python3
"""
Script de test pour vérifier l'accès à la webcam
"""

import cv2
import time

def test_webcam():
    """Teste l'accès à la webcam"""
    print("Test d'accès à la webcam...")
    
    # Essayer d'ouvrir la webcam (ID 0)
    cap = cv2.VideoCapture(0)
    
    if not cap.isOpened():
        print("❌ Impossible d'ouvrir la webcam")
        return False
    
    print("✅ Webcam ouverte avec succès")
    
    # Obtenir les propriétés de la webcam
    width = cap.get(cv2.CAP_PROP_FRAME_WIDTH)
    height = cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
    fps = cap.get(cv2.CAP_PROP_FPS)
    
    print(f"Propriétés de la webcam:")
    print(f"  Résolution: {int(width)}x{int(height)}")
    print(f"  FPS: {fps}")
    
    # Capturer quelques frames pour tester
    print("Capture de frames de test...")
    for i in range(10):
        ret, frame = cap.read()
        if ret:
            print(f"  Frame {i+1}: OK - Shape {frame.shape}")
        else:
            print(f"  Frame {i+1}: ❌ Échec")
            break
        time.sleep(0.1)
    
    # Libérer la webcam
    cap.release()
    cv2.destroyAllWindows()
    
    print("Test terminé")
    return True

if __name__ == "__main__":
    test_webcam()