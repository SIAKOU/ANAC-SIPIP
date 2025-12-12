import api from './api';

export const chatbotService = {
  async processMessage(userId, message) {
    try {
      const response = await api.post('/chatbot/message', null, {
        params: { user_id: userId, message }
      });
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to process chat message');
    }
  },

  async getConversationHistory(userId, limit = 50) {
    try {
      const response = await api.get(`/chatbot/history/${userId}`, {
        params: { limit }
      });
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to fetch conversation history');
    }
  },

  async getChatbotInfo() {
    try {
      const response = await api.get('/chatbot/info');
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to fetch chatbot info');
    }
  },

  async getCapabilities() {
    try {
      const response = await api.get('/chatbot/capabilities');
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to fetch chatbot capabilities');
    }
  },

  async executeCommand(userId, command) {
    try {
      const response = await api.post('/chatbot/command', null, {
        params: { user_id: userId, command }
      });
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to execute chatbot command');
    }
  },

  // New method for sending simple messages (used by the hook)
  async sendMessage(message) {
    try {
      // For backward compatibility, we'll use a default user ID
      const userId = 1;
      const response = await this.processMessage(userId, message);
      return response;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to send chat message');
    }
  }
};