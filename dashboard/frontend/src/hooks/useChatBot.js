import { useState, useCallback } from 'react';
import { chatbotService } from '../services/chatbot';

/**
 * Hook personnalisé pour gérer le ChatBot
 * - Envoie et reçoit des messages
 * - Historique des conversations
 * - Exécution des commandes
 * - Infos sur le ChatBot
 */
export const useChatBot = () => {
  const [conversation, setConversation] = useState([]); // Historique local des messages
  const [loading, setLoading] = useState(false);        // État de chargement

  /**
   * Envoie un message au ChatBot et retourne la réponse
   * @param {string} message - Message utilisateur
   */
  const sendMessage = useCallback(async (message) => {
    try {
      setLoading(true);
      const userId = 1; // À remplacer par l'ID de l'utilisateur connecté
      const response = await chatbotService.processMessage(userId, message);
      
      // Ajouter le message et la réponse à la conversation locale
      setConversation(prev => [
        ...prev,
        { sender: 'user', text: message, timestamp: new Date() },
        { sender: 'bot', text: response.text, timestamp: new Date() }
      ]);

      return response;
    } catch (error) {
      console.error('Erreur lors de l’envoi du message au ChatBot :', error);
      throw error;
    } finally {
      setLoading(false);
    }
  }, []);

  /**
   * Récupère l'historique complet des conversations pour l'utilisateur
   */
  const getConversationHistory = useCallback(async () => {
    try {
      const userId = 1; // À remplacer par l'ID de l'utilisateur connecté
      const history = await chatbotService.getConversationHistory(userId);
      setConversation(history);
      return history;
    } catch (error) {
      console.error('Erreur lors de la récupération de l’historique :', error);
      throw error;
    }
  }, []);

  /**
   * Vide l'historique local de la conversation
   */
  const clearConversation = useCallback(() => {
    setConversation([]);
  }, []);

  /**
   * Récupère des informations sur le ChatBot
   */
  const getChatbotInfo = useCallback(async () => {
    try {
      const info = await chatbotService.getChatbotInfo();
      return info;
    } catch (error) {
      console.error('Erreur lors de la récupération des infos du ChatBot :', error);
      throw error;
    }
  }, []);

  /**
   * Exécute une commande spécifique via le ChatBot
   * @param {string} command - Commande à exécuter
   */
  const executeCommand = useCallback(async (command) => {
    try {
      setLoading(true);
      const userId = 1; // À remplacer par l'ID de l'utilisateur connecté
      const response = await chatbotService.executeCommand(userId, command);
      return response;
    } catch (error) {
      console.error('Erreur lors de l’exécution de la commande :', error);
      throw error;
    } finally {
      setLoading(false);
    }
  }, []);

  return {
    conversation,
    loading,
    sendMessage,
    getConversationHistory,
    clearConversation,
    getChatbotInfo,
    executeCommand
  };
};
