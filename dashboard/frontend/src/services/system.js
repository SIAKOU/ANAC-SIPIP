import api from './api';

export const systemService = {
  async getSystemStatus() {
    try {
      const response = await api.get('/system/status');
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to fetch system status');
    }
  },

  async getSystemMetrics() {
    try {
      const response = await api.get('/system/metrics');
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to fetch system metrics');
    }
  },

  async getSystemHealth() {
    try {
      const response = await api.get('/system/health');
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to fetch system health');
    }
  },

  async getSystemLogs(limit = 100) {
    try {
      const response = await api.get('/system/logs', {
        params: { limit }
      });
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to fetch system logs');
    }
  },

  async getSystemInfo() {
    try {
      const response = await api.get('/system/info');
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to fetch system info');
    }
  },

  async restartSystemService(serviceName) {
    try {
      const response = await api.post(`/system/restart/${serviceName}`);
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to restart system service');
    }
  }
};