import api from './api';

export const alertService = {
  async getAlerts(params = {}) {
    try {
      const response = await api.get('/alerts', { params });
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to fetch alerts');
    }
  },

  async getAlert(alertId) {
    try {
      const response = await api.get(`/alerts/${alertId}`);
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to fetch alert');
    }
  },

  async createAlert(alertData) {
    try {
      const response = await api.post('/alerts', alertData);
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to create alert');
    }
  },

  async updateAlert(alertId, alertData) {
    try {
      const response = await api.put(`/alerts/${alertId}`, alertData);
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to update alert');
    }
  },

  async deleteAlert(alertId) {
    try {
      await api.delete(`/alerts/${alertId}`);
      return true;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to delete alert');
    }
  },

  async acknowledgeAlert(alertId, acknowledgedBy) {
    try {
      const response = await api.post(`/alerts/${alertId}/acknowledge`, {
        acknowledged_by: acknowledgedBy
      });
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to acknowledge alert');
    }
  },

  async resolveAlert(alertId) {
    try {
      const response = await api.post(`/alerts/${alertId}/resolve`);
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to resolve alert');
    }
  },

  async getUnacknowledgedAlerts() {
    try {
      const response = await api.get('/alerts/unacknowledged');
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to fetch unacknowledged alerts');
    }
  },

  async getActiveAlerts() {
    try {
      const response = await api.get('/alerts/active');
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to fetch active alerts');
    }
  },

  async getAlertStatistics() {
    try {
      const response = await api.get('/alerts/statistics');
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to fetch alert statistics');
    }
  }
};