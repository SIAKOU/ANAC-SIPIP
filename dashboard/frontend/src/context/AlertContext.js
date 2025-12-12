import React, { createContext, useState, useContext, useEffect } from 'react';

// Création du contexte d'alertes
const AlertContext = createContext();

// Hook personnalisé pour utiliser le contexte
export const useAlert = () => {
  return useContext(AlertContext);
};

// Fournisseur d'alertes
export const AlertProvider = ({ children }) => {
  const [alerts, setAlerts] = useState([]);

  // Simulation de réception d'alertes en temps réel
  useEffect(() => {
    // Dans une vraie implémentation, ceci se connecterait à un WebSocket
    const interval = setInterval(() => {
      // Simuler l'apparition aléatoire de nouvelles alertes
      if (Math.random() > 0.7) {
        const newAlert = {
          id: Date.now(),
          type: ['avertissement', 'erreur', 'info'][Math.floor(Math.random() * 3)],
          message: 'Message d\'alerte exemple',
          timestamp: new Date().toISOString()
        };
        // Ne garder que les 10 dernières alertes
        setAlerts(prev => [newAlert, ...prev.slice(0, 9)]);
      }
    }, 5000);

    return () => clearInterval(interval);
  }, []);

  // Ajouter une nouvelle alerte manuellement
  const addAlert = (alert) => {
    setAlerts(prev => [alert, ...prev]);
  };

  // Supprimer toutes les alertes
  const clearAlerts = () => {
    setAlerts([]);
  };

  const value = {
    alerts,
    addAlert,
    clearAlerts
  };

  return (
    <AlertContext.Provider value={value}>
      {children}
    </AlertContext.Provider>
  );
};
