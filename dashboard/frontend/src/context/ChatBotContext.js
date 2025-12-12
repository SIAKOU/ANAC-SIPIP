import React, { createContext, useContext, useState } from 'react';

// Création du contexte du ChatBot
const ChatBotContext = createContext();

// Hook personnalisé pour utiliser le contexte ChatBot
export const useChatBotContext = () => {
  const context = useContext(ChatBotContext);
  if (!context) {
    throw new Error('useChatBotContext doit être utilisé à l’intérieur d’un ChatBotProvider');
  }
  return context;
};

// Fournisseur du ChatBot
export const ChatBotProvider = ({ children }) => {
  const [isChatBotOpen, setIsChatBotOpen] = useState(false); // État ouverture/fermeture du ChatBot
  const [conversations, setConversations] = useState([]);    // Historique des conversations

  // Ouvre le ChatBot
  const openChatBot = () => {
    setIsChatBotOpen(true);
  };

  // Ferme le ChatBot
  const closeChatBot = () => {
    setIsChatBotOpen(false);
  };

  // Bascule l'état du ChatBot
  const toggleChatBot = () => {
    setIsChatBotOpen(prev => !prev);
  };

  // Ajoute une nouvelle conversation
  const addConversation = (conversation) => {
    setConversations(prev => [...prev, conversation]);
  };

  // Met à jour une conversation existante
  const updateConversation = (id, updates) => {
    setConversations(prev => 
      prev.map(conv => conv.id === id ? { ...conv, ...updates } : conv)
    );
  };

  const value = {
    isChatBotOpen,
    openChatBot,
    closeChatBot,
    toggleChatBot,
    conversations,
    addConversation,
    updateConversation
  };

  return (
    <ChatBotContext.Provider value={value}>
      {children}
    </ChatBotContext.Provider>
  );
};
